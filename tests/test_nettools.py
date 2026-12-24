import socket
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from aegis import nettools as net
from aegis.jobs import Job
from aegis.plugin_host import PluginHost
from aegis.plugin_kit import FormPage, JobPage, PageStack, TextPage
from aegis.plugins import discover_plugins


# ---------- targets ----------

@pytest.mark.parametrize("text, expected", [
    ("192.168.1.10", "192.168.1.10"),
    (" router.lan ", "router.lan"),
    ("Example.COM.", "example.com"),
    ("fe80::1", "fe80::1"),
])
def test_valid_targets(text, expected):
    assert net.validate_target(text) == expected


@pytest.mark.parametrize("text", ["", "-oX", "--script=evil", "a b", "host;rm", "$(id)", "a|b", "`x`",
                                  "999.1.1.1", "host'"])
def test_unsafe_or_invalid_targets_are_refused(text):
    with pytest.raises(net.TargetError):
        net.validate_target(text)


def test_network_ranges_are_limited():
    assert net.validate_target("192.168.1.7/24", allow_network=True) == "192.168.1.0/24"
    with pytest.raises(net.TargetError):
        net.validate_target("10.0.0.0/8", allow_network=True)
    with pytest.raises(net.TargetError):
        net.validate_target("192.168.1.0/24")


def test_local_targets():
    assert net.is_local_target("192.168.1.0/24") and net.is_local_target("127.0.0.1")
    assert not net.is_local_target("8.8.8.8") and not net.is_local_target("example.com")


def test_ports_and_subnets():
    assert net.parse_ports("22, 80 443") == [22, 80, 443]
    for bad in ("0", "70000", "ssh", ""):
        with pytest.raises(net.TargetError):
            net.parse_ports(bad)
    report = net.subnet_report("192.168.1.20/24")
    assert "Usable hosts: 254" in report and "First: 192.168.1.1" in report and "Last: 192.168.1.254" in report


# ---------- parsers ----------

NMAP_XML = """<?xml version="1.0"?>
<nmaprun>
 <host><status state="up"/>
  <address addr="192.168.1.1" addrtype="ipv4"/>
  <address addr="AA:BB:CC:DD:EE:FF" addrtype="mac" vendor="Netgear"/>
  <hostnames><hostname name="router.lan"/></hostnames>
  <ports>
   <port protocol="tcp" portid="23"><state state="open"/><service name="telnet"/></port>
   <port protocol="tcp" portid="22"><state state="open"/><service name="ssh" product="OpenSSH" version="5.3"/></port>
   <port protocol="tcp" portid="21"><state state="open"/><service name="ftp"/>
     <script id="ftp-anon" output="Anonymous FTP login allowed (FTP code 230)"/></port>
   <port protocol="tcp" portid="443"><state state="closed"/><service name="https"/></port>
  </ports>
 </host>
 <host><status state="down"/><address addr="192.168.1.2" addrtype="ipv4"/></host>
</nmaprun>"""


def test_parse_nmap_xml_and_audit_findings():
    (host,) = net.parse_nmap_xml(NMAP_XML)
    assert (host.address, host.hostname, host.vendor) == ("192.168.1.1", "router.lan", "Netgear")
    assert [p.number for p in host.ports if p.state == "open"] == [23, 22, 21]
    titles = [(f.severity, f.title) for f in net.audit_findings(host)]
    assert titles[0][0] == "HIGH"
    assert ("HIGH", "Telnet is open") in titles
    assert ("HIGH", "FTP allows anonymous login") in titles
    assert any("Old SSH server" in t for _, t in titles)
    assert "telnet" in net.format_ports(host) and "443" not in net.format_ports(host)


def test_parse_nmap_garbage_is_empty():
    assert net.parse_nmap_xml("not xml") == []


