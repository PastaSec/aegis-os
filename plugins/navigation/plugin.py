"""AEGIS Navigation capability.

Plain files under ``nav/``:

- ``nav/waypoints.yaml``: saved waypoints.
- ``nav/gpx/*.gpx``: GPX files copied from a GPS, phone, or mapping tool.

Live position comes from ``gpsd`` on localhost when a GPS receiver is
attached; everything else works without one.
"""
from __future__ import annotations

import json
import socket
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

import yaml

from aegis import geo
from aegis.plugin_api import PluginContext
from aegis.plugin_kit import FormField, FormPage, ListPage, MenuItem, MenuPage, Page, PageStack, TextPage


GPSD_ADDRESS = ("127.0.0.1", 2947)
GPSD_TIMEOUT_S = 1.5
GPSD_WATCH = b'?WATCH={"enable":true,"json":true};\n'
HERE_WORDS = {"here", "gps", "me"}
WAYPOINTS_HEADER = "# AEGIS waypoints. Plain YAML; edit here or from Navigation.\n"
FORMATS_HELP = """Enter coordinates in any of these forms:

Decimal: 27.9506, -82.4572
DMS: 27°57'02"N 82°27'26"W
DDM: N27 57.036 W82 27.432
UTM: 17R 358000 3092000
MGRS: 17RLL5800092000

In Distance & Bearing you can also type a waypoint name, or "here" for the GPS position."""


# ---------------------------------------------------------------- GPS

@dataclass
class Fix:
    point: geo.LatLon
    mode: int
    altitude_m: float | None = None
    speed_mps: float | None = None
    track_deg: float | None = None
    time: str = ""


def read_gpsd_fix(address: tuple[str, int] = GPSD_ADDRESS, timeout: float = GPSD_TIMEOUT_S) -> tuple[Fix | None, str]:
    """Ask gpsd for one position report. Returns (fix, problem)."""
    try:
        with socket.create_connection(address, timeout=timeout) as conn:
            conn.settimeout(timeout)
            conn.sendall(GPSD_WATCH)
            buffer = b""
            while True:
                chunk = conn.recv(4096)
                if not chunk:
                    return None, "gpsd closed the connection"
                buffer += chunk
                *lines, buffer = buffer.split(b"\n")
                for line in lines:
                    fix = _parse_tpv(line)
                    if fix:
                        return fix, ""
    except (ConnectionRefusedError, OSError):
        return None, "No GPS service. Connect a GPS receiver and install gpsd."
    except Exception as exc:  # malformed data, timeouts
        return None, f"GPS not ready ({type(exc).__name__})"


def _parse_tpv(line: bytes) -> Fix | None:
    try:
        data = json.loads(line)
    except ValueError:
        return None
    if data.get("class") != "TPV" or int(data.get("mode") or 0) < 2:
        return None
    if "lat" not in data or "lon" not in data:
        return None
    return Fix(geo.LatLon(float(data["lat"]), float(data["lon"])), int(data["mode"]),
               data.get("altMSL", data.get("alt")), data.get("speed"), data.get("track"), str(data.get("time") or ""))


# ---------------------------------------------------------------- waypoints

def load_waypoints(folder: Path) -> list[dict]:
    try:
        raw = (yaml.safe_load((folder / "waypoints.yaml").read_text(encoding="utf-8")) or {}).get("waypoints") or []
    except Exception:
        return []
    points = []
    for item in raw:
        try:
            point = geo.LatLon(float(item["lat"]), float(item["lon"]))
        except Exception:
            continue
        points.append({"name": str(item.get("name") or "Waypoint"), "point": point, "notes": str(item.get("notes") or "")})
    return points


