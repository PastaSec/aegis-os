"""Offline geodesy: coordinate parsing and formatting, UTM/MGRS, distance, bearing.

Pure Python on the WGS84 ellipsoid. UTM uses the Snyder series (sub-metre
within a zone); distance is great-circle (haversine), accurate to about 0.5%,
which is right for field navigation. Validated against pyproj in tests.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass


WGS84_A = 6378137.0
WGS84_F = 1 / 298.257223563
UTM_K0 = 0.9996
UTM_FALSE_EASTING = 500000.0
UTM_FALSE_NORTHING_SOUTH = 10000000.0
EARTH_MEAN_RADIUS_M = 6371008.8
METERS_PER_MILE = 1609.344

BAND_LETTERS = "CDEFGHJKLMNPQRSTUVWX"
MGRS_COLUMN_SETS = ("ABCDEFGH", "JKLMNPQR", "STUVWXYZ")
MGRS_ROW_LETTERS = "ABCDEFGHJKLMNPQRSTUV"
COMPASS_POINTS = ("N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
                  "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW")

_E2 = WGS84_F * (2 - WGS84_F)
_EP2 = _E2 / (1 - _E2)


class CoordinateError(ValueError):
    """Raised when text cannot be read as a coordinate."""


@dataclass(frozen=True)
class LatLon:
    lat: float
    lon: float

    def __post_init__(self) -> None:
        if not (-90 <= self.lat <= 90 and -180 <= self.lon <= 180):
            raise CoordinateError("latitude must be -90..90 and longitude -180..180")


@dataclass(frozen=True)
class UTM:
    zone: int
    band: str
    easting: float
    northing: float

    @property
    def south(self) -> bool:
        return self.band < "N"


# ---------------------------------------------------------------- UTM

def utm_zone(lat: float, lon: float) -> int:
    zone = int((lon + 180) / 6) + 1
    if 56 <= lat < 64 and 3 <= lon < 12:
        return 32
    if 72 <= lat <= 84 and lon >= 0:
        for limit, special in ((9, 31), (21, 33), (33, 35), (42, 37)):
            if lon < limit:
                return special
    return min(zone, 60)


def latitude_band(lat: float) -> str:
    if not -80 <= lat <= 84:
        raise CoordinateError("UTM/MGRS covers latitudes 80S to 84N")
    return BAND_LETTERS[min(int((lat + 80) / 8), len(BAND_LETTERS) - 1)]


def _meridian_arc(phi: float) -> float:
    e2, e4, e6 = _E2, _E2**2, _E2**3
    return WGS84_A * (
        (1 - e2 / 4 - 3 * e4 / 64 - 5 * e6 / 256) * phi
        - (3 * e2 / 8 + 3 * e4 / 32 + 45 * e6 / 1024) * math.sin(2 * phi)
        + (15 * e4 / 256 + 45 * e6 / 1024) * math.sin(4 * phi)
        - (35 * e6 / 3072) * math.sin(6 * phi)
    )


def to_utm(point: LatLon, zone: int | None = None) -> UTM:
    zone = zone or utm_zone(point.lat, point.lon)
    phi = math.radians(point.lat)
    lam0 = math.radians((zone - 1) * 6 - 180 + 3)
    n = WGS84_A / math.sqrt(1 - _E2 * math.sin(phi) ** 2)
    t = math.tan(phi) ** 2
    c = _EP2 * math.cos(phi) ** 2
    a = math.cos(phi) * (math.radians(point.lon) - lam0)
    easting = UTM_K0 * n * (
        a + (1 - t + c) * a**3 / 6 + (5 - 18 * t + t**2 + 72 * c - 58 * _EP2) * a**5 / 120
    ) + UTM_FALSE_EASTING
    northing = UTM_K0 * (
        _meridian_arc(phi) + n * math.tan(phi) * (
            a**2 / 2 + (5 - t + 9 * c + 4 * c**2) * a**4 / 24
            + (61 - 58 * t + t**2 + 600 * c - 330 * _EP2) * a**6 / 720
        )
    )
    if point.lat < 0:
        northing += UTM_FALSE_NORTHING_SOUTH
    return UTM(zone, latitude_band(point.lat), easting, northing)


def from_utm(utm: UTM) -> LatLon:
    x = utm.easting - UTM_FALSE_EASTING
    y = utm.northing - (UTM_FALSE_NORTHING_SOUTH if utm.south else 0.0)
    e1 = (1 - math.sqrt(1 - _E2)) / (1 + math.sqrt(1 - _E2))
    mu = (y / UTM_K0) / (WGS84_A * (1 - _E2 / 4 - 3 * _E2**2 / 64 - 5 * _E2**3 / 256))
    phi1 = (mu + (3 * e1 / 2 - 27 * e1**3 / 32) * math.sin(2 * mu)
            + (21 * e1**2 / 16 - 55 * e1**4 / 32) * math.sin(4 * mu)
            + (151 * e1**3 / 96) * math.sin(6 * mu)
            + (1097 * e1**4 / 512) * math.sin(8 * mu))
    sin1, cos1, tan1 = math.sin(phi1), math.cos(phi1), math.tan(phi1)
    c1, t1 = _EP2 * cos1**2, tan1**2
    n1 = WGS84_A / math.sqrt(1 - _E2 * sin1**2)
    r1 = WGS84_A * (1 - _E2) / (1 - _E2 * sin1**2) ** 1.5
    d = x / (n1 * UTM_K0)
    lat = phi1 - (n1 * tan1 / r1) * (
        d**2 / 2 - (5 + 3 * t1 + 10 * c1 - 4 * c1**2 - 9 * _EP2) * d**4 / 24
        + (61 + 90 * t1 + 298 * c1 + 45 * t1**2 - 252 * _EP2 - 3 * c1**2) * d**6 / 720
    )
    lon = math.radians((utm.zone - 1) * 6 - 180 + 3) + (
        d - (1 + 2 * t1 + c1) * d**3 / 6
        + (5 - 2 * c1 + 28 * t1 - 3 * c1**2 + 8 * _EP2 + 24 * t1**2) * d**5 / 120
    ) / cos1
    return LatLon(math.degrees(lat), math.degrees(lon))


# ---------------------------------------------------------------- MGRS

def _column_letters(zone: int) -> str:
    return MGRS_COLUMN_SETS[(zone - 1) % 3]


def _row_letters(zone: int) -> str:
    offset = 5 if zone % 2 == 0 else 0
    return MGRS_ROW_LETTERS[offset:] + MGRS_ROW_LETTERS[:offset]


def to_mgrs(point: LatLon, digits: int = 5) -> str:
    utm = to_utm(point)
    column = _column_letters(utm.zone)[int(utm.easting // 100000) - 1]
    row = _row_letters(utm.zone)[int(utm.northing // 100000) % 20]
    scale = 10 ** (5 - digits)
    e = int(utm.easting % 100000) // scale
    n = int(utm.northing % 100000) // scale
    return f"{utm.zone}{utm.band}{column}{row}{e:0{digits}d}{n:0{digits}d}"


def from_mgrs(text: str) -> LatLon:
    match = re.fullmatch(r"(\d{1,2})([C-HJ-NP-X])([A-HJ-NP-Z])([A-HJ-NP-V])(\d*)",
                         re.sub(r"\s+", "", text.upper()))
    if not match or len(match.group(5)) % 2:
        raise CoordinateError("MGRS looks like 18SUJ2348306479")
    zone, band, column, row, digits = match.groups()
    zone_number = int(zone)
    if not 1 <= zone_number <= 60 or column not in _column_letters(zone_number):
        raise CoordinateError("MGRS grid square does not match the zone")
    half = len(digits) // 2
    # An MGRS reference names a square; use its centre so it converts back
    # to the same reference (MGRS truncates, it does not round).
    scale = 10 ** (5 - half)
    e = int(digits[:half] or 0) * scale + scale / 2
    n = int(digits[half:] or 0) * scale + scale / 2
    easting = (_column_letters(zone_number).index(column) + 1) * 100000 + e
    northing = _row_letters(zone_number).index(row) * 100000 + n
    band_south_lat = -80 + BAND_LETTERS.index(band) * 8
    min_northing = to_utm(LatLon(band_south_lat, (zone_number - 1) * 6 - 180 + 3), zone_number).northing
    if band < "N" and band_south_lat >= -8:
        min_northing = min(min_northing, UTM_FALSE_NORTHING_SOUTH)
    while northing < min_northing - 100000:
        northing += 2000000
    return from_utm(UTM(zone_number, band, easting, northing))


# ---------------------------------------------------------------- parsing

_HEMI = {"N": 1, "S": -1, "E": 1, "W": -1}


def _dms_value(text: str) -> tuple[float, str]:
    text = text.strip().upper()
    hemi = ""
    if text and text[0] in _HEMI:
        hemi, text = text[0], text[1:]
    if text and text[-1] in _HEMI:
        hemi, text = text[-1], text[:-1]
    parts = [p for p in re.split(r"[°º'′\"″\s:dDmMsS]+", text.strip()) if p]
    if not 1 <= len(parts) <= 3:
        raise CoordinateError(f"cannot read '{text}'")
    numbers = [float(p) for p in parts]
    sign = -1 if numbers[0] < 0 else 1
    value = abs(numbers[0]) + sum(n / 60**i for i, n in enumerate(numbers[1:], start=1))
    value *= sign * _HEMI.get(hemi, 1)
    return value, hemi


def _split_pair(text: str) -> tuple[str, str]:
    if "," in text:
        first, second = text.split(",", 1)
        return first, second
    upper = text.upper().strip()
    for pattern in (r"^([NS][^EW]*?)\s+([EW].*)$", r"^(.*?[NS])\s*(.*[EW])$"):
        match = re.match(pattern, upper)
        if match:
            return match.group(1), match.group(2)
    parts = text.split()
    if len(parts) == 2:
        return parts[0], parts[1]
    raise CoordinateError("separate latitude and longitude with a comma")


def parse_coordinate(text: str) -> LatLon:
    """Read decimal degrees, DMS/DDM, UTM (``17R 358000 3092000``), or MGRS."""
    cleaned = text.strip()
    if not cleaned:
        raise CoordinateError("enter a coordinate")
    compact = re.sub(r"\s+", "", cleaned.upper())
    if re.fullmatch(r"\d{1,2}[C-HJ-NP-X][A-HJ-NP-Z][A-HJ-NP-V]\d*", compact):
        return from_mgrs(compact)
    utm = re.fullmatch(r"(\d{1,2})\s*([C-HJ-NP-X])\s+(\d+(?:\.\d+)?)\s*[mE]?\s+(\d+(?:\.\d+)?)\s*[mN]?",
                       cleaned.upper())
    if utm:
        return from_utm(UTM(int(utm.group(1)), utm.group(2), float(utm.group(3)), float(utm.group(4))))
    first, second = _split_pair(cleaned)
    lat, lat_hemi = _dms_value(first)
    lon, lon_hemi = _dms_value(second)
    if lat_hemi in "EW" and lat_hemi and lon_hemi in "NS" and lon_hemi:
        lat, lon = lon, lat
    return LatLon(lat, lon)


# ---------------------------------------------------------------- formatting

def format_decimal(point: LatLon, places: int = 5) -> str:
    return f"{point.lat:.{places}f}, {point.lon:.{places}f}"


def _dms(value: float, positive: str, negative: str) -> str:
    hemi = positive if value >= 0 else negative
    total = round(abs(value) * 3600, 1)
    degrees, rem = divmod(total, 3600)
    minutes, seconds = divmod(rem, 60)
    return f"{int(degrees)}°{int(minutes):02d}'{seconds:04.1f}\"{hemi}"


def format_dms(point: LatLon) -> str:
    return f"{_dms(point.lat, 'N', 'S')} {_dms(point.lon, 'E', 'W')}"


def _ddm(value: float, positive: str, negative: str) -> str:
    hemi = positive if value >= 0 else negative
    total = round(abs(value) * 60, 3)
    degrees, minutes = divmod(total, 60)
    return f"{int(degrees)}°{minutes:06.3f}'{hemi}"


def format_ddm(point: LatLon) -> str:
    return f"{_ddm(point.lat, 'N', 'S')} {_ddm(point.lon, 'E', 'W')}"


def format_utm(point: LatLon) -> str:
    utm = to_utm(point)
    return f"{utm.zone}{utm.band} {round(utm.easting)}E {round(utm.northing)}N"


def format_mgrs(point: LatLon) -> str:
    raw = to_mgrs(point)
    split = len(raw) - 10
    return f"{raw[:split - 2]} {raw[split - 2:split]} {raw[split:split + 5]} {raw[split + 5:]}"


# ---------------------------------------------------------------- distance

def distance_m(a: LatLon, b: LatLon) -> float:
    phi1, phi2 = math.radians(a.lat), math.radians(b.lat)
    dphi, dlam = phi2 - phi1, math.radians(b.lon - a.lon)
    h = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return 2 * EARTH_MEAN_RADIUS_M * math.asin(min(1.0, math.sqrt(h)))


def bearing_deg(a: LatLon, b: LatLon) -> float:
    phi1, phi2 = math.radians(a.lat), math.radians(b.lat)
    dlam = math.radians(b.lon - a.lon)
    x = math.sin(dlam) * math.cos(phi2)
    y = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(dlam)
    return (math.degrees(math.atan2(x, y)) + 360) % 360


def compass_point(bearing: float) -> str:
    return COMPASS_POINTS[int((bearing % 360) / 22.5 + 0.5) % 16]


def format_distance(meters: float) -> str:
    km, miles = meters / 1000, meters / METERS_PER_MILE
    if meters < 1000:
        return f"{meters:.0f} m ({meters * 3.28084:.0f} ft)"
    return f"{km:.2f} km ({miles:.2f} mi)"
