"""AEGIS Diagnostics plugin.

Plain-language self checks a field operator can act on without Linux
knowledge. Every check returns a result and never raises; checks that only
make sense on a Raspberry Pi report SKIP elsewhere.
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from aegis.plugin_api import PluginContext


OK, WARN, FAIL, INFO, SKIP = "OK", "WARN", "FAIL", "INFO", "SKIP"

DISK_WARN_FREE = 10
DISK_FAIL_FREE = 3
MEMORY_WARN_MB = 64
TEMP_WARN_C = 70.0
TEMP_FAIL_C = 80.0
EARLIEST_PLAUSIBLE_YEAR = 2025
BATTERY_WARN_PCT = 25
BATTERY_FAIL_PCT = 10
ROW_WIDTH = 44
DETAIL_WIDTH = 46

# vcgencmd get_throttled bits: (bit, meaning)
THROTTLE_NOW = ((0, "under-voltage now"), (1, "CPU capped"), (2, "throttled"), (3, "temp limit"))
THROTTLE_SINCE_BOOT = ((16, "under-voltage"), (17, "CPU capped"), (18, "throttled"), (19, "temp limit"))


@dataclass
class CheckResult:
    name: str
    level: str
    summary: str
    detail: str = ""


def check_knowledge(ctx: PluginContext) -> CheckResult:
    from aegis.knowledge import load_packs

    packs = load_packs()
    if not packs:
        return CheckResult("Knowledge", FAIL, "No packs found", "Copy Knowledge Packs into knowledge/packs/.")
    docs = sum(len(pack.documents) for pack in packs)
    names = ", ".join(pack.pack_id for pack in packs)
    return CheckResult("Knowledge", OK, f"{len(packs)} packs, {docs} docs", f"Packs: {names}")


def _pack_index_state(pack_dir: Path) -> str:
    index_path = pack_dir / "index.json"
    if not index_path.exists():
        return "none"
    try:
        data = json.loads(index_path.read_text(encoding="utf-8"))
        entries = data.get("documents") if isinstance(data, dict) else None
        indexed = {str(e.get("path")) for e in entries or [] if isinstance(e, dict)}
    except Exception:
        return "broken"
    on_disk = {p.relative_to(pack_dir).as_posix() for p in (pack_dir / "docs").rglob("*.md")}
    return "fresh" if indexed == on_disk else "stale"


def check_indexes(ctx: PluginContext) -> CheckResult:
    from aegis.knowledge import PACKS_DIR

    states: dict[str, list[str]] = {}
    for pack_dir in sorted(PACKS_DIR.iterdir()) if PACKS_DIR.exists() else []:
        if pack_dir.is_dir() and (pack_dir / "manifest.yaml").exists():
            states.setdefault(_pack_index_state(pack_dir), []).append(pack_dir.name)
    problems = states.get("stale", []) + states.get("broken", [])
    if problems:
        return CheckResult(
            "Indexes", WARN, f"{len(problems)} need rebuild",
            f"Out of date: {', '.join(problems)}. Rebuild with Foundry generate-index. Documents still load.",
        )
    fresh, missing = len(states.get("fresh", [])), len(states.get("none", []))
    return CheckResult("Indexes", OK, f"{fresh} current, {missing} unindexed", "Unindexed packs load by scanning.")


def _writable(folder: Path) -> str:
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=folder, prefix=".aegis-check-"):
            pass
        return ""
    except Exception as exc:
        return type(exc).__name__


def check_journal(ctx: PluginContext) -> CheckResult:
    error = _writable(ctx.root / "journal")
    if error:
        return CheckResult("Journal", FAIL, "Cannot save entries", f"journal/ is not writable ({error}).")
    return CheckResult("Journal", OK, "Writable", "Field Journal entries can be saved.")


def check_state(ctx: PluginContext) -> CheckResult:
    error = _writable(ctx.root / "state")
    if error:
        return CheckResult("State", WARN, "Cannot save state", f"Favorites and reading positions will not persist ({error}).")
    return CheckResult("State", OK, "Writable", "Favorites, recents, and reading positions persist.")


def check_disk(ctx: PluginContext) -> CheckResult:
    usage = shutil.disk_usage(ctx.root)
    free_pct = round(usage.free / usage.total * 100)
    free_gb = usage.free / 1024**3
    summary = f"{free_pct}% free ({free_gb:.1f} GB)"
    if free_pct < DISK_FAIL_FREE:
        return CheckResult("Storage", FAIL, summary, "Storage is nearly full. Journal saves may fail.")
    if free_pct < DISK_WARN_FREE:
        return CheckResult("Storage", WARN, summary, "Storage is low. Remove old logs or unused packs.")
    return CheckResult("Storage", OK, summary, "Plenty of space for journal and packs.")


def check_memory(ctx: PluginContext) -> CheckResult:
    import psutil

    available_mb = psutil.virtual_memory().available // (1024 * 1024)
    level = WARN if available_mb < MEMORY_WARN_MB else OK
    return CheckResult("Memory", level, f"{available_mb} MB available", "Low memory can slow large searches.")


def check_temperature(ctx: PluginContext) -> CheckResult:
    from aegis.monitor import temperature

    raw = temperature()
    if raw == "n/a":
        return CheckResult("Temp", SKIP, "No sensor", "CPU temperature is read on Raspberry Pi only.")
    value = float(raw.replace("°C", ""))
    if value >= TEMP_FAIL_C:
        return CheckResult("Temp", FAIL, raw, "Overheating. Move to shade and add airflow.")
    if value >= TEMP_WARN_C:
        return CheckResult("Temp", WARN, raw, "Running hot. Improve airflow around the unit.")
    return CheckResult("Temp", OK, raw, "Temperature is normal.")


def decode_throttled(value: int) -> tuple[list[str], list[str]]:
    now = [label for bit, label in THROTTLE_NOW if value & (1 << bit)]
    since = [label for bit, label in THROTTLE_SINCE_BOOT if value & (1 << bit)]
    return now, since


def check_power(ctx: PluginContext) -> CheckResult:
    from aegis.monitor import _run

    raw = _run(["vcgencmd", "get_throttled"])
    if not raw.startswith("throttled="):
        return CheckResult("Power", SKIP, "No sensor", "Power health is read on Raspberry Pi only.")
    now, since = decode_throttled(int(raw.split("=", 1)[1], 16))
    if now:
        return CheckResult("Power", FAIL, ", ".join(now), "Power supply is too weak. Use a 5 V supply rated for this Pi.")
    if since:
        return CheckResult("Power", WARN, "Earlier: " + ", ".join(since), "A power problem happened since boot. Check the supply and cable.")
    return CheckResult("Power", OK, "Stable", "No under-voltage or throttling since boot.")


def check_battery(ctx: PluginContext) -> CheckResult:
    from aegis.monitor import battery_status

    status = battery_status()
    if status == "n/a":
        return CheckResult("Battery", SKIP, "No battery", "No battery or UPS HAT reported. Mains power assumed.")
    try:
        percent = int(status.split("%", 1)[0])
    except ValueError:
        return CheckResult("Battery", INFO, status, "Battery reported.")
    if percent <= BATTERY_FAIL_PCT and "charging" not in status:
        return CheckResult("Battery", FAIL, status, "Battery nearly empty. Connect power; save journal entries now.")
    if percent <= BATTERY_WARN_PCT and "charging" not in status:
        return CheckResult("Battery", WARN, status, "Battery low. Plan to recharge.")
    return CheckResult("Battery", OK, status, "Battery level is fine.")


def check_display(ctx: PluginContext) -> CheckResult:
    if not sys.platform.startswith("linux"):
        return CheckResult("Display", SKIP, "Not a Pi", "PiTFT checks run on Raspberry Pi only.")
    try:
        lines = Path("/proc/fb").read_text().split("\n")
    except Exception:
        lines = []
    devices = [line.strip() for line in lines if line.strip()]
    if Path("/dev/fb1").exists():
        return CheckResult("Display", OK, "PiTFT on fb1", "Framebuffers: " + "; ".join(devices))
    detail = "No /dev/fb1. Check the pitft dtoverlay in /boot/firmware/config.txt."
    if devices:
        detail += " Found: " + "; ".join(devices)
    return CheckResult("Display", WARN, "PiTFT not found", detail)


def check_clock(ctx: PluginContext) -> CheckResult:
    now = time.localtime()
    stamp = time.strftime("%Y-%m-%d %H:%M", now)
    if now.tm_year < EARLIEST_PLAUSIBLE_YEAR:
        return CheckResult(
            "Clock", WARN, f"Not set ({stamp})",
            "No network time and no clock battery. Journal times will be wrong. An RTC or GPS module fixes this.",
        )
    return CheckResult("Clock", OK, stamp, "Clock looks correct.")


def check_network(ctx: PluginContext) -> CheckResult:
    from aegis.monitor import ip_address

    ip = ip_address()
    if ip == "n/a":
        return CheckResult("Network", INFO, "Offline", "AEGIS is offline-first. Everything works without a network.")
    return CheckResult("Network", INFO, ip, "Connected. SSH maintenance is available.")


def check_plugins(ctx: PluginContext) -> CheckResult:
    from aegis.plugins import discover_plugins

    plugins = discover_plugins()
    names = ", ".join(plugin.name for plugin in plugins) or "none"
    return CheckResult("Plugins", INFO, f"{len(plugins)} installed", f"Installed: {names}")


def check_runtime(ctx: PluginContext) -> CheckResult:
    python = ".".join(str(part) for part in sys.version_info[:3])
    return CheckResult("Runtime", INFO, ctx.runtime_version, f"Python {python} on {sys.platform}.")


CHECKS: tuple[Callable[[PluginContext], CheckResult], ...] = (
    check_knowledge, check_indexes, check_journal, check_state, check_disk, check_memory,
    check_temperature, check_power, check_battery, check_display, check_clock, check_network, check_plugins, check_runtime,
)


def run_checks(ctx: PluginContext) -> list[CheckResult]:
    results = []
    for check in CHECKS:
        name = check.__name__.removeprefix("check_").title()
        try:
            results.append(check(ctx))
        except Exception as exc:
            results.append(CheckResult(name, WARN, "Check could not run", type(exc).__name__))
    return results


class DiagnosticsScreen:
    def __init__(self, ctx: PluginContext) -> None:
        self.ctx = ctx
        self.results: list[CheckResult] = []
        self.refresh()

    def refresh(self) -> None:
        self.results = run_checks(self.ctx)

    def item_count(self) -> int:
        return len(self.results)

    def status(self) -> str:
        counts = {level: sum(r.level == level for r in self.results) for level in (OK, WARN, FAIL)}
        return f"{counts[OK]} OK  {counts[WARN]} WARN  {counts[FAIL]} FAIL"

    def footer(self) -> str:
        return "↑↓ Select  R Re-run  Esc Back  Q Quit"

    def render(self, selected: int) -> str:
        from aegis.widgets.listbox import render_listbox
        from aegis.widgets.text import clip_text, wrap_text

        rows = [clip_text(f"{r.level:<4} {r.name:<9} {r.summary}", ROW_WIDTH) for r in self.results]
        body = render_listbox(rows, selected)
        if 0 <= selected < len(self.results) and self.results[selected].detail:
            body += "\n\n" + wrap_text(self.results[selected].detail, DETAIL_WIDTH)
        return body


def create_screen(ctx: PluginContext) -> DiagnosticsScreen:
    return DiagnosticsScreen(ctx)
