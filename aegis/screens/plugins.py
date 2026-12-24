from aegis.plugin_host import PluginHost, PluginSession
from aegis.plugins import Plugin
from aegis.widgets.frame import render_frame
from aegis.widgets.listbox import render_listbox
from aegis.widgets.text import wrap_text


PLUGIN_LIST_FOOTER = "↑↓ Select  Enter Open  Esc Back  Q Quit"
PLUGIN_FOOTER = "↑↓ Select  Enter Open  R Refresh  Esc Back"
ERROR_FOOTER = "Esc Back  Q Quit"


def plugin_label(plugin: Plugin) -> str:
    icon = f"{plugin.icon} " if plugin.icon else ""
    if plugin.is_disabled:
        suffix = " (disabled)"
    elif not plugin.entry:
        suffix = " (info)"
    else:
        suffix = ""
    return f"{icon}{plugin.name}{suffix}"


def render_plugin_list_screen(plugins: list[Plugin], selected: int) -> str:
    items = [plugin_label(plugin) for plugin in plugins]
    body = render_listbox(items, selected) if items else "No plugins installed.\n\nPlugins live in plugins/<id>/."
    if plugins and 0 <= selected < len(plugins) and plugins[selected].description:
        body += f"\n\n{wrap_text(plugins[selected].description)}"
    return render_frame("Plugins", f"Installed: {len(plugins)}", body, PLUGIN_LIST_FOOTER)


def render_plugin_error_screen(session: PluginSession) -> str:
    plugin = session.plugin
    body = f"{plugin.name} {plugin.version}\n\n{wrap_text(session.error)}"
    if plugin.description and not plugin.entry:
        body += f"\n\n{wrap_text(plugin.description)}"
    elif plugin.entry and not plugin.is_disabled:
        body += "\n\nDetails were written to logs/aegis.log.\nAEGIS continues normally."
    return render_frame(plugin.name, "Plugin Unavailable", body, ERROR_FOOTER)


def render_plugin_screen(host: PluginHost, session: PluginSession, selected: int) -> str:
    body = host.call(session, "render", selected, default=None)
    status = host.call(session, "status", default="") or "Plugin"
    footer = host.call(session, "footer", default="") or PLUGIN_FOOTER
    if not session.ok or not isinstance(body, str):
        if session.ok:
            session.error = "Plugin returned no screen."
        return render_plugin_error_screen(session)
    return render_frame(session.plugin.name, str(status), body, str(footer))
