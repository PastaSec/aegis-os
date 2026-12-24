"""Network, diagnostics, and authorized security-assessment helpers.

Business logic for the Net Tools plugin. Nothing here draws the screen.

Safety rules:
- Commands run without a shell, from argument lists, with timeouts.
- Every operator-typed target passes ``validate_target`` first, which refuses
  anything that could be read as a command-line option (leading ``-``),
  whitespace, shell characters, and ranges too large for a Pi to scan.
- Long work runs in a ``Job`` (a thread) that the screen polls and the
  operator can cancel; a running command is killed on cancel.
- Assessment tools are assessment only: discovery, port and service
  identification, TLS and HTTP header checks, and nmap's "safe" scripts.
  No exploitation, credential attacks, or traffic interference.
"""
from __future__ import annotations

import ipaddress
import os
import platform
import re
import shutil
import socket
import ssl
import subprocess
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from aegis.jobs import Job
from aegis.log import get_logger


MAX_SCAN_HOSTS = 1024          # a /22; larger ranges take too long on a Pi 3
DEFAULT_TIMEOUT_S = 120
HOSTNAME = re.compile(r"^(?=.{1,253}$)([A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?)(\.[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*\.?$")
IS_WINDOWS = platform.system() == "Windows"


# ---------------------------------------------------------------- targets

class TargetError(ValueError):
    """An operator-typed target was refused."""


def validate_target(text: str, allow_network: bool = False) -> str:
    """Return a clean host, IP address, or (if allowed) CIDR network."""
    value = (text or "").strip()
    if not value:
        raise TargetError("Enter a host name or IP address.")
    if value.startswith("-") or any(ch.isspace() for ch in value) or re.search(r"[;&|`$<>\\\"'(){}\[\]*?!]", value):
        raise TargetError("That is not a host name or IP address.")
    if "/" in value:
        if not allow_network:
            raise TargetError("Enter a single host here, not a network range.")
        try:
            network = ipaddress.ip_network(value, strict=False)
        except ValueError as exc:
            raise TargetError("That network range is not valid (example: 192.168.1.0/24).") from exc
        if network.num_addresses > MAX_SCAN_HOSTS:
            raise TargetError(f"Range too large for a Pi: at most {MAX_SCAN_HOSTS} addresses (a /22).")
        return str(network)
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        pass
    if HOSTNAME.match(value) and not value.replace(".", "").isdigit():
        return value.rstrip(".").lower()
    raise TargetError("That is not a host name or IP address.")


def is_local_target(target: str) -> bool:
    """True for private, loopback, and link-local addresses and networks."""
    try:
        net = ipaddress.ip_network(target, strict=False)
    except ValueError:
        return False
    return net.is_private or net.is_loopback or net.is_link_local


# ---------------------------------------------------------------- commands

@dataclass
class CommandResult:
    returncode: int
    output: str
    error: str = ""
    missing: bool = False
    timed_out: bool = False
    cancelled: bool = False

    @property
    def ok(self) -> bool:
        return self.returncode == 0 and not (self.missing or self.timed_out or self.cancelled)

    def problem(self, tool: str) -> str:
        if self.missing:
            return f"{tool} is not installed. Run scripts/install.sh --nettools on the Pi."
        if self.cancelled:
            return "Cancelled."
        if self.timed_out:
            return f"{tool} took too long and was stopped."
        detail = (self.error or self.output).strip().splitlines()
        hint = ""
        if detail and re.search(r"permission|privileged|not permitted|requires root", " ".join(detail), re.I):
            hint = " It needs network privileges: run scripts/install.sh --nettools."
        return f"{tool} failed: {detail[-1][:80] if detail else 'no output'}.{hint}"


