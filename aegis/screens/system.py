from aegis.plugins import Plugin
from aegis.version import runtime_version
from aegis.widgets.frame import render_frame
from aegis.widgets.markdown import escape_markup


def _plugin_lines(plugins: list[Plugin] | None) -> str:
    plugins = plugins or []
    lines = [f"Plugins: {len(plugins)}"]
    for plugin in plugins:
        version = f" {plugin.version}".rstrip()
        status = f" ({plugin.status})" if plugin.status else ""
        lines.append(f"- {plugin.name}{version}{status}")
    return "\n".join(lines)


def render_system_screen(plugins: list[Plugin] | None = None, unit_name: str = "AEGIS",
                         profile_name: str = "Default") -> str:
    body = (
        f"AEGIS OS {runtime_version()}\n"
        f"Unit: {escape_markup(unit_name)}\n"
        f"Profile: {escape_markup(profile_name)}\n"
        "Mode: Field Terminal\n\n"
        "Setup, profiles, and USB packs:\n"
        "Plugins > Setup\n\n"
        f"{_plugin_lines(plugins)}"
    )
    return render_frame("System", "Maintenance", body)
