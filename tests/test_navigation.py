import asyncio
import json
import socket
import sys
import threading

import pytest

from aegis import geo
from aegis.dashboard import HOME_ITEMS, AegisDashboard
from aegis.plugin_host import PluginHost, build_context
from aegis.plugins import discover_plugins

WASHINGTON_MONUMENT = geo.LatLon(38.8895, -77.0352)


def nav_module():
    plugin = next(p for p in discover_plugins() if p.plugin_id == "navigation")
    session = PluginHost().open(plugin)
    assert session.ok, session.error
    return sys.modules["aegis_plugin_navigation"], build_context(plugin)


# ---------- geodesy (reference values cross-checked with pyproj) ----------

def test_utm_and_mgrs_known_point():
    utm = geo.to_utm(WASHINGTON_MONUMENT)
    assert (utm.zone, utm.band) == (18, "S")
    assert utm.easting == pytest.approx(323486, abs=2)
    assert utm.northing == pytest.approx(4306483, abs=2)
    assert geo.to_mgrs(WASHINGTON_MONUMENT) == "18SUJ2348606483"


def test_southern_hemisphere_and_special_zones():
    sydney = geo.to_utm(geo.LatLon(-33.8568, 151.2153))
    assert (sydney.zone, sydney.band) == (56, "H")
    assert sydney.northing > 6_000_000
    assert geo.utm_zone(60.0, 5.0) == 32, "Norway exception"
    assert geo.utm_zone(78.0, 15.0) == 33, "Svalbard exception"


@pytest.mark.parametrize("text", [
    "38.8895, -77.0352",
    "38.8895 -77.0352",
    "38°53'22.2\"N 77°02'06.7\"W",
    "N38 53.370 W77 02.112",
    "77.0352W, 38.8895N",
    "18S 323486 4306483",
    "18SUJ2348606483",
    "18S UJ 23486 06483",
])
def test_parse_every_format(text):
    point = geo.parse_coordinate(text)
    assert geo.distance_m(point, WASHINGTON_MONUMENT) < 5


def test_mgrs_round_trip_across_the_globe():
    for lat in range(-79, 84, 7):
        for lon in range(-177, 180, 11):
            p = geo.LatLon(lat + 0.3, lon + 0.4)
            assert geo.distance_m(p, geo.from_mgrs(geo.to_mgrs(p))) < 2


@pytest.mark.parametrize("bad", ["", "hello", "91, 10", "18SZZ123", "38.1"])
def test_bad_input_raises_coordinate_error(bad):
    with pytest.raises(ValueError):
        geo.parse_coordinate(bad)


def test_distance_bearing_and_compass():
    tampa, miami = geo.LatLon(27.9506, -82.4572), geo.LatLon(25.7617, -80.1918)
    assert geo.distance_m(tampa, miami) == pytest.approx(330903, rel=0.005)
    assert geo.bearing_deg(tampa, miami) == pytest.approx(136.6, abs=0.5)
    assert geo.compass_point(136.6) == "SE"
    assert geo.compass_point(359) == "N"
    assert geo.format_distance(500) == "500 m (1640 ft)"


# ---------- navigation plugin ----------

def test_waypoints_round_trip(isolated_user_root):
    mod, _ = nav_module()
    folder = isolated_user_root / "nav"
    mod.add_waypoint(folder, "Rally Point", WASHINGTON_MONUMENT, "North lot")
    (wp,) = mod.load_waypoints(folder)
    assert wp["name"] == "Rally Point" and wp["notes"] == "North lot"
    assert geo.distance_m(wp["point"], WASHINGTON_MONUMENT) < 1


GPX = """<?xml version="1.0"?>
<gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1">
  <wpt lat="27.9506" lon="-82.4572"><name>Tampa</name></wpt>
  <trk><name>Drive</name><trkseg>
    <trkpt lat="27.9506" lon="-82.4572"/><trkpt lat="25.7617" lon="-80.1918"/>
  </trkseg></trk>
</gpx>"""


def test_gpx_summary(tmp_path):
    mod, _ = nav_module()
    path = tmp_path / "trip.gpx"
    path.write_text(GPX, encoding="utf-8")
    summary = mod.read_gpx(path)
    assert summary.waypoints[0]["name"] == "Tampa"
    (name, count, length) = summary.tracks[0]
    assert (name, count) == ("Drive", 2) and length == pytest.approx(331000, rel=0.01)


def fake_gpsd(messages: list[dict]) -> tuple[str, int]:
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(1)

    def serve():
        conn, _ = server.accept()
        conn.recv(1024)
        conn.sendall(b"".join(json.dumps(m).encode() + b"\n" for m in messages))
        conn.close()
        server.close()

    threading.Thread(target=serve, daemon=True).start()
    return server.getsockname()


def test_gpsd_fix_parsing():
    mod, _ = nav_module()
    address = fake_gpsd([
        {"class": "VERSION"},
        {"class": "TPV", "mode": 1},
        {"class": "TPV", "mode": 3, "lat": 38.8895, "lon": -77.0352, "altMSL": 12.0, "speed": 1.0, "track": 90},
    ])
    fix, problem = mod.read_gpsd_fix(address, timeout=2)
    assert problem == "" and fix.mode == 3
    assert geo.distance_m(fix.point, WASHINGTON_MONUMENT) < 1


def test_no_gpsd_is_a_calm_message():
    mod, _ = nav_module()
    fix, problem = mod.read_gpsd_fix(("127.0.0.1", 1), timeout=0.3)
    assert fix is None and "GPS" in problem


async def _convert_from_home() -> str:
    app = AegisDashboard()
    async with app.run_test() as pilot:
        app.selected = HOME_ITEMS.index("Navigation")
        await pilot.press("enter")
        await pilot.press("down", "enter")            # Convert Coordinate
        for ch in "18SUJ2348606483":
            await pilot.press(ch)
        await pilot.press("enter")
        return str(app.query_one("#screen").render())


def test_operator_converts_mgrs_from_home():
    text = asyncio.run(_convert_from_home())
    assert "38.88950, -77.03520" in text or "38.8895" in text
    assert "MGRS: 18S UJ 23486 06483" in text, "MGRS converts back to the same reference"
    assert "UTM: 18S 32348" in text