def test_wifi_parsing_handles_escaped_colons_and_advises_channel():
    output = "Home\\:Net:80:6:WPA2\nCafe:40:1:\n:20:6:WPA1 WPA2\nbad line\n"
    networks = net.parse_nmcli_wifi(output)
    assert [(n.ssid, n.signal, n.channel) for n in networks] == [("Home:Net", 80, 6), ("Cafe", 40, 1), ("(hidden)", 20, 6)]
    assert networks[1].security == "open"
    assert "Least crowded: channel 11" in net.channel_advice(networks)


def test_ping_summaries():
    linux = "4 packets transmitted, 4 received, 0% packet loss, time 3004ms\nrtt min/avg/max/mdev = 1.1/2.5/3.0/0.4 ms"
    windows = "Packets: Sent = 4, Received = 3, Lost = 1 (25% loss),\nMinimum = 1ms, Maximum = 9ms, Average = 4ms"
    assert net.summarize_ping(linux) == "Packet loss: 0%\nAverage time: 2.5 ms"
    assert net.summarize_ping(windows) == "Packet loss: 25%\nAverage time: 4 ms"
    assert net.summarize_ping("") == "No reply."


def test_bluetooth_parsing():
    output = ("[NEW] Device 11:22:33:44:55:66 Meshtastic_ab12\n"
              "[CHG] Device 11:22:33:44:55:66 RSSI: -60\n"
              "[NEW] Device AA:BB:CC:DD:EE:01 AA-BB-CC-DD-EE-01\n"
              "[NEW] Device AA:BB:CC:DD:EE:02 \n")
    devices = dict(net.parse_bluetoothctl(output))
    assert devices["11:22:33:44:55:66"] == "Meshtastic_ab12"
    assert "AA:BB:CC:DD:EE:02" in devices


# ---------- commands and jobs ----------

def test_missing_tool_is_a_friendly_message():
    result = net.run_command(["definitely-not-a-real-tool-aegis"])
    assert result.missing and "install.sh --nettools" in result.problem("definitely-not-a-real-tool-aegis")


def test_job_cancel_kills_the_running_command():
    job = Job("sleep", lambda j: net.run_command([sys.executable, "-c", "import time; time.sleep(30)"], job=j)).start()
    for _ in range(50):
        if job.process is not None:
            break
        threading.Event().wait(0.05)
    job.cancel()
    job.wait(10)
    assert not job.running and job.result.cancelled


def test_job_errors_are_contained():
    def boom(job):
        raise RuntimeError("bad")

    job = Job("boom", boom).start()
    job.wait(5)
    assert "boom failed" in job.error and "logs/aegis.log" in job.error


def test_port_check_open_and_closed():
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen()
    open_port = server.getsockname()[1]
    closed = socket.socket()
    closed.bind(("127.0.0.1", 0))
    closed_port = closed.getsockname()[1]
    closed.close()
    try:
        report = net.check_ports("127.0.0.1", [open_port, closed_port], timeout=1)
    finally:
        server.close()
    lines = report.splitlines()
    assert any(str(open_port) in line and line.endswith("open") for line in lines)
    assert any(str(closed_port) in line and ("closed" in line or "no answer" in line) for line in lines)


def test_http_header_check_reports_missing_headers():
    class Handler(BaseHTTPRequestHandler):
        def do_HEAD(self):
            self.send_response(200)
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.handle_request, daemon=True)
    thread.start()
    try:
        report = net.http_headers_check("127.0.0.1", server.server_address[1], timeout=5)
    finally:
        thread.join(5)
        server.server_close()
    assert "Status: 200" in report
    states = {line.split()[1]: line.split()[0] for line in report.splitlines() if line.startswith("  ")}
    assert states["X-Frame-Options"] == "ok"
    assert states["Content-Security-Policy"] == "MISSING"
    assert "Plain HTTP" in report


def test_capture_refuses_bad_interface_names(tmp_path):
    with pytest.raises(net.TargetError):
        net.capture_packets("eth0;rm -rf /", 5, tmp_path)


