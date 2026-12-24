import pytest

from aegis.plugin_host import PluginHost
from aegis.plugins import discover_plugins


@pytest.fixture(scope="module")
def diagnostics():
    plugin = next(p for p in discover_plugins() if p.plugin_id == "diagnostics")
    host = PluginHost()
    session = host.open(plugin)
    assert session.ok, session.error
    return host, session


def test_every_check_reports(diagnostics):
    host, session = diagnostics
    results = session.screen.results
    assert len(results) == len(session.screen.results) >= 13
    assert {r.level for r in results} <= {"OK", "WARN", "FAIL", "INFO", "SKIP"}
    assert all(r.name and r.summary for r in results)
    names = [r.name for r in results]
    assert "Knowledge" in names and "Clock" in names


def test_bundled_packs_pass_knowledge_and_index_checks(diagnostics):
    _, session = diagnostics
    by_name = {r.name: r for r in session.screen.results}
    assert by_name["Knowledge"].level == "OK"
    assert by_name["Indexes"].level == "OK"


def test_render_status_and_refresh(diagnostics):
    host, session = diagnostics
    body = host.call(session, "render", 0)
    assert body.startswith(">")
    assert "OK" in host.call(session, "status")
    host.call(session, "refresh")
    assert session.ok


def test_decode_throttled(diagnostics):
    decode = diagnostics_module().decode_throttled
    assert decode(0) == ([], [])
    assert decode(0x50005) == (["under-voltage now", "throttled"], ["under-voltage", "throttled"])
    assert decode(0x50000) == ([], ["under-voltage", "throttled"])


def test_failing_check_is_contained(monkeypatch, diagnostics):
    mod = diagnostics_module()

    def explode(ctx):
        raise OSError("disk gone")

    monkeypatch.setattr(mod, "CHECKS", (explode,))
    _, session = diagnostics
    (result,) = mod.run_checks(session.screen.ctx)
    assert result.level == "WARN" and result.summary == "Check could not run"


def diagnostics_module():
    import sys

    return sys.modules["aegis_plugin_diagnostics"]