def run_command(args: list[str], timeout: float = DEFAULT_TIMEOUT_S, job: Job | None = None,
                env: dict[str, str] | None = None) -> CommandResult:
    if shutil.which(args[0]) is None:
        return CommandResult(127, "", missing=True)
    if job and job.cancel_requested.is_set():
        return CommandResult(-1, "", cancelled=True)
    try:
        proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                errors="replace", env={**os.environ, **(env or {})})
    except OSError as exc:
        return CommandResult(126, "", str(exc))
    if job:
        job.process = proc
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        out, err = proc.communicate()
        return CommandResult(-1, out, err, timed_out=True)
    finally:
        if job:
            job.process = None
    if job and job.cancel_requested.is_set():
        return CommandResult(-1, out, err, cancelled=True)
    return CommandResult(proc.returncode, out, err)


# ---------------------------------------------------------------- network status

@dataclass
class Interface:
    name: str
    up: bool
    ipv4: list[str]
    mac: str = ""
    speed: int = 0


def interfaces() -> list[Interface]:
    import psutil

    stats = psutil.net_if_stats()
    result = []
    for name, addrs in sorted(psutil.net_if_addrs().items()):
        ipv4 = [f"{a.address}/{_prefix(a.netmask)}" for a in addrs if a.family == socket.AF_INET]
        mac = next((a.address for a in addrs if getattr(psutil, "AF_LINK", None) == a.family), "")
        st = stats.get(name)
        result.append(Interface(name, bool(st and st.isup), ipv4, mac, int(st.speed) if st else 0))
    return result


def _prefix(netmask: str | None) -> int:
    try:
        return ipaddress.IPv4Network(f"0.0.0.0/{netmask}").prefixlen
    except (ValueError, TypeError):
        return 32


def local_network() -> str | None:
    """The first private IPv4 network on an up, non-loopback interface."""
    for iface in interfaces():
        if not iface.up or iface.name.startswith(("lo", "docker", "veth", "br-")):
            continue
        for cidr in iface.ipv4:
            net = ipaddress.ip_interface(cidr).network
            if net.is_private and not net.is_loopback and not net.is_link_local:
                if net.num_addresses > MAX_SCAN_HOSTS:
                    net = ipaddress.ip_interface(f"{ipaddress.ip_interface(cidr).ip}/24").network
                return str(net)
    return None


def default_gateway() -> str:
    result = run_command(["ip", "route", "show", "default"], timeout=5)
    match = re.search(r"default via (\S+)(?: dev (\S+))?", result.output) if result.ok else None
    return f"{match.group(1)} ({match.group(2)})" if match and match.group(2) else (match.group(1) if match else "n/a")


def dns_servers(path: Path = Path("/etc/resolv.conf")) -> list[str]:
    try:
        return re.findall(r"^\s*nameserver\s+(\S+)", path.read_text(encoding="utf-8"), re.M)
    except OSError:
        return []


def internet_reachable(timeout: float = 2.0) -> bool:
    for host in ("1.1.1.1", "8.8.8.8", "9.9.9.9"):
        try:
            with socket.create_connection((host, 53), timeout=timeout):
                return True
        except OSError:
            continue
    return False


def network_status_report(job: Job | None = None) -> str:
    lines = []
    for iface in interfaces():
        if iface.name.startswith(("lo", "Loopback")):
            continue
        state = "up" if iface.up else "down"
        speed = f", {iface.speed} Mb/s" if iface.speed else ""
        lines.append(f"{iface.name}: {state}{speed}")
        lines += [f"  {addr}" for addr in iface.ipv4]
    lines += ["", f"Gateway: {default_gateway()}", "DNS: " + (", ".join(dns_servers()) or "n/a"),
              f"Local network: {local_network() or 'none'}"]
    online = internet_reachable()
    lines += ["", "Internet: reachable" if online else "Internet: unreachable (normal when offline)"]
    return "\n".join(lines)


# ---------------------------------------------------------------- ping, trace, dns, ports

def ping_args(target: str, count: int = 4) -> list[str]:
    return ["ping", "-n", str(count), "-w", "2000", target] if IS_WINDOWS else ["ping", "-c", str(count), "-W", "2", target]


