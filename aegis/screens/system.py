from aegis.plugins import Plugin
from aegis.version import runtime_version
from aegis.widgets.frame import render_frame


def _plugin_lines(plugins: list[Plugin] | None) -> str:
    plugins = plugins or []
    lines = [f"Plugins: {len(plugins)}"]
    for plugin in plugins:
        version = f" {plugin.version}".rstrip()
        status = f" ({plugin.status})" if plugin.status else ""
        lines.append(f"- {plugin.name}{version}{status}")
    return "\n".join(lines)


def render_system_screen(plugins: list[Plugin] | None = None) -> str:
    body = (
        f"AEGIS OS {runtime_version()}\n"
        "Mode: Field Terminal\n\n"
        "Update, backup, restore,\n"
        "logs, and configuration\n"
        "will live here.\n\n"
        f"{_plugin_lines(plugins)}"
    )
    return render_frame("System", "Maintenance", body)