def save_waypoints(folder: Path, waypoints: list[dict]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for wp in waypoints:
        row = {"name": wp["name"], "lat": round(wp["point"].lat, 6), "lon": round(wp["point"].lon, 6)}
        if wp.get("notes"):
            row["notes"] = wp["notes"]
        rows.append(row)
    body = yaml.safe_dump({"waypoints": rows}, sort_keys=False, allow_unicode=True)
    (folder / "waypoints.yaml").write_text(WAYPOINTS_HEADER + "\n" + body, encoding="utf-8")


def add_waypoint(folder: Path, name: str, point: geo.LatLon, notes: str = "") -> None:
    waypoints = load_waypoints(folder)
    waypoints.append({"name": name.strip() or "Waypoint", "point": point, "notes": notes.strip()})
    save_waypoints(folder, waypoints)


# ---------------------------------------------------------------- GPX

@dataclass
class GpxSummary:
    waypoints: list[dict]
    tracks: list[tuple[str, int, float]]


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _child_text(element: ET.Element, name: str) -> str:
    for child in element:
        if _local(child.tag) == name:
            return (child.text or "").strip()
    return ""


def read_gpx(path: Path) -> GpxSummary:
    root = ET.parse(path).getroot()
    waypoints, tracks = [], []
    for element in root.iter():
        tag = _local(element.tag)
        if tag == "wpt":
            point = geo.LatLon(float(element.get("lat")), float(element.get("lon")))
            waypoints.append({"name": _child_text(element, "name") or "GPX point", "point": point,
                              "notes": _child_text(element, "desc")})
        elif tag in ("trk", "rte"):
            points = [geo.LatLon(float(p.get("lat")), float(p.get("lon")))
                      for p in element.iter() if _local(p.tag) in ("trkpt", "rtept")]
            length = sum(geo.distance_m(a, b) for a, b in zip(points, points[1:]))
            tracks.append((_child_text(element, "name") or tag.upper(), len(points), length))
    return GpxSummary(waypoints, tracks)


# ---------------------------------------------------------------- pages

def describe_point(point: geo.LatLon) -> str:
    lines = [
        f"Decimal: {geo.format_decimal(point)}",
        f"DMS: {geo.format_dms(point)}",
        f"DDM: {geo.format_ddm(point)}",
    ]
    try:
        lines += [f"UTM: {geo.format_utm(point)}", f"MGRS: {geo.format_mgrs(point)}"]
    except geo.CoordinateError:
        lines.append("UTM/MGRS: outside 80S-84N")
    return "\n".join(lines)


def describe_leg(a: geo.LatLon, b: geo.LatLon) -> str:
    bearing = geo.bearing_deg(a, b)
    return (f"Distance: {geo.format_distance(geo.distance_m(a, b))}\n"
            f"Bearing: {bearing:.0f}° true ({geo.compass_point(bearing)})\n"
            "Bearing is true north; adjust for local magnetic declination.")


class Navigator:
    def __init__(self, ctx: PluginContext) -> None:
        self.ctx = ctx
        self.folder = ctx.user_dir("nav")

    # -- lookups
    def resolve(self, text: str) -> geo.LatLon:
        value = text.strip()
        if value.lower() in HERE_WORDS:
            fix, problem = read_gpsd_fix()
            if not fix:
                raise geo.CoordinateError(problem)
            return fix.point
        for wp in load_waypoints(self.folder):
            if wp["name"].lower() == value.lower():
                return wp["point"]
        return geo.parse_coordinate(value)

    # -- pages
    def position_page(self) -> Page:
        fix, problem = read_gpsd_fix()
        if not fix:
            return TextPage("Position", problem + "\n\nAll other Navigation tools work without GPS.", "No GPS Fix")
        extras = [f"Fix: {'3D' if fix.mode == 3 else '2D'}"]
        if fix.altitude_m is not None:
            extras.append(f"Altitude: {fix.altitude_m:.0f} m")
        if fix.speed_mps is not None:
            extras.append(f"Speed: {fix.speed_mps * 3.6:.1f} km/h")
        if fix.track_deg is not None:
            extras.append(f"Heading: {fix.track_deg:.0f}° ({geo.compass_point(fix.track_deg)})")
        if fix.time:
            extras.append(f"GPS time: {fix.time}")
        return MenuPage("Position", [
            MenuItem("Save as Waypoint", lambda: self.save_here_form(fix.point)),
        ], intro=describe_point(fix.point) + "\n" + "\n".join(extras))

    def save_here_form(self, point: geo.LatLon) -> Page:
        return FormPage("Save Waypoint", [FormField("name", "Name", required=True), FormField("notes", "Notes")],
                        lambda v: add_waypoint(self.folder, v["name"], point, v["notes"]))

    def convert_form(self) -> Page:
        def submit(values: dict[str, str]) -> Page:
            try:
                return TextPage("Converted", describe_point(geo.parse_coordinate(values["coord"])), "Coordinate")
            except (geo.CoordinateError, ValueError) as exc:
                return TextPage("Not Understood", f"{exc}\n\n{FORMATS_HELP}", "Coordinate")
        return FormPage("Convert", [FormField("coord", "Coordinate", required=True, hint="Any format: decimal, DMS, UTM, MGRS")], submit)

    def distance_form(self) -> Page:
        def submit(values: dict[str, str]) -> Page:
            try:
                a, b = self.resolve(values["from"]), self.resolve(values["to"])
            except (geo.CoordinateError, ValueError) as exc:
                return TextPage("Not Understood", f"{exc}\n\n{FORMATS_HELP}", "Distance")
            return TextPage("Distance & Bearing", f"From: {values['from']}\nTo: {values['to']}\n\n{describe_leg(a, b)}", "Result")
        hint = "Coordinate, waypoint name, or 'here'"
        return FormPage("Distance", [FormField("from", "From", required=True, hint=hint),
                                     FormField("to", "To", required=True, hint=hint)], submit)

    def new_waypoint_form(self) -> Page:
        def submit(values: dict[str, str]) -> Page | None:
            try:
                point = geo.parse_coordinate(values["coord"])
            except (geo.CoordinateError, ValueError) as exc:
                return TextPage("Not Saved", f"{exc}\n\n{FORMATS_HELP}", "Waypoint")
            add_waypoint(self.folder, values["name"], point, values["notes"])
            return None
        return FormPage("New Waypoint", [FormField("name", "Name", required=True),
                                         FormField("coord", "Coordinate", required=True, hint="Any format"),
                                         FormField("notes", "Notes")], submit)

    def waypoint_page(self, wp: dict) -> Page:
        text = describe_point(wp["point"])
        if wp.get("notes"):
            text += f"\n\n{wp['notes']}"
        fix, _ = read_gpsd_fix(timeout=0.5)
        if fix:
            text += "\n\nFrom here:\n" + describe_leg(fix.point, wp["point"])
        return TextPage(wp["name"], text, "Waypoint")

    def waypoints_page(self) -> Page:
        def rows():
            items = [("+ New Waypoint", self.new_waypoint_form)]
            items += [(wp["name"], lambda wp=wp: self.waypoint_page(wp)) for wp in load_waypoints(self.folder)]
            return items
        return ListPage("Waypoints", rows)

    def gpx_page(self) -> Page:
        def file_page(path: Path) -> Page:
            try:
                summary = read_gpx(path)
            except Exception as exc:
                return TextPage(path.name, f"Could not read this GPX file ({type(exc).__name__}).", "GPX")
            lines = [f"Waypoints: {len(summary.waypoints)}"]
            lines += [f"{name}: {count} pts, {geo.format_distance(length)}" for name, count, length in summary.tracks]

            def import_points() -> Page:
                existing = load_waypoints(self.folder)
                save_waypoints(self.folder, existing + summary.waypoints)
                return TextPage("Imported", f"Added {len(summary.waypoints)} waypoints from {path.name}.", "GPX")

            items = [MenuItem("Import Waypoints", import_points)] if summary.waypoints else []
            return MenuPage(path.name, items, intro="\n".join(lines))

        def rows():
            files = sorted((self.folder / "gpx").glob("*.gpx"))
            return [(p.name, lambda p=p: file_page(p)) for p in files]
        return ListPage("GPX Files", rows, empty="No GPX files. Copy .gpx files into nav/gpx/.")

    def root(self) -> Page:
        return MenuPage("Navigation", [
            MenuItem("Position (GPS)", self.position_page),
            MenuItem("Convert Coordinate", self.convert_form),
            MenuItem("Distance & Bearing", self.distance_form),
            MenuItem("Waypoints", self.waypoints_page),
            MenuItem("GPX Files", self.gpx_page),
            MenuItem("Coordinate Formats", lambda: TextPage("Formats", FORMATS_HELP, "Help")),
        ])


def create_screen(ctx: PluginContext) -> PageStack:
    return PageStack(Navigator(ctx).root())


def search(ctx: PluginContext, query: str) -> list[dict]:
    """Universal Search hook: waypoints whose name or notes contain ``query``."""
    term = query.lower()
    folder = ctx.user_dir("nav")
    return [
        {"title": wp["name"], "path": str(folder / "waypoints.yaml"), "source": "Waypoints",
         "preview": geo.format_decimal(wp["point"])}
        for wp in load_waypoints(folder)
        if term in f"{wp['name']} {wp['notes']}".lower()
    ]