def summarize_ping(output: str) -> str:
    loss = re.search(r"(\d+(?:\.\d+)?)% (?:packet )?loss", output)
    rtt = re.search(r"= [\d.]+/([\d.]+)/", output) or re.search(r"Average = (\d+)ms", output)
    if not loss:
        return "No reply."
    text = f"Packet loss: {loss.group(1)}%"
    if rtt:
        text += f"\nAverage time: {rtt.group(1)} ms"
    return text


def ping(target: str, job: Job | None = None) -> str:
    result = run_command(ping_args(target), timeout=20, job=job)
    if result.missing or result.cancelled:
        return result.problem("ping")
    return f"Ping {target}\n\n{summarize_ping(result.output)}"


def traceroute(target: str, job: Job | None = None) -> str:
    for args in (["traceroute", "-n", "-w", "2", "-q", "1", "-m", "20", target], ["tracepath", "-n", "-m", "20", target],
                 ["tracert", "-d", "-h", "20", "-w", "2000", target]):
        result = run_command(args, timeout=90, job=job)
        if result.missing:
            continue
        if result.cancelled:
            return "Cancelled."
        hops = [line.strip() for line in result.output.splitlines() if re.match(r"^\s*\d+[:\s]", line)]
        return f"Route to {target}\n\n" + ("\n".join(hops) or result.problem(args[0]))
    return "No traceroute tool is installed. Run scripts/install.sh --nettools."


def dns_lookup(target: str, job: Job | None = None) -> str:
    lines = [f"Lookup {target}", ""]
    try:
        infos = socket.getaddrinfo(target, None)
        addresses = sorted({info[4][0] for info in infos})
        lines += ["Addresses:"] + [f"  {a}" for a in addresses]
    except socket.gaierror:
        lines.append("Name not found (no DNS, or offline).")
        addresses = []
    for address in addresses[:3] if addresses else ([target] if _is_ip(target) else []):
        try:
            lines.append(f"Reverse {address}: {socket.gethostbyaddr(address)[0]}")
        except (socket.herror, socket.gaierror, OSError):
            lines.append(f"Reverse {address}: none")
    return "\n".join(lines)


def _is_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(value)
        return True
    except ValueError:
        return False


COMMON_PORTS = {21: "FTP", 22: "SSH", 23: "Telnet", 25: "SMTP", 53: "DNS", 80: "HTTP", 443: "HTTPS",
                445: "SMB", 1883: "MQTT", 3389: "RDP", 4403: "Meshtastic", 5900: "VNC", 8080: "HTTP-alt"}


def parse_ports(text: str) -> list[int]:
    ports = []
    for part in re.split(r"[,\s]+", (text or "").strip()):
        if not part:
            continue
        if not part.isdigit() or not 1 <= int(part) <= 65535:
            raise TargetError(f"Not a port number: {part[:10]}")
        ports.append(int(part))
    if not ports or len(ports) > 64:
        raise TargetError("Enter 1 to 64 port numbers, separated by commas.")
    return ports


def check_ports(target: str, ports: list[int], timeout: float = 2.0, job: Job | None = None) -> str:
    lines = [f"Ports on {target}", ""]
    for port in ports:
        if job and job.cancel_requested.is_set():
            lines.append("Cancelled.")
            break
        try:
            with socket.create_connection((target, port), timeout=timeout):
                state = "open"
        except socket.timeout:
            state = "no answer"
        except ConnectionRefusedError:
            state = "closed"
        except OSError as exc:
            state = "unreachable" if "unreachable" in str(exc).lower() else "error"
        lines.append(f"{port:>5} {COMMON_PORTS.get(port, ''):<10} {state}")
    return "\n".join(lines)