# ---------- plugin ----------

def open_nettools():
    plugin = next(p for p in discover_plugins() if p.plugin_id == "nettools")
    session = PluginHost().open(plugin)
    assert session.ok, session.error
    return session.screen, sys.modules["aegis_plugin_nettools"]


def type_into(stack: PageStack, text: str) -> None:
    for ch in text:
        stack.handle_key(ch, ch)
    stack.handle_key("enter", None)


def menu_index(stack: PageStack, label: str) -> int:
    return [item.label for item in stack.top.items].index(label)


def test_assessment_requires_authorization_and_validates_targets(monkeypatch):
    stack, mod = open_nettools()
    calls = []
    monkeypatch.setattr(mod.net, "log_authorization", lambda target, tool: calls.append((target, tool)))
    monkeypatch.setattr(mod.net, "scan_ports", lambda target, services, job=None: net.parse_nmap_xml(NMAP_XML)[0])

    stack.select(menu_index(stack, "Security Assessment"))
    stack.select(menu_index(stack, "Port Scan"))
    assert isinstance(stack.top, FormPage)

    stack.handle_key("ctrl+u", None)
    type_into(stack, "-oX")
    assert isinstance(stack.top, TextPage) and stack.top.title == "Check Target"
    stack.handle_key("escape", None)

    stack.select(menu_index(stack, "Port Scan"))
    stack.handle_key("ctrl+u", None)
    type_into(stack, "192.168.1.1")
    assert stack.top.title == "Authorization"
    type_into(stack, "no")
    assert stack.top.title == "Not Started" and calls == []
    stack.handle_key("escape", None)

    stack.select(menu_index(stack, "Port Scan"))
    type_into(stack, "")  # keeps the last target
    type_into(stack, "YES")
    assert isinstance(stack.top, JobPage)
    assert calls == [("192.168.1.1", "Port scan")]
    stack.top.job.wait(5)
    assert "23/tcp telnet" in stack.top.render(0)
    assert stack.is_live() is False


def test_authorized_network_covers_its_hosts():
    _, mod = open_nettools()
    tools = mod.NetTools.__new__(mod.NetTools)
    tools.authorized = {"192.168.1.0/24"}
    assert tools.is_authorized("192.168.1.50")
    assert not tools.is_authorized("192.168.2.50")


def test_job_page_is_live_and_saves_to_journal(isolated_field_data):
    gate = threading.Event()
    job = Job("wait", lambda j: (gate.wait(5), "Result line")[1]).start()
    saved = {}

    def saver(title, text):
        from aegis import journal

        saved["path"] = journal.create_entry("net-tools", f"{title}\n\n{text}")
        return "saved to Journal"

    page = JobPage("Test", job, saver=saver)
    stack = PageStack(page)
    assert stack.is_live() and "Working" in page.footer and page.item_count() == 0
    gate.set()
    job.wait(5)
    assert not stack.is_live() and page.render(0) == "Result line"
    assert stack.handle_key("s", "s") is True
    assert page.status() == "Test: saved to Journal"
    journal_root, _ = isolated_field_data
    assert saved["path"].parent == journal_root / "net-tools"
    assert "Result line" in saved["path"].read_text(encoding="utf-8")


def test_escape_cancels_running_job():
    gate = threading.Event()
    job = Job("wait", lambda j: gate.wait(5)).start()
    stack = PageStack(TextPage("Root", "root"))
    stack.push(JobPage("Test", job))
    assert stack.handle_key("escape", None) is True
    assert job.cancel_requested.is_set() and len(stack.pages) == 1
    gate.set()


def test_every_menu_page_renders():
    stack, _ = open_nettools()
    for label in ("Network", "Net Tools", "Security Assessment", "Rules of Use", "Setup Help"):
        stack.select(menu_index(stack, label))
        assert stack.render(0)
        stack.handle_key("escape", None)
