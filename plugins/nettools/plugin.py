"""AEGIS Net Tools plugin: network diagnostics and authorized security assessment.

All logic lives in aegis/nettools.py; this file builds the screens. Slow work
runs as background jobs (aegis/jobs.py) shown on a JobPage, which the Runtime
redraws while it runs. Any result can be saved to the Field Journal with S.

Assessment tools (discovery, port/service scans, security check, capture) ask
the operator to confirm authorization for each target once per session. The
confirmation is written to logs/aegis.log.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from aegis import nettools as net
from aegis.jobs import Job
from aegis.plugin_api import PluginContext
from aegis.plugin_kit import FormField, FormPage, JobPage, MenuItem, MenuPage, Page, PageStack, TextPage


JOURNAL_CATEGORY = "net-tools"
RULES = """Use these tools only on networks and devices you own, or where you have written permission to test.

Scanning or capturing traffic on networks you do not control can be illegal (in the US, the Computer Fraud and Abuse Act and state laws) and can disrupt equipment.

Assessment tools ask you to confirm authorization for each target. Your confirmation is recorded in logs/aegis.log.

These tools identify and check; they do not exploit, guess passwords, or interfere with traffic."""
SETUP_HELP = """Most tools need system programs. On the Pi run:

  ./scripts/install.sh --nettools

This installs nmap, tcpdump, traceroute, and Bluetooth tools, and gives nmap and tcpdump the network privileges they need, so AEGIS never runs as root.