def subnet_report(text: str) -> str:
    try:
        iface = ipaddress.ip_interface(text.strip())
    except ValueError as exc:
        raise TargetError("Enter an address with a prefix, like 192.168.1.20/24.") from exc
    net = iface.network
    hosts = net.num_addresses - (2 if net.version == 4 and net.prefixlen < 31 else 0)
    first = net.network_address + (1 if hosts and net.prefixlen < 31 else 0)
    last = net.broadcast_address - (1 if hosts and net.prefixlen < 31 else 0)
    return "\n".join([f"Network: {net}", f"Netmask: {net.netmask}", f"Broadcast: {net.broadcast_address}",
                      f"Usable hosts: {max(hosts, 0)}", f"First: {first}", f"Last: {last}",
                      f"Private: {'yes' if net.is_private else 'no'}"])


# ---------------------------------------------------------------- wifi and bluetooth

@dataclass
class WifiNetwork:
    ssid: str
    signal: int
    channel: int
    security: str


def _split_nmcli(line: str) -> list[str]:
    return [part.replace("\\:", ":") for part in re.split(r"(?<!\\):", line)]


def parse_nmcli_wifi(output: str) -> list[WifiNetwork]:
    networks = []
    for line in output.splitlines():
        parts = _split_nmcli(line)
        if len(parts) < 4:
            continue
        ssid, signal, channel, security = parts[0], parts[1], parts[2], ":".join(parts[3:])
        try:
            networks.append(WifiNetwork(ssid or "(hidden)", int(signal), int(channel), security or "open"))
        except ValueError:
            continue
    return sorted(networks, key=lambda n: -n.signal)


def channel_advice(networks: list[WifiNetwork]) -> str:
    counts = {ch: sum(1 for n in networks if n.channel == ch) for ch in (1, 6, 11)}
    best = min(counts, key=lambda ch: (counts[ch], ch))
    used = ", ".join(f"ch {ch}: {n}" for ch, n in counts.items())
    return f"2.4 GHz use: {used}\nLeast crowded: channel {best}"


def wifi_survey(job: Job | None = None) -> str:
    result = run_command(["nmcli", "-t", "-f", "SSID,SIGNAL,CHAN,SECURITY", "dev", "wifi", "list", "--rescan", "yes"],
                         timeout=30, job=job)
    if not result.ok:
        return result.problem("nmcli")
    networks = parse_nmcli_wifi(result.output)
    if not networks:
        return "No Wi-Fi networks found."
    lines = [f"{len(networks)} networks", ""]
    for n in networks:
        lines.append(f"{n.signal:>3}% ch{n.channel:<3} {n.ssid[:22]}")
        lines.append(f"      {n.security}")
    return "\n".join(lines + ["", channel_advice(networks)])


def parse_bluetoothctl(output: str) -> list[tuple[str, str]]:
    devices: dict[str, str] = {}
    for match in re.finditer(r"Device ((?:[0-9A-F]{2}:){5}[0-9A-F]{2}) ?(.*)", output, re.I):
        address, name = match.group(1).upper(), match.group(2).strip()
        if name and not re.match(r"(RSSI|TxPower|ManufacturerData|ServiceData|UUIDs|Connected|Paired)\b", name):
            devices[address] = name
        else:
            devices.setdefault(address, "")
    return sorted(devices.items(), key=lambda item: item[1] or "~")


def bluetooth_scan(seconds: int = 10, job: Job | None = None) -> str:
    result = run_command(["bluetoothctl", "--timeout", str(seconds), "scan", "on"], timeout=seconds + 10, job=job)
    if result.missing or result.cancelled:
        return result.problem("bluetoothctl")
    devices = parse_bluetoothctl(result.output)
    if not devices:
        return "No Bluetooth devices found (is Bluetooth on?)."
    return f"{len(devices)} devices\n\n" + "\n".join(f"{name[:24] or '(no name)'}\n  {addr}" for addr, name in devices)


# ---------------------------------------------------------------- usb devices

KNOWN_USB = {
    ("0483", "5740"): "Flipper Zero",
    ("303a", "1001"): "ESP32-S3 (Meshtastic?)",
    ("10c4", "ea60"): "CP210x serial (Meshtastic?)",
    ("1a86", "7523"): "CH340 serial (Meshtastic?)",
    ("1a86", "55d4"): "CH9102 serial (Meshtastic?)",
    ("239a", "8029"): "Adafruit / RAK nRF52 (Meshtastic?)",
    ("1546", "01a7"): "u-blox GPS",
    ("067b", "2303"): "PL2303 serial (GPS?)",
    ("0bda", "2838"): "RTL-SDR radio receiver",
}


def usb_devices(root: Path = Path("/sys/bus/usb/devices")) -> list[str]:
    lines = []
    try:
        entries = sorted(root.iterdir())
    except OSError:
        return lines
    for entry in entries:
        try:
            vendor = (entry / "idVendor").read_text().strip()
            product = (entry / "idProduct").read_text().strip()
        except OSError:
            continue
        name = KNOWN_USB.get((vendor, product))
        if not name:
            try:
                name = (entry / "product").read_text().strip()
            except OSError:
                name = "USB device"
        lines.append(f"{name[:30]} ({vendor}:{product})")
    return lines


def usb_report() -> str:
    devices = usb_devices()
    serial = sorted(str(p) for pattern in ("ttyUSB*", "ttyACM*") for p in Path("/dev").glob(pattern))
    lines = ["USB devices:"] + ([f"  {d}" for d in devices] or ["  none found"])
    lines += ["", "Serial ports:"] + ([f"  {s}" for s in serial] or ["  none"])
    return "\n".join(lines)


# ---------------------------------------------------------------- nmap

@dataclass
class Port:
    number: int
    protocol: str
    state: str
    service: str = ""
    product: str = ""
    scripts: dict[str, str] = field(default_factory=dict)


@dataclass
class Host:
    address: str
    hostname: str = ""
    mac: str = ""
    vendor: str = ""
    ports: list[Port] = field(default_factory=list)

    @property
    def label(self) -> str:
        extra = self.hostname or self.vendor
        return f"{self.address} {extra}"[:40] if extra else self.address


def parse_nmap_xml(text: str) -> list[Host]:
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return []
    hosts = []
    for node in root.findall("host"):
        status = node.find("status")
        if status is not None and status.get("state") != "up":
            continue
        host = Host("")
        for addr in node.findall("address"):
            if addr.get("addrtype") in ("ipv4", "ipv6"):
                host.address = addr.get("addr", "")
            elif addr.get("addrtype") == "mac":
                host.mac, host.vendor = addr.get("addr", ""), addr.get("vendor", "")
        name = node.find("hostnames/hostname")
        host.hostname = name.get("name", "") if name is not None else ""
        for port in node.findall("ports/port"):
            state = port.find("state")
            svc = port.find("service")
            product = " ".join(filter(None, [svc.get("product", ""), svc.get("version", "")])) if svc is not None else ""
            scripts = {s.get("id", ""): (s.get("output") or "").strip() for s in port.findall("script")}
            host.ports.append(Port(int(port.get("portid", "0")), port.get("protocol", "tcp"),
                                   state.get("state", "") if state is not None else "",
                                   svc.get("name", "") if svc is not None else "", product, scripts))
        if host.address:
            hosts.append(host)
    return hosts


_PRIVILEGED: bool | None = None


def nmap_privileged() -> bool:
    """True when nmap may use raw packets (root, or capabilities from --nettools)."""
    global _PRIVILEGED
    if _PRIVILEGED is None:
        _PRIVILEGED = hasattr(os, "geteuid") and os.geteuid() == 0
        nmap = shutil.which("nmap")
        if not _PRIVILEGED and nmap and shutil.which("getcap"):
            result = run_command(["getcap", nmap], timeout=5)
            _PRIVILEGED = "cap_net_raw" in result.output
    return _PRIVILEGED