Without nmap, Discover Hosts falls back to the ARP table (devices the Pi has recently talked to)."""


class NetTools:
    def __init__(self, ctx: PluginContext) -> None:
        self.ctx = ctx
        self.authorized: set[str] = set()
        self.last_target = ""

    # ------------------------------------------------------------ helpers

    def save(self, title: str, text: str) -> str:
        from aegis import journal

        journal.create_entry(JOURNAL_CATEGORY, f"{title}\n\n{text}")
        return "saved to Journal"

    def job(self, title: str, label: str, work: Callable[[Job], object], **kwargs) -> Page:
        return JobPage(title, Job(label, work).start(), saver=self.save, **kwargs)

    def is_authorized(self, key: str) -> bool:
        if key in self.authorized:
            return True
        import ipaddress

        try:
            address = ipaddress.ip_address(key)
        except ValueError:
            return False
        for item in self.authorized:
            try:
                if address in ipaddress.ip_network(item, strict=False):
                    return True
            except ValueError:
                continue
        return False

    def authorize(self, key: str, tool: str, then: Callable[[], Page]) -> Page:
        if self.is_authorized(key):
            return then()

        def submit(values: dict[str, str]) -> Page:
            if values["confirm"].strip().upper() != "YES":
                return TextPage("Not Started", "Authorization was not confirmed, so nothing was scanned.", tool)
            self.authorized.add(key)
            net.log_authorization(key, tool)
            return then()

        return FormPage("Authorization", [FormField(
            "confirm", "Type YES", required=True,
            hint=f"{tool} on {key}. Type YES only if you own it or have written permission to test it.")], submit)

    def target_form(self, title: str, start: Callable[[str], Page], allow_network: bool = False,
                    value: str | None = None, hint: str = "Host name or IP address") -> Page:
        def submit(values: dict[str, str]) -> Page:
            try:
                target = net.validate_target(values["target"], allow_network=allow_network)
            except net.TargetError as exc:
                return TextPage("Check Target", str(exc), title)
            self.last_target = target
            return start(target)

        return FormPage(title, [FormField("target", "Target", value=self.last_target if value is None else value,
                                          required=True, hint=hint)], submit)

    # ------------------------------------------------------------ network

    def status_page(self) -> Page:
        return self.job("Network", "Checking network", lambda job: net.network_status_report(job))

    def wifi_page(self) -> Page:
        return self.job("Wi-Fi", "Scanning Wi-Fi", lambda job: net.wifi_survey(job))

    def bluetooth_page(self) -> Page:
        return self.job("Bluetooth", "Scanning Bluetooth (10 s)", lambda job: net.bluetooth_scan(10, job))

    def usb_page(self) -> Page:
        return TextPage("USB Devices", net.usb_report(), "USB")

    # ------------------------------------------------------------ net tools

    def ping_form(self) -> Page:
        return self.target_form("Ping", lambda t: self.job("Ping", f"Pinging {t}", lambda job: net.ping(t, job)))

    def trace_form(self) -> Page:
        return self.target_form("Traceroute", lambda t: self.job("Route", f"Tracing {t}", lambda job: net.traceroute(t, job)))

    def dns_form(self) -> Page:
        return self.target_form("DNS Lookup", lambda t: self.job("DNS", f"Looking up {t}", lambda job: net.dns_lookup(t, job)))

    def port_check_form(self) -> Page:
        def submit(values: dict[str, str]) -> Page:
            try:
                target = net.validate_target(values["target"])
                ports = net.parse_ports(values["ports"])
            except net.TargetError as exc:
                return TextPage("Check Input", str(exc), "Port Check")
            self.last_target = target
            return self.job("Ports", f"Checking {len(ports)} ports", lambda job: net.check_ports(target, ports, job=job))

        return FormPage("Port Check", [
            FormField("target", "Target", value=self.last_target, required=True, hint="Host name or IP address"),
            FormField("ports", "Ports", value="22,80,443", required=True, hint="Up to 64, comma separated"),
        ], submit)

    def subnet_form(self) -> Page:
        def submit(values: dict[str, str]) -> Page:
            try:
                return TextPage("Subnet", net.subnet_report(values["cidr"]), "Subnet")
            except net.TargetError as exc:
                return TextPage("Check Input", str(exc), "Subnet")

        local = net.local_network() or "192.168.1.0/24"
        return FormPage("Subnet Calculator", [FormField("cidr", "Address/prefix", value=local, required=True,
                                                        hint="Example: 192.168.1.20/24")], submit)

    # ------------------------------------------------------------ assessment

    def discover_form(self) -> Page:
        def start(target: str) -> Page:
            return self.authorize(target, "Host discovery", lambda: self.job(
                "Hosts", f"Discovering hosts on {target}", lambda job: net.discover_hosts(target, job),
                summary=lambda hosts: f"{len(hosts)} hosts up on {target}", rows=self.host_rows))

        return self.target_form("Discover Hosts", start, allow_network=True, value=net.local_network() or "",
                                hint="Network range (your LAN is filled in) or one host")

    def host_rows(self, hosts: list[net.Host]):
        return [(host.label, lambda h=host: self.host_menu(h.address, h.label)) for host in hosts]

    def host_menu(self, target: str, label: str = "") -> Page:
        return MenuPage(label or target, [
            MenuItem("Ping", lambda: self.job("Ping", f"Pinging {target}", lambda job: net.ping(target, job))),
            MenuItem("Port Scan (top 100)", lambda: self.port_scan(target, False)),
            MenuItem("Service Scan", lambda: self.port_scan(target, True)),
            MenuItem("Security Check", lambda: self.audit(target)),
            MenuItem("TLS Check (443)", lambda: self.job("TLS", f"Checking TLS on {target}",
                                                         lambda job: net.tls_check(target, 443, job=job))),
            MenuItem("HTTP Headers (80)", lambda: self.job("HTTP", f"Checking {target}",
                                                           lambda job: net.http_headers_check(target, 80, job=job))),
        ])

    def port_scan(self, target: str, services: bool) -> Page:
        tool = "Service scan" if services else "Port scan"

        def run(job: Job):
            result = net.scan_ports(target, services, job)
            return result if isinstance(result, str) else net.format_ports(result)

        return self.authorize(target, tool, lambda: self.job(tool, f"{tool} of {target}", run))

    def audit(self, target: str) -> Page:
        return self.authorize(target, "Security check", lambda: self.job(
            "Security Check", f"Checking {target} (can take minutes)", lambda job: net.security_audit(target, job)))

    def scan_form(self, services: bool) -> Page:
        return self.target_form("Service Scan" if services else "Port Scan", lambda t: self.port_scan(t, services))

    def audit_form(self) -> Page:
        return self.target_form("Security Check", self.audit)

    def tls_form(self) -> Page:
        def submit(values: dict[str, str]) -> Page:
            try:
                target = net.validate_target(values["target"])
                (port,) = net.parse_ports(values["port"])[:1]
            except net.TargetError as exc:
                return TextPage("Check Input", str(exc), "TLS")
            self.last_target = target
            return self.job("TLS", f"Checking TLS on {target}", lambda job: net.tls_check(target, port, job=job))

        return FormPage("TLS Check", [FormField("target", "Target", value=self.last_target, required=True),
                                      FormField("port", "Port", value="443", required=True)], submit)

    def http_form(self) -> Page:
        def submit(values: dict[str, str]) -> Page:
            try:
                target = net.validate_target(values["target"])
                (port,) = net.parse_ports(values["port"])[:1]
            except net.TargetError as exc:
                return TextPage("Check Input", str(exc), "HTTP")
            self.last_target = target
            tls = port in (443, 8443)
            return self.job("HTTP", f"Checking {target}", lambda job: net.http_headers_check(target, port, tls, job=job))

        return FormPage("HTTP Headers", [FormField("target", "Target", value=self.last_target, required=True),
                                         FormField("port", "Port", value="80", required=True,
                                                   hint="443 or 8443 use HTTPS")], submit)

    def capture_form(self) -> Page:
        interface = next((i.name for i in net.interfaces() if i.up and i.ipv4 and not i.name.startswith("lo")), "wlan0")

        def submit(values: dict[str, str]) -> Page:
            try:
                seconds = max(5, min(int(values["seconds"]), 300))
            except ValueError:
                return TextPage("Check Input", "Seconds must be a number from 5 to 300.", "Capture")
            name = values["interface"].strip()
            folder = Path(self.ctx.root) / "logs" / "captures"
            return self.authorize(f"capture:{name}", "Packet capture", lambda: self.job(
                "Capture", f"Capturing on {name} for {seconds} s",
                lambda job: self._capture(name, seconds, folder, job)))

        return FormPage("Packet Capture", [
            FormField("interface", "Interface", value=interface, required=True, hint="Your network interface"),
            FormField("seconds", "Seconds", value="30", required=True, hint="5 to 300; stops at 5000 packets"),
        ], submit)

    @staticmethod
    def _capture(name: str, seconds: int, folder: Path, job: Job) -> str:
        try:
            return net.capture_packets(name, seconds, folder, job)
        except net.TargetError as exc:
            return str(exc)

    # ------------------------------------------------------------ menus

    def root_page(self) -> Page:
        network = MenuPage("Network", [
            MenuItem("Status", self.status_page),
            MenuItem("Wi-Fi Survey", self.wifi_page),
            MenuItem("Bluetooth Scan", self.bluetooth_page),
            MenuItem("USB Devices", self.usb_page),
        ])
        tools = MenuPage("Net Tools", [
            MenuItem("Ping", self.ping_form),
            MenuItem("Traceroute", self.trace_form),
            MenuItem("DNS Lookup", self.dns_form),
            MenuItem("Port Check", self.port_check_form),
            MenuItem("Subnet Calculator", self.subnet_form),
        ])
        assess = MenuPage("Assessment", [
            MenuItem("Discover Hosts", self.discover_form),
            MenuItem("Port Scan", lambda: self.scan_form(False)),
            MenuItem("Service Scan", lambda: self.scan_form(True)),
            MenuItem("Security Check", self.audit_form),
            MenuItem("TLS Check", self.tls_form),
            MenuItem("HTTP Headers", self.http_form),
            MenuItem("Packet Capture", self.capture_form),
        ], intro="Authorized targets only. See Rules of Use.")
        return MenuPage("Net Tools", [
            MenuItem("Network", lambda: network),
            MenuItem("Net Tools", lambda: tools),
            MenuItem("Security Assessment", lambda: assess),
            MenuItem("Rules of Use", lambda: TextPage("Rules of Use", RULES, "Rules")),
            MenuItem("Setup Help", lambda: TextPage("Setup", SETUP_HELP, "Setup")),
        ], intro="Results: press S to save to the Journal.")


def create_screen(ctx: PluginContext) -> PageStack:
    return PageStack(NetTools(ctx).root_page())