def nmap(args: list[str], timeout: float, job: Job | None = None) -> tuple[list[Host], CommandResult]:
    base = ["nmap", "-oX", "-", "--noninteractive"]
    if nmap_privileged() and not (hasattr(os, "geteuid") and os.geteuid() == 0):
        base.append("--privileged")
    result = run_command(base + args, timeout=timeout, job=job)
    return (parse_nmap_xml(result.output) if result.output else []), result


def discover_hosts(network: str, job: Job | None = None) -> list[Host] | str:
    hosts, result = nmap(["-sn", "-T4", network], timeout=180, job=job)
    if result.missing:
        neighbors = arp_neighbors()
        return neighbors or result.problem("nmap")
    if not result.ok and not hosts:
        return result.problem("nmap")
    return hosts


def arp_neighbors() -> list[Host]:
    result = run_command(["ip", "neigh", "show"], timeout=5)
    hosts = []
    for line in result.output.splitlines() if result.ok else []:
        match = re.match(r"(\S+) dev \S+ lladdr (\S+) (\S+)", line)
        if match and match.group(3) != "FAILED":
            hosts.append(Host(match.group(1), mac=match.group(2), vendor="(from ARP table)"))
    return hosts


def scan_ports(target: str, service_detection: bool, job: Job | None = None) -> Host | str:
    args = ["-Pn", "-T4", "--top-ports", "100"] + (["-sV", "--version-light"] if service_detection else []) + [target]
    hosts, result = nmap(args, timeout=300, job=job)
    if not hosts:
        return result.problem("nmap") if not result.ok else f"{target} did not respond."
    return hosts[0]


def format_ports(host: Host) -> str:
    open_ports = [p for p in host.ports if p.state == "open"]
    lines = [f"{host.address} {host.hostname}".strip()]
    if host.vendor or host.mac:
        lines.append(f"{host.vendor} {host.mac}".strip())
    lines.append("")
    if not open_ports:
        return "\n".join(lines + ["No open ports in the top 100."])
    lines.append(f"{len(open_ports)} open:")
    for p in open_ports:
        lines.append(f"{p.number}/{p.protocol} {p.service}")
        if p.product:
            lines.append(f"  {p.product}")
    return "\n".join(lines)


# ---------------------------------------------------------------- security audit

@dataclass
class Finding:
    severity: str   # HIGH, MEDIUM, LOW, INFO
    title: str
    advice: str


RISKY_SERVICES = {
    23: ("HIGH", "Telnet is open", "Telnet sends passwords in clear text. Disable it; use SSH."),
    21: ("MEDIUM", "FTP is open", "FTP sends passwords in clear text. Disable it or use SFTP."),
    445: ("MEDIUM", "Windows file sharing (SMB) is open", "Make sure SMBv1 is off and shares need a password."),
    139: ("MEDIUM", "NetBIOS file sharing is open", "Disable it if not needed."),
    3389: ("MEDIUM", "Remote Desktop is open", "Keep it off untrusted networks and require strong passwords."),
    5900: ("MEDIUM", "VNC remote desktop is open", "VNC is often weakly protected. Require a password or disable it."),
    1883: ("MEDIUM", "MQTT without TLS is open", "Require a username and password, or use port 8883 with TLS."),
    1900: ("LOW", "UPnP is open", "UPnP lets devices open router ports by themselves. Disable it on the router if unused."),
    80: ("LOW", "Web page without encryption (HTTP)", "Logins on this page can be read on the network. Prefer HTTPS."),
    8080: ("LOW", "Web page without encryption (HTTP 8080)", "Often an admin page. Prefer HTTPS and a strong password."),
    161: ("MEDIUM", "SNMP is open", "Change default community strings (public/private) or disable SNMP."),
    6379: ("HIGH", "Redis is open", "Redis has no password by default. Bind it to localhost."),
    27017: ("HIGH", "MongoDB is open", "Require authentication and bind it to localhost."),
}


def audit_findings(host: Host) -> list[Finding]:
    findings = []
    for port in host.ports:
        if port.state != "open":
            continue
        risky = RISKY_SERVICES.get(port.number)
        if risky:
            findings.append(Finding(*risky))
        for script, output in port.scripts.items():
            low = output.lower()
            if script == "ftp-anon" and "allowed" in low:
                findings.append(Finding("HIGH", "FTP allows anonymous login", "Disable anonymous FTP."))
            elif script == "smb-security-mode" and "message_signing: disabled" in low:
                findings.append(Finding("MEDIUM", "SMB signing disabled", "Enable SMB signing."))
            elif script == "ssl-cert" and _cert_expired(output):
                findings.append(Finding("MEDIUM", f"Expired certificate on port {port.number}", "Renew the certificate."))
            elif script == "http-title" and re.search(r"router|login|admin|setup", low):
                findings.append(Finding("INFO", f"Admin page on port {port.number}: {output[:40]}",
                                        "Make sure the default password was changed."))
            elif script == "sshv1" and "supports sshv1" in low:
                findings.append(Finding("HIGH", "SSH protocol 1 supported", "Disable SSHv1."))
        if port.service == "ssh" and re.search(r"OpenSSH[_ ]([1-6])\.", port.product):
            findings.append(Finding("MEDIUM", f"Old SSH server ({port.product[:24]})", "Update the device's firmware or OS."))
    order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2, "INFO": 3}
    return sorted(findings, key=lambda f: order.get(f.severity, 9))


def _cert_expired(output: str) -> bool:
    match = re.search(r"Not valid after:\s*(\d{4}-\d{2}-\d{2})", output)
    return bool(match) and match.group(1) < datetime.now(timezone.utc).strftime("%Y-%m-%d")


def security_audit(target: str, job: Job | None = None) -> str:
    hosts, result = nmap(["-Pn", "-T4", "--top-ports", "100", "-sV", "--version-light",
                          "--script", "default and safe", target], timeout=600, job=job)
    if not hosts:
        return result.problem("nmap") if not result.ok else f"{target} did not respond."
    host = hosts[0]
    findings = audit_findings(host)
    lines = [f"Security check: {host.address}", ""]
    if findings:
        lines.append(f"{len(findings)} findings:")
        for f in findings:
            lines += ["", f"[{f.severity}] {f.title}", f"  {f.advice}"]
    else:
        lines.append("No common risks found in the top 100 ports.")
    lines += ["", "-- Open ports --", format_ports(host)]
    lines += ["", "Not a full penetration test: this checks", "common, well-known risks only."]
    return "\n".join(lines)


# ---------------------------------------------------------------- tls and http

def tls_check(target: str, port: int = 443, timeout: float = 5.0, job: Job | None = None) -> str:
    lines = [f"TLS {target}:{port}", ""]
    context = ssl.create_default_context()
    verified, reason = True, ""
    try:
        with socket.create_connection((target, port), timeout=timeout) as sock:
            with context.wrap_socket(sock, server_hostname=target) as tls:
                cert, version = tls.getpeercert(), tls.version()
    except ssl.SSLCertVerificationError as exc:
        verified, reason = False, exc.verify_message or "not trusted"
        cert, version = _unverified_cert(target, port, timeout)
    except (OSError, ssl.SSLError) as exc:
        return "\n".join(lines + [f"Could not connect: {type(exc).__name__}"])
    lines.append(f"Protocol: {version or 'unknown'}")
    lines.append("Trusted: yes" if verified else f"Trusted: NO ({reason})")
    if cert:
        lines += _describe_cert(cert)
    elif not verified:
        lines.append("(Certificate details need a trusted chain.)")
    if version in ("TLSv1", "TLSv1.1", "SSLv3"):
        lines.append("[MEDIUM] Old TLS version: update the server.")
    return "\n".join(lines)


def _unverified_cert(target: str, port: int, timeout: float) -> tuple[dict | None, str | None]:
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    try:
        with socket.create_connection((target, port), timeout=timeout) as sock:
            with context.wrap_socket(sock, server_hostname=target) as tls:
                return tls.getpeercert() or None, tls.version()
    except (OSError, ssl.SSLError):
        return None, None


def _describe_cert(cert: dict) -> list[str]:
    def name(field_name: str) -> str:
        parts = dict(item[0] for item in cert.get(field_name, ()) if item)
        return parts.get("commonName") or parts.get("organizationName") or "?"

    lines = [f"Subject: {name('subject')}", f"Issuer: {name('issuer')}"]
    expires = cert.get("notAfter")
    if expires:
        when = datetime.fromtimestamp(ssl.cert_time_to_seconds(expires), timezone.utc)
        days = (when - datetime.now(timezone.utc)).days
        lines.append(f"Expires: {when:%Y-%m-%d} ({days} days)")
        if days < 0:
            lines.append("[MEDIUM] Certificate has expired.")
        elif days < 21:
            lines.append("[LOW] Certificate expires soon.")
    sans = [value for kind, value in cert.get("subjectAltName", ()) if kind == "DNS"]
    if sans:
        lines.append("Names: " + ", ".join(sans[:4]))
    return lines


SECURITY_HEADERS = {
    "strict-transport-security": "HSTS (forces HTTPS)",
    "content-security-policy": "Content-Security-Policy",
    "x-frame-options": "X-Frame-Options (clickjacking)",
    "x-content-type-options": "X-Content-Type-Options",
}


def http_headers_check(target: str, port: int = 80, use_tls: bool = False, timeout: float = 5.0,
                       job: Job | None = None) -> str:
    import http.client

    conn_cls = http.client.HTTPSConnection if use_tls else http.client.HTTPConnection
    kwargs: dict[str, Any] = {"timeout": timeout}
    if use_tls:
        kwargs["context"] = ssl._create_unverified_context()  # inspecting headers, not trust
    conn = conn_cls(target, port, **kwargs)
    try:
        conn.request("HEAD", "/", headers={"User-Agent": "AEGIS-NetTools"})
        response = conn.getresponse()
        headers = {k.lower(): v for k, v in response.getheaders()}
        status = f"{response.status} {response.reason}"
    except (OSError, http.client.HTTPException) as exc:
        return f"Could not reach {target}:{port} ({type(exc).__name__})."
    finally:
        conn.close()
    scheme = "https" if use_tls else "http"
    lines = [f"{scheme}://{target}:{port}/", f"Status: {status}"]
    if headers.get("server"):
        lines.append(f"Server: {headers['server'][:30]}")
    lines += ["", "Security headers:"]
    for key, label in SECURITY_HEADERS.items():
        if key == "strict-transport-security" and not use_tls:
            continue
        lines.append(f"  {'ok' if key in headers else 'MISSING':<7} {label}")
    if not use_tls:
        lines += ["", "[LOW] Plain HTTP: traffic is not encrypted."]
    return "\n".join(lines)


# ---------------------------------------------------------------- capture

def capture_packets(interface: str, seconds: int, folder: Path, job: Job | None = None,
                    now: datetime | None = None) -> str:
    if not re.match(r"^[A-Za-z0-9_.:-]{1,15}$", interface or ""):
        raise TargetError("Not a network interface name.")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"capture-{(now or datetime.now()):%Y%m%d-%H%M%S}-{interface}.pcap"
    result = run_command(["tcpdump", "-i", interface, "-U", "-n", "-c", "5000", "-w", str(path)],
                         timeout=seconds, job=job)
    if result.missing:
        return result.problem("tcpdump")
    if path.exists() and path.stat().st_size > 24:
        size = path.stat().st_size // 1024
        return (f"Saved {path.name}\n{size} KB, {seconds} s or 5000 packets.\n\n"
                f"Folder: logs/captures/\nOpen it in Wireshark on a computer.")
    if result.timed_out:
        return "No packets were captured."
    return result.problem("tcpdump")


def log_authorization(target: str, tool: str) -> None:
    get_logger().info("Net Tools: operator confirmed authorization for %s on %s", tool, target)
