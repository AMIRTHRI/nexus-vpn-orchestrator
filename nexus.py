#!/usr/bin/env python3
"""NEXUS VPN ORCHESTRATOR — personal Xray deployment and host management.

v1.0.0 supports an authenticated VLESS/WebSocket service behind an HTTPS
WebSocket publisher such as InstaBox Public Ports. It never deploys an open
proxy and does not pretend local UDP support proves public UDP reachability.
"""
from __future__ import annotations

import argparse
import base64
import grp
import hashlib
import json
import os
import platform
import pwd
import re
import secrets
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

VERSION = "1.0.0"
GITHUB = "https://github.com/AMIRTHRI/nexus-vpn-orchestrator"
XRAY_API = "https://api.github.com/repos/XTLS/Xray-core/releases/latest"
SERVICE_NAME = "nexus-xray"
SERVICE_FILE = Path("/etc/systemd/system/nexus-xray.service")
SYSCTL_FILE = Path("/etc/sysctl.d/99-nexus-tcp-tuning.conf")
COLORS = {
    "reset": "\033[0m", "cyan": "\033[96m", "blue": "\033[94m",
    "magenta": "\033[95m", "green": "\033[92m", "yellow": "\033[93m",
    "red": "\033[91m", "dim": "\033[2m", "bold": "\033[1m",
}
CAPABILITIES = {
    10: "CAP_NET_BIND_SERVICE", 12: "CAP_NET_ADMIN", 13: "CAP_NET_RAW",
    16: "CAP_SYS_MODULE", 21: "CAP_SYS_ADMIN", 39: "CAP_BPF",
}


class NexusError(RuntimeError):
    """An expected operational error safe to display to the operator."""


def color(text: str, tone: str) -> str:
    if not sys.stdout.isatty() or os.getenv("NO_COLOR"):
        return text
    return f"{COLORS[tone]}{text}{COLORS['reset']}"


def banner() -> None:
    art = r"""
 _   _ _______  __  __ _   _ _____
| \ | | ____\ \/ / | | | / ____|
|  \| |  _|  \  /  | | | | (___
| |\  | |___ /  \  | |_| |\___ \
|_| \_|_____/_/\_\  \___/ |____/
"""
    print(color(art, "cyan"))
    print(color(f" NEXUS VPN ORCHESTRATOR  v{VERSION}", "bold"))
    print(color(" PROGRAMMER : AMIR TAHERI", "magenta"))
    print(color(f" {GITHUB}", "blue"))
    print()


def run_command(
    argv: Sequence[str], *, timeout: float = 20, check: bool = True,
    input_text: str | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run a fixed argument vector. No shell=True is used anywhere."""
    try:
        result = subprocess.run(
            list(argv), input=input_text, capture_output=True, text=True,
            stdin=subprocess.DEVNULL if input_text is None else None,
            timeout=timeout, check=False,
        )
    except FileNotFoundError as exc:
        raise NexusError(f"Required command is not installed: {argv[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise NexusError(f"Command timed out: {argv[0]}") from exc
    if check and result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()[-1200:]
        raise NexusError(f"Command failed ({result.returncode}): {argv[0]}\n{detail}")
    return result


def run_readonly(argv: Sequence[str], timeout: float = 3.0) -> str | None:
    if not argv or not shutil.which(argv[0]):
        return None
    try:
        result = subprocess.run(
            list(argv), stdin=subprocess.DEVNULL, capture_output=True,
            text=True, timeout=timeout, check=False,
        )
        return result.stdout.strip() if result.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def read_file(path: str | Path) -> str | None:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return None


def parse_os_release(raw: str | None) -> dict[str, str]:
    data: dict[str, str] = {}
    if not raw:
        return data
    for line in raw.splitlines():
        if "=" not in line or line.startswith("#"):
            continue
        key, value = line.split("=", 1)
        data[key] = value.strip().strip('"').strip("'")
    return data


def human_bytes(value: int | None) -> str:
    if value is None:
        return "unknown"
    size = float(value)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if size < 1024 or unit == "TiB":
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TiB"


def capability_set() -> tuple[set[str], str]:
    status = read_file("/proc/self/status") or ""
    raw = next((line.split(":", 1)[1].strip() for line in status.splitlines()
                if line.startswith("CapEff:")), None)
    if raw is None:
        return set(), "unknown"
    try:
        mask = int(raw, 16)
    except ValueError:
        return set(), "unknown"
    return {name for bit, name in CAPABILITIES.items() if mask & (1 << bit)}, raw


def container_hint() -> str:
    markers = []
    if Path("/.dockerenv").exists():
        markers.append("Docker marker")
    if Path("/run/.containerenv").exists():
        markers.append("Podman marker")
    cgroup = read_file("/proc/1/cgroup") or ""
    if any(x in cgroup.lower() for x in ("docker", "kubepods", "containerd", "lxc")):
        markers.append("container cgroup")
    return ", ".join(markers) if markers else "not detected (not proof of bare metal)"


def local_port_state(port: int, proto: str) -> str:
    if proto not in {"tcp", "udp"}:
        raise ValueError("proto must be tcp or udp")
    tables = [f"/proc/net/{proto}", f"/proc/net/{proto}6"]
    target = f"{port:04X}"
    found_table = False
    for path in tables:
        raw = read_file(path)
        if raw is None:
            continue
        found_table = True
        for line in raw.splitlines()[1:]:
            fields = line.split()
            if len(fields) > 3 and fields[1].rsplit(":", 1)[-1].upper() == target:
                state = fields[3]
                if proto == "tcp":
                    return "LISTEN" if state == "0A" else f"present(state={state})"
                return "bound"
    return "no local socket found" if found_table else "unknown"


@dataclass
class HostReport:
    os_id: str
    os_name: str
    os_version: str
    kernel: str
    architecture: str
    python: str
    init: str
    container: str
    cpu_count: int | None
    memory_bytes: int | None
    disk_free_bytes: int | None
    tun_exists: bool
    tun_readable: bool
    tun_writable: bool
    cap_net_admin: bool | None
    cap_net_raw: bool | None
    cap_sys_admin: bool | None
    docker: str
    systemd: str
    default_route: str
    interfaces: str
    firewall_tools: list[str]
    ports: dict[str, str]


def collect_report() -> HostReport:
    os_data = parse_os_release(read_file("/etc/os-release"))
    caps, _ = capability_set()
    cap_known = bool(read_file("/proc/self/status"))
    tun = Path("/dev/net/tun")
    try:
        meminfo = read_file("/proc/meminfo") or ""
        mem_kb = next((int(line.split()[1]) for line in meminfo.splitlines()
                       if line.startswith("MemTotal:")), None)
    except (ValueError, IndexError):
        mem_kb = None
    firewall = [name for name in ("nft", "iptables", "ip6tables", "ufw", "firewall-cmd")
                if shutil.which(name)]
    return HostReport(
        os_id=os_data.get("ID", "unknown"),
        os_name=os_data.get("PRETTY_NAME", "unknown"),
        os_version=os_data.get("VERSION_ID", "unknown"),
        kernel=platform.release(),
        architecture=platform.machine(),
        python=platform.python_version(),
        init=(read_file("/proc/1/comm") or "unknown"),
        container=container_hint(),
        cpu_count=os.cpu_count(),
        memory_bytes=mem_kb * 1024 if mem_kb else None,
        disk_free_bytes=shutil.disk_usage("/").free,
        tun_exists=tun.exists(),
        tun_readable=os.access(tun, os.R_OK),
        tun_writable=os.access(tun, os.W_OK),
        cap_net_admin=("CAP_NET_ADMIN" in caps) if cap_known else None,
        cap_net_raw=("CAP_NET_RAW" in caps) if cap_known else None,
        cap_sys_admin=("CAP_SYS_ADMIN" in caps) if cap_known else None,
        docker=run_readonly(["docker", "--version"]) or "not detected",
        systemd=run_readonly(["systemctl", "--version"]) or "not detected",
        default_route=run_readonly(["ip", "route", "show", "default"]) or "unknown",
        interfaces=run_readonly(["ip", "-brief", "address"]) or "unknown",
        firewall_tools=firewall,
        ports={f"{proto}/{port}": local_port_state(port, proto)
               for proto in ("tcp", "udp") for port in (80, 443, 51820, 3478, 18080)},
    )


def yes(value: bool | None) -> str:
    return "yes" if value is True else "no" if value is False else "unknown"


def protocol_matrix(report: HostReport, platform_hint: str = "unknown") -> list[dict[str, str]]:
    linux = sys.platform.startswith("linux")
    tun = report.tun_exists and report.tun_readable and report.tun_writable
    net_admin = report.cap_net_admin
    platform_is_webport = platform_hint.lower() in {"instabox", "https-only", "web-only"}
    return [
        {"option": "VLESS / Xray over WebSocket + HTTPS",
         "status": "SUPPORTED PATH — VERIFY PUBLIC PORT" if platform_is_webport else "CANDIDATE — END-TO-END TEST REQUIRED",
         "reason": "Requires an HTTP WebSocket publisher and a successful authenticated client test."},
        {"option": "Standard WireGuard",
         "status": "NOT DOCUMENTED — UDP INGRESS UNAVAILABLE" if platform_is_webport else "UDP INGRESS UNKNOWN",
         "reason": "Needs public inbound UDP and a successful peer handshake; a local bind is not enough."},
        {"option": "Hysteria2 / TUIC",
         "status": "NOT DOCUMENTED — UDP INGRESS UNAVAILABLE" if platform_is_webport else "UDP INGRESS UNKNOWN",
         "reason": "QUIC is UDP-based; no public UDP capability is assumed."},
        {"option": "AmneziaWG",
         "status": "NOT DOCUMENTED — UDP INGRESS UNAVAILABLE" if platform_is_webport else "UDP INGRESS UNKNOWN",
         "reason": "Userspace mode can avoid a kernel module but does not remove the UDP transport requirement."},
        {"option": "Xray / sing-box TUN mode",
         "status": "HOST CAPABILITY CHECK REQUIRED",
         "reason": f"Linux={yes(linux)}, TUN device usable={yes(tun)}, CAP_NET_ADMIN={yes(net_admin)}."},
    ]


def render_report(report: HostReport) -> None:
    rows = [
        ("OS", f"{report.os_name} ({report.os_id} {report.os_version})"),
        ("Kernel / architecture", f"{report.kernel} / {report.architecture}"),
        ("Python", report.python),
        ("Init / container", f"{report.init} / {report.container}"),
        ("CPU / RAM", f"{report.cpu_count or 'unknown'} cores / {human_bytes(report.memory_bytes)}"),
        ("Free disk", human_bytes(report.disk_free_bytes)),
        ("Docker", report.docker),
        ("systemd", report.systemd.splitlines()[0] if report.systemd != "not detected" else "not detected"),
        ("Default route", report.default_route.replace("\n", " | ")),
        ("Interfaces", report.interfaces.replace("\n", " | ")),
        ("/dev/net/tun", f"exists={yes(report.tun_exists)}, read={yes(report.tun_readable)}, write={yes(report.tun_writable)}"),
        ("CAP_NET_ADMIN", yes(report.cap_net_admin)),
        ("CAP_NET_RAW", yes(report.cap_net_raw)),
        ("CAP_SYS_ADMIN", yes(report.cap_sys_admin)),
        ("Firewall tools", ", ".join(report.firewall_tools) or "not detected"),
    ]
    print(color("HOST PREFLIGHT — READ ONLY", "bold"))
    print(color("─" * 76, "dim"))
    for name, value in rows:
        print(f"{color('•', 'cyan')} {name:<24} {value}")
    print()
    print(color("LOCAL SOCKET TABLES (NOT PUBLIC REACHABILITY)", "bold"))
    for name, value in report.ports.items():
        print(f"  {name:<14} {value}")
    print()
    print("A local listener is not proof of public reachability.")
    print("A VPN is verified only after a real client handshake and traffic test.")
    print()


def print_matrix(report: HostReport, platform_hint: str) -> None:
    print(color("PROTOCOL COMPATIBILITY — CONSERVATIVE ASSESSMENT", "bold"))
    for item in protocol_matrix(report, platform_hint):
        print(f"\n{color(item['option'], 'cyan')}\n  {item['status']}\n  {item['reason']}")
    print()


def default_data_dir(platform_hint: str = "unknown") -> Path:
    if os.getenv("NEXUS_HOME"):
        return Path(os.environ["NEXUS_HOME"]).expanduser()
    if platform_hint.lower() == "instabox" or Path("/data").is_dir():
        return Path("/data/nexus")
    return Path("/opt/nexus")


def paths(home: Path) -> dict[str, Path]:
    return {
        "home": home, "bin": home / "bin", "conf": home / "conf",
        "clients": home / "clients", "backups": home / "backups",
        "logs": home / "logs", "tmp": home / "tmp",
        "binary": home / "bin" / "xray",
        "config": home / "conf" / "config.json",
        "registry": home / "conf" / "clients.json",
        "state": home / "conf" / "state.json",
        "tuning_state": home / "conf" / "tuning.json",
    }


def atomic_write(path: Path, data: str | bytes, mode: int = 0o600,
                 owner: int | None = None, group: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    temp_path = Path(temp_name)
    try:
        os.fchmod(fd, mode)
        if owner is not None or group is not None:
            os.fchown(fd, -1 if owner is None else owner, -1 if group is None else group)
        if isinstance(data, bytes):
            with os.fdopen(fd, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
        else:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
        os.replace(temp_path, path)
    except Exception:
        try:
            os.close(fd)
        except OSError:
            pass
        temp_path.unlink(missing_ok=True)
        raise


def write_json(path: Path, value: Any, mode: int = 0o600,
               owner: int | None = None, group: int | None = None) -> None:
    atomic_write(path, json.dumps(value, ensure_ascii=False, indent=2) + "\n",
                 mode, owner, group)


def load_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default
    except (OSError, json.JSONDecodeError) as exc:
        raise NexusError(f"Could not read valid JSON from {path}: {exc}") from exc


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def http_get(url: str, max_bytes: int = 64 * 1024 * 1024) -> bytes:
    request = urllib.request.Request(
        url, headers={"User-Agent": f"NEXUS-VPN-Orchestrator/{VERSION}",
                      "Accept": "application/vnd.github+json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            data = response.read(max_bytes + 1)
            if len(data) > max_bytes:
                raise NexusError(f"Download exceeded safety limit: {url}")
            return data
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise NexusError(f"Download failed from {url}: {exc}") from exc


def xray_asset_name() -> str:
    machine = platform.machine().lower()
    if machine in {"x86_64", "amd64"}:
        return "Xray-linux-64.zip"
    if machine in {"aarch64", "arm64"}:
        return "Xray-linux-arm64-v8a.zip"
    raise NexusError(f"Unsupported architecture for official Xray asset: {machine}")


def parse_sha256_digest(digest_file: bytes) -> str:
    """Extract Xray's documented 256= SHA256 digest field."""
    match = re.search(rb"(?m)^256=\s*([0-9a-fA-F]{64})\s*$", digest_file)
    if not match:
        raise NexusError("Official Xray .dgst file has no recognizable SHA256 line; refusing install.")
    return match.group(1).decode("ascii").lower()


def fetch_verified_xray(stage: Path) -> tuple[Path, str, str]:
    release_data = json.loads(http_get(XRAY_API, 2 * 1024 * 1024).decode("utf-8"))
    if release_data.get("draft") or release_data.get("prerelease"):
        raise NexusError("GitHub returned a draft/prerelease; refusing non-stable release.")
    tag = str(release_data.get("tag_name", ""))
    if not tag:
        raise NexusError("Latest stable Xray release has no tag.")
    wanted = xray_asset_name()
    assets = {a.get("name"): a for a in release_data.get("assets", [])}
    if wanted not in assets or f"{wanted}.dgst" not in assets:
        raise NexusError(f"Release {tag} does not publish both {wanted} and its .dgst checksum.")
    archive = http_get(assets[wanted]["browser_download_url"])
    digest_file = http_get(assets[f"{wanted}.dgst"]["browser_download_url"], 16 * 1024)
    expected = parse_sha256_digest(digest_file)
    actual = sha256_bytes(archive)
    if not secrets.compare_digest(expected, actual):
        raise NexusError("Xray archive SHA256 verification failed.")
    stage.mkdir(parents=True, exist_ok=True)
    archive_path = stage / wanted
    atomic_write(archive_path, archive, 0o600)
    extracted = None
    with zipfile.ZipFile(archive_path) as zf:
        for info in zf.infolist():
            name = Path(info.filename).name
            if info.is_dir() or name not in {"xray", "geoip.dat", "geosite.dat"}:
                continue
            if info.file_size > 100 * 1024 * 1024:
                raise NexusError(f"Unexpectedly large Xray release member: {name}")
            mode = (info.external_attr >> 16) & 0o170000
            if mode == 0o120000:
                raise NexusError(f"Refusing symlink in Xray archive: {name}")
            payload = zf.read(info)
            target = stage / name
            atomic_write(target, payload, 0o755 if name == "xray" else 0o644)
            if name == "xray":
                extracted = target
    if extracted is None:
        raise NexusError("Official Xray archive did not contain an xray executable.")
    return extracted, tag, actual


def ensure_root() -> None:
    if not hasattr(os, "geteuid") or os.geteuid() != 0:
        raise NexusError("This operation requires root. Run it inside the machine with sudo/root.")


def ensure_systemd() -> None:
    if not shutil.which("systemctl") or not Path("/run/systemd/system").exists():
        raise NexusError("A running systemd instance is required for reliable auto-start and service management.")


def ensure_service_user() -> tuple[int, int, bool]:
    try:
        user = pwd.getpwnam("nexus")
        group = grp.getgrnam("nexus")
        if user.pw_uid == 0 or group.gr_gid == 0:
            raise NexusError("The existing nexus service account is privileged; refusing to use it.")
        return user.pw_uid, group.gr_gid, False
    except KeyError:
        if not shutil.which("useradd"):
            raise NexusError("useradd is required to create an unprivileged Xray service account.")
        run_command(["useradd", "--system", "--user-group", "--no-create-home",
                     "--home-dir", "/nonexistent", "--shell", "/usr/sbin/nologin", "nexus"])
        user = pwd.getpwnam("nexus")
        group = grp.getgrnam("nexus")
        if user.pw_uid == 0 or group.gr_gid == 0:
            raise NexusError("Failed to create an unprivileged service account.")
        return user.pw_uid, group.gr_gid, True


def ensure_dirs(p: dict[str, Path], uid: int, gid: int) -> None:
    for key in ("home", "bin", "conf", "logs", "backups", "clients", "tmp"):
        p[key].mkdir(parents=True, exist_ok=True)
    os.chown(p["home"], 0, gid)
    os.chmod(p["home"], 0o750)
    for key in ("bin", "conf"):
        os.chown(p[key], 0, gid)
        os.chmod(p[key], 0o750)
    os.chown(p["logs"], uid, gid)
    os.chmod(p["logs"], 0o750)
    os.chown(p["backups"], 0, 0)
    os.chmod(p["backups"], 0o700)
    os.chown(p["clients"], 0, 0)
    os.chmod(p["clients"], 0o700)
    os.chown(p["tmp"], 0, 0)
    os.chmod(p["tmp"], 0o700)


def validate_label(label: str) -> str:
    normalized = re.sub(r"[^A-Za-z0-9._-]+", "-", label.strip()).strip("-.")
    if not normalized or len(normalized) > 40:
        raise NexusError("Client label must contain 1–40 letters, numbers, dots, underscores or hyphens.")
    return normalized


def normalize_host(raw: str) -> str:
    try:
        parsed = urllib.parse.urlparse(raw if "://" in raw else f"https://{raw}")
        port = parsed.port
    except ValueError as exc:
        raise NexusError("Invalid HTTPS endpoint URL.") from exc
    if (
        parsed.scheme != "https" or not parsed.hostname or parsed.path not in {"", "/"}
        or parsed.username or parsed.password or parsed.query or parsed.fragment
        or port not in {None, 443}
    ):
        raise NexusError("Endpoint must be an HTTPS hostname on port 443, without credentials or a path.")
    host = parsed.hostname.lower().rstrip(".")
    labels = host.split(".")
    if (
        not re.fullmatch(r"[A-Za-z0-9.-]+", host) or ".." in host
        or any(not label or len(label) > 63 or label.startswith("-") or label.endswith("-")
               for label in labels)
        or len(host) > 253
    ):
        raise NexusError("Invalid public endpoint hostname.")
    return host


def make_vless_uri(host: str, path: str, client_uuid: str, label: str) -> str:
    query = urllib.parse.urlencode({
        "encryption": "none", "security": "tls", "sni": host,
        "type": "ws", "host": host, "path": path,
    }, quote_via=urllib.parse.quote)
    return f"vless://{client_uuid}@{host}:443?{query}#{urllib.parse.quote(label)}"


def xray_server_config(port: int, ws_path: str, clients: list[dict[str, str]], home: Path) -> dict[str, Any]:
    return {
        # Leave logs on stdout/stderr so systemd journals them; never write access
        # metadata into an unmanaged file that can grow without log rotation.
        "log": {"loglevel": "warning"},
        "inbounds": [{
            "tag": "nexus-vless-ws", "listen": "0.0.0.0", "port": port,
            "protocol": "vless",
            "settings": {
                "clients": [{"id": c["uuid"], "email": c["label"]} for c in clients],
                "decryption": "none",
            },
            "streamSettings": {
                "network": "ws", "security": "none",
                "wsSettings": {"path": ws_path},
            },
            "sniffing": {"enabled": False},
        }],
        "outbounds": [
            {"tag": "direct", "protocol": "freedom", "settings": {}},
            {"tag": "blocked", "protocol": "blackhole", "settings": {}},
        ],
    }


def systemd_unit(home: Path) -> str:
    return f"""[Unit]
Description=NEXUS personal VLESS/WebSocket service (Xray-core)
Documentation={GITHUB}
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=nexus
Group=nexus
WorkingDirectory={home}
ExecStart={home}/bin/xray run -config {home}/conf/config.json
Restart=on-failure
RestartSec=3
LimitNOFILE=65535
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ProtectKernelTunables=true
ProtectKernelModules=true
ProtectControlGroups=true
RestrictSUIDSGID=true
LockPersonality=true
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6
ReadWritePaths={home}/logs
UMask=0027

[Install]
WantedBy=multi-user.target
"""


def xray_test(binary: Path, config: Path) -> None:
    result = run_command([str(binary), "run", "-test", "-config", str(config)], timeout=15, check=False)
    if result.returncode != 0:
        raise NexusError("Xray rejected the generated configuration:\n" +
                         (result.stderr or result.stdout or "no diagnostic")[-1600:])


def systemctl(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return run_command(["systemctl", *args], timeout=30, check=check)


def backup_files(home: Path, include_binary: bool = True) -> Path:
    p = paths(home)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest = p["backups"] / f"backup-{stamp}-{secrets.token_hex(3)}"
    dest.mkdir(parents=True, mode=0o700)
    files = [p["config"], p["registry"], p["state"], p["tuning_state"], SERVICE_FILE, SYSCTL_FILE]
    if include_binary:
        files.append(p["binary"])
    manifest: dict[str, str] = {}
    for source in files:
        if source.is_file():
            if source == SERVICE_FILE:
                relative = "system/nexus-xray.service"
            elif source == SYSCTL_FILE:
                relative = "system/99-nexus-tcp-tuning.conf"
            else:
                relative = str(source.relative_to(home))
            target = dest / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            manifest[relative] = sha256_bytes(target.read_bytes())
    write_json(dest / "manifest.json", manifest, 0o600)
    return dest


def load_state(home: Path) -> dict[str, Any]:
    return load_json(paths(home)["state"], {})


def load_registry(home: Path) -> list[dict[str, str]]:
    registry = load_json(paths(home)["registry"], {"clients": []})
    if not isinstance(registry, dict) or not isinstance(registry.get("clients"), list):
        raise NexusError("Client registry format is invalid.")
    return registry["clients"]


def save_client_profile(home: Path, host: str, ws_path: str, client: dict[str, str]) -> Path:
    folder = paths(home)["clients"]
    folder.mkdir(parents=True, exist_ok=True)
    profile = make_vless_uri(host, ws_path, client["uuid"], client["label"])
    target = folder / f"{client['label']}.txt"
    atomic_write(target, profile + "\n", 0o600)
    qr_path = folder / f"{client['label']}.png"
    if shutil.which("qrencode"):
        try:
            run_command(["qrencode", "-o", str(qr_path), "-s", "8"], input_text=profile)
            os.chmod(qr_path, 0o600)
        except NexusError:
            qr_path.unlink(missing_ok=True)
    else:
        try:
            import qrcode
            image = qrcode.make(profile)
            image.save(qr_path)
            os.chmod(qr_path, 0o600)
        except Exception as exc:
            qr_path.unlink(missing_ok=True)
            print(color(f"QR generation skipped; the private VLESS text profile is available: {exc}", "yellow"))
    return target


def create_instabox_public_port(port: int) -> str:
    if not shutil.which("instabox-port"):
        raise NexusError(
            "instabox-port CLI not found. Install/enable the official InstaBox port tool "
            "inside the machine, then run the install again with --publish."
        )
    result = run_command(
        ["instabox-port", "publish", str(port), "--name", "NEXUS Personal VPN"],
        timeout=45, check=False,
    )
    output = (result.stdout or "") + "\n" + (result.stderr or "")
    if result.returncode != 0:
        raise NexusError("InstaBox could not publish the WebSocket port:\n" + output[-1200:])
    matches = re.findall(r"https://[A-Za-z0-9.-]+", output)
    if not matches:
        raise NexusError(
            "Port publish returned no URL. Check the InstaBox Ports tab and unpublish the port "
            "there if it was created. You can then publish it manually and use set-endpoint."
        )
    return normalize_host(matches[-1])


def verify_local_ws(port: int, ws_path: str) -> tuple[bool, str]:
    key = base64.b64encode(secrets.token_bytes(16)).decode("ascii")
    request = (
        f"GET {ws_path} HTTP/1.1\r\nHost: 127.0.0.1\r\n"
        "Upgrade: websocket\r\nConnection: Upgrade\r\n"
        f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
    ).encode("ascii")
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=3) as sock:
            sock.settimeout(3)
            sock.sendall(request)
            response = sock.recv(2048).decode("latin1", errors="replace")
        status = response.splitlines()[0] if response else "empty response"
        return response.startswith("HTTP/1.1 101") or response.startswith("HTTP/1.0 101"), status
    except OSError as exc:
        return False, str(exc)


def verify_public_ws(host: str, ws_path: str) -> tuple[bool, str]:
    key = base64.b64encode(secrets.token_bytes(16)).decode("ascii")
    request = (
        f"GET {ws_path} HTTP/1.1\r\nHost: {host}\r\n"
        "Upgrade: websocket\r\nConnection: Upgrade\r\n"
        f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
    ).encode("ascii")
    try:
        raw = socket.create_connection((host, 443), timeout=7)
        with ssl.create_default_context().wrap_socket(raw, server_hostname=host) as sock:
            sock.settimeout(7)
            sock.sendall(request)
            response = sock.recv(4096).decode("latin1", errors="replace")
        status = response.splitlines()[0] if response else "empty response"
        return response.startswith("HTTP/1.1 101") or response.startswith("HTTP/1.0 101"), status
    except (OSError, ssl.SSLError) as exc:
        return False, str(exc)


def recv_exact(sock: socket.socket, size: int) -> bytes:
    """Receive exactly size bytes or fail on a prematurely closed stream."""
    chunks = bytearray()
    while len(chunks) < size:
        chunk = sock.recv(size - len(chunks))
        if not chunk:
            raise NexusError("SOCKS5 peer closed the connection mid-response.")
        chunks.extend(chunk)
    return bytes(chunks)


def socks5_connect(sock: socket.socket, host: str, port: int) -> None:
    sock.sendall(b"\x05\x01\x00")
    if recv_exact(sock, 2) != b"\x05\x00":
        raise NexusError("Local Xray client did not accept SOCKS5 no-auth negotiation.")
    host_bytes = host.encode("idna")
    if len(host_bytes) > 255:
        raise NexusError("Probe target hostname is too long.")
    sock.sendall(b"\x05\x01\x00\x03" + bytes([len(host_bytes)]) + host_bytes + port.to_bytes(2, "big"))
    header = recv_exact(sock, 4)
    if header[1] != 0:
        raise NexusError(f"Xray outbound connection failed (SOCKS status {header[1]}).")
    atyp = header[3]
    if atyp == 1:
        recv_exact(sock, 4)
    elif atyp == 3:
        length = recv_exact(sock, 1)[0]
        recv_exact(sock, length)
    elif atyp == 4:
        recv_exact(sock, 16)
    else:
        raise NexusError(f"Unexpected SOCKS5 address type: {atyp}")
    recv_exact(sock, 2)


def full_vless_probe(home: Path, host: str, ws_path: str, client_uuid: str,
                     target: str = "example.com") -> tuple[bool, str]:
    binary = paths(home)["binary"]
    temp_dir = paths(home)["tmp"]
    temp_dir.mkdir(parents=True, exist_ok=True)
    probe_sock = socket.socket()
    probe_sock.bind(("127.0.0.1", 0))
    socks_port = probe_sock.getsockname()[1]
    probe_sock.close()
    client_config = {
        "log": {"loglevel": "none"},
        "inbounds": [{
            "listen": "127.0.0.1", "port": socks_port, "protocol": "socks",
            "settings": {"auth": "noauth", "udp": False},
        }],
        "outbounds": [{
            "tag": "proxy", "protocol": "vless",
            "settings": {"vnext": [{
                "address": host, "port": 443,
                "users": [{"id": client_uuid, "encryption": "none"}],
            }]},
            "streamSettings": {
                "network": "ws", "security": "tls",
                "tlsSettings": {"serverName": host, "allowInsecure": False},
                "wsSettings": {"path": ws_path},
            },
        }],
    }
    fd, config_name = tempfile.mkstemp(prefix="probe-", suffix=".json", dir=str(temp_dir))
    config_path = Path(config_name)
    process = None
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(client_config, stream)
        process = subprocess.Popen(
            [str(binary), "run", "-config", str(config_path)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, close_fds=True,
        )
        time.sleep(2)
        if process.poll() is not None:
            raise NexusError("Temporary Xray client exited before the connection test.")
        raw = socket.create_connection(("127.0.0.1", socks_port), timeout=6)
        socks5_connect(raw, target, 443)
        context = ssl.create_default_context()
        with context.wrap_socket(raw, server_hostname=target) as tls_sock:
            tls_sock.settimeout(8)
            tls_sock.sendall(
                f"GET / HTTP/1.1\r\nHost: {target}\r\nUser-Agent: NEXUS-health-check\r\nConnection: close\r\n\r\n".encode()
            )
            response = tls_sock.recv(1024).decode("latin1", errors="replace")
        status = response.splitlines()[0] if response else "empty HTTP response"
        ok = " 200 " in status or " 301 " in status or " 302 " in status
        return ok, status
    except (OSError, ssl.SSLError, NexusError) as exc:
        return False, str(exc)
    finally:
        if process is not None:
            process.terminate()
            try:
                process.wait(timeout=4)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=2)
        config_path.unlink(missing_ok=True)


def require_confirm(phrase: str) -> None:
    print(color(f"\nThis operation changes the machine. Type exactly: {phrase}", "yellow"))
    response = input("> ").strip()
    if response != phrase:
        raise NexusError("Confirmation did not match. No operation was performed.")


def install_plan(platform_hint: str, port: int, host: str | None, publish: bool,
                 data_dir: Path) -> list[str]:
    rows = [
        "Install latest stable Xray-core from the official XTLS/Xray-core GitHub release.",
        "Verify the official .dgst SHA256 checksum before extracting the binary.",
        f"Store binary, configuration, backups and logs under {data_dir}.",
        "Create an unprivileged system account and a hardened systemd service.",
        f"Run VLESS over WebSocket on local TCP port {port}; no inbound UDP is configured.",
    ]
    if publish:
        rows.append("Publish that local HTTP/WebSocket port as a PUBLIC InstaBox HTTPS port.")
    if host:
        rows.append(f"Use HTTPS endpoint {host}:443 for client profiles.")
    else:
        rows.append("Determine the endpoint hostname from the InstaBox port-publish result.")
    rows.extend([
        "Generate one UUID-authenticated client profile for a personal device.",
        "Validate the Xray configuration and local WebSocket handshake.",
        "Do not claim phone or public Internet success until an end-to-end test passes.",
    ])
    return rows


def install_xray(args: argparse.Namespace) -> None:
    ensure_root()
    ensure_systemd()
    port = args.port
    if not 1024 <= port <= 65535:
        raise NexusError("Port must be between 1024 and 65535.")
    if local_port_state(port, "tcp") != "no local socket found":
        raise NexusError(f"TCP port {port} is already in use or its state is unknown.")
    home = Path(args.data_dir).expanduser().resolve() if args.data_dir else default_data_dir(args.platform)
    if args.platform == "instabox" and not Path("/data").is_dir():
        raise NexusError("InstaBox mode expects the persistent /data directory; it was not found.")
    p = paths(home)
    if home.exists() and any(home.iterdir()):
        raise NexusError(f"Target data directory is not empty: {home}. Choose an empty directory.")
    if p["binary"].exists() or SERVICE_FILE.exists() or p["config"].exists():
        raise NexusError("A NEXUS/Xray installation already exists. Use status, backup or update.")
    host = normalize_host(args.host) if args.host else None
    if args.host and args.publish:
        raise NexusError("Use either --host for an existing port or --publish to create a new one, not both.")
    plan = install_plan(args.platform, port, host, args.publish, home)
    banner()
    print(color("INSTALLATION PLAN", "bold"))
    for i, item in enumerate(plan, 1):
        print(f" {i:02d}. {item}")
    print()
    if args.publish and args.platform != "instabox":
        raise NexusError("--publish is only available in InstaBox mode.")
    if args.platform == "instabox":
        print(color(
            "NOTICE: InstaBox HTTP/WebSocket publishing is supported. The endpoint is public; "
            "only clients holding the VLESS UUID can authenticate. Use only your own devices "
            "and personal traffic under the current paid-plan Terms.",
            "yellow",
        ))
    if not args.host and not args.publish:
        raise NexusError("Provide --host for an already-published port, or use --publish in InstaBox.")
    require_confirm("INSTALL NEXUS PERSONAL VPN")

    uid, gid, user_created = ensure_service_user()
    home_preexisting_empty = home.exists()
    started = False
    port_published = False
    stage = Path(tempfile.mkdtemp(prefix="nexus-stage-", dir="/tmp"))
    try:
        ensure_dirs(p, uid, gid)
        print(color("Downloading and verifying official Xray release…", "cyan"))
        extracted, tag, digest = fetch_verified_xray(stage)
        shutil.copy2(extracted, p["binary"])
        os.chmod(p["binary"], 0o755)
        os.chown(p["binary"], 0, gid)

        client = {"label": validate_label(args.label), "uuid": str(uuid.uuid4()),
                  "created_at": datetime.now(timezone.utc).isoformat()}
        registry = {"clients": [client]}
        ws_path = "/nexus/" + secrets.token_urlsafe(24)
        server_config = xray_server_config(port, ws_path, [client], home)
        write_json(p["registry"], registry, 0o600)
        write_json(p["config"], server_config, 0o640, 0, gid)
        os.chown(p["registry"], 0, 0)
        write_json(p["state"], {
            "version": VERSION, "xray_version": tag, "xray_sha256": digest,
            "platform": args.platform, "port": port, "ws_path": ws_path,
            "host": host, "installed_at": datetime.now(timezone.utc).isoformat(),
        }, 0o600)

        xray_test(p["binary"], p["config"])
        atomic_write(SERVICE_FILE, systemd_unit(home), 0o644, 0, 0)
        systemctl("daemon-reload")
        systemctl("enable", "--now", SERVICE_NAME)
        started = True
        time.sleep(1)
        active = systemctl("is-active", SERVICE_NAME, check=False).stdout.strip()
        if active != "active":
            raise NexusError(f"systemd service did not become active (state: {active or 'unknown'}).")
        local_ok, local_status = verify_local_ws(port, ws_path)
        if not local_ok:
            raise NexusError(f"Local WebSocket health check failed: {local_status}")

        if args.publish:
            host = create_instabox_public_port(port)
            port_published = True
        if host:
            state = load_state(home)
            state["host"] = host
            write_json(p["state"], state, 0o600)
            profile_path = save_client_profile(home, host, ws_path, client)
        else:
            profile_path = None
        print(color("\nNEXUS service installed and running.", "green"))
        print(f"Xray release: {tag} (SHA256 verified)")
        print(f"Service: {SERVICE_NAME} — {active}")
        print(f"Local WebSocket: {local_status}")
        if host:
            print(f"Public endpoint: https://{host}/")
            print(f"Client profile: {profile_path}")
            print("The VLESS URI is stored in a mode-0600 file. Use list-clients to see labels.")
            print("Run verify --full to test the full path from this machine.")
        else:
            print("Endpoint not set. Publish the port, then run set-endpoint HOSTNAME.")
        if args.platform == "instabox":
            print("For persistent availability on a paid plan, review InstaBox auto-suspend settings.")
    except Exception:
        if port_published:
            print(color(
                f"Warning: local installation rolled back, but public port {port} may still be published. "
                "Unpublish it from the InstaBox dashboard Ports tab or authenticated management CLI.",
                "yellow",
            ))
        if started:
            systemctl("disable", "--now", SERVICE_NAME, check=False)
        SERVICE_FILE.unlink(missing_ok=True)
        systemctl("daemon-reload", check=False)
        if home.exists() and (not home_preexisting_empty or any(home.iterdir())):
            shutil.rmtree(home, ignore_errors=True)
        if user_created:
            run_command(["userdel", "nexus"], check=False)
        raise
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def get_live_config(home: Path) -> tuple[dict[str, Any], list[dict[str, str]], dict[str, Any]]:
    p = paths(home)
    if not p["config"].is_file() or not p["state"].is_file():
        raise NexusError("NEXUS is not installed in this data directory.")
    return load_json(p["config"], {}), load_registry(home), load_state(home)


def apply_registry(home: Path, registry: list[dict[str, str]], config: dict[str, Any],
                   backup: bool = True) -> None:
    p = paths(home)
    previous_registry = load_registry(home)
    previous_config = load_json(p["config"], {})
    if backup:
        backup_files(home)
    config["inbounds"][0]["settings"]["clients"] = [
        {"id": item["uuid"], "email": item["label"]} for item in registry
    ]
    gid = grp.getgrnam("nexus").gr_gid
    try:
        write_json(p["registry"], {"clients": registry}, 0o600)
        os.chown(p["registry"], 0, 0)
        write_json(p["config"], config, 0o640, 0, gid)
        xray_test(p["binary"], p["config"])
        systemctl("restart", SERVICE_NAME)
        active = systemctl("is-active", SERVICE_NAME, check=False).stdout.strip()
        if active != "active":
            raise NexusError("Service restart failed after client registry update.")
    except Exception:
        write_json(p["registry"], {"clients": previous_registry}, 0o600)
        os.chown(p["registry"], 0, 0)
        write_json(p["config"], previous_config, 0o640, 0, gid)
        xray_test(p["binary"], p["config"])
        systemctl("restart", SERVICE_NAME, check=False)
        raise


def add_client(home: Path, label: str) -> None:
    config, registry, state = get_live_config(home)
    normalized = validate_label(label)
    if any(c["label"].lower() == normalized.lower() for c in registry):
        raise NexusError("A client with that label already exists.")
    require_confirm("ADD PERSONAL DEVICE")
    client = {"label": normalized, "uuid": str(uuid.uuid4()),
              "created_at": datetime.now(timezone.utc).isoformat()}
    apply_registry(home, registry + [client], config)
    if state.get("host"):
        try:
            profile = save_client_profile(home, state["host"], state["ws_path"], client)
            print(f"Profile saved with private file permissions: {profile}")
        except Exception:
            # Do not leave a device credential active when its profile could not be exported.
            rollback_config, _, _ = get_live_config(home)
            apply_registry(home, registry, rollback_config)
            raise
    print(color(f"Client '{normalized}' added.", "green"))
    print("The profile contains a private UUID. Import it only on your own device.")


def remove_client(home: Path, label: str) -> None:
    config, registry, _ = get_live_config(home)
    normalized = validate_label(label)
    updated = [c for c in registry if c["label"].lower() != normalized.lower()]
    if len(updated) == len(registry):
        raise NexusError(f"Client not found: {normalized}")
    if not updated:
        raise NexusError("Refusing to remove the last client. Add another personal device first.")
    require_confirm("REMOVE PERSONAL DEVICE")
    apply_registry(home, updated, config)
    folder = paths(home)["clients"]
    (folder / f"{normalized}.txt").unlink(missing_ok=True)
    (folder / f"{normalized}.png").unlink(missing_ok=True)
    print(color(f"Client '{normalized}' removed and service restarted.", "green"))


def list_clients(home: Path) -> None:
    _, registry, _ = get_live_config(home)
    print(color("PERSONAL DEVICES", "bold"))
    for item in registry:
        print(f" • {item['label']}  | created {item.get('created_at', 'unknown')}")
    print(f"\nTotal: {len(registry)}")
    print("Client UUIDs are intentionally not displayed.")


def set_endpoint(home: Path, raw_host: str) -> None:
    _, registry, state = get_live_config(home)
    previous_state = dict(state)
    host = normalize_host(raw_host)
    require_confirm("SET PUBLIC ENDPOINT")
    state["host"] = host
    write_json(paths(home)["state"], state, 0o600)
    try:
        for client in registry:
            path = save_client_profile(home, host, state["ws_path"], client)
            print(f"Profile written: {path}")
    except Exception:
        write_json(paths(home)["state"], previous_state, 0o600)
        folder = paths(home)["clients"]
        if previous_state.get("host"):
            for client in registry:
                save_client_profile(home, previous_state["host"], previous_state["ws_path"], client)
        else:
            for client in registry:
                (folder / f"{client['label']}.txt").unlink(missing_ok=True)
                (folder / f"{client['label']}.png").unlink(missing_ok=True)
        raise
    print(color(f"Endpoint set to https://{host}/", "green"))
    print("Run verify to test external WebSocket reachability.")


def show_status(home: Path) -> None:
    p = paths(home)
    if not p["binary"].exists():
        raise NexusError("NEXUS is not installed.")
    state = load_state(home)
    active = systemctl("is-active", SERVICE_NAME, check=False).stdout.strip() or "unknown"
    binary = run_readonly([str(p["binary"]), "version"]) or "version unknown"
    clients = load_registry(home)
    print(color("NEXUS STATUS", "bold"))
    print(f"Service: {active}")
    print(f"Xray: {binary}")
    print(f"Version tag: {state.get('xray_version', 'unknown')}")
    print(f"Listener: TCP {state.get('port', 'unknown')}")
    print(f"Endpoint: {state.get('host') or 'not configured'}")
    print(f"Personal devices: {len(clients)}")
    print(f"Data directory: {home}")


def verify_service(home: Path, full: bool = False, target: str = "example.com") -> None:
    _, registry, state = get_live_config(home)
    if systemctl("is-active", SERVICE_NAME, check=False).stdout.strip() != "active":
        raise NexusError("NEXUS service is not active.")
    local_ok, local_msg = verify_local_ws(int(state["port"]), state["ws_path"])
    print(f"Local WebSocket handshake: {'PASS' if local_ok else 'FAIL'} — {local_msg}")
    if not local_ok:
        raise NexusError("Local WebSocket endpoint did not complete an HTTP 101 upgrade.")
    host = state.get("host")
    if host:
        public_ok, public_msg = verify_public_ws(host, state["ws_path"])
        print(f"Public HTTPS/WebSocket handshake: {'PASS' if public_ok else 'FAIL'} — {public_msg}")
        if not public_ok:
            raise NexusError("Public WebSocket path did not complete an HTTP 101 upgrade.")
    else:
        print("Public HTTPS/WebSocket handshake: NOT TESTED — endpoint hostname is not configured.")
    if full:
        if not host:
            raise NexusError("Full VLESS test requires a configured public hostname.")
        if not registry:
            raise NexusError("No client credentials are configured.")
        ok, result = full_vless_probe(home, host, state["ws_path"], registry[0]["uuid"], target)
        print(f"Full VLESS + outbound traffic test: {'PASS' if ok else 'FAIL'} — {result}")
        if not ok:
            raise NexusError("Full VLESS traffic test failed. Phone connectivity is not verified.")
        print(color("Full VLESS tunnel passed from this machine. Test the exported profile on the phone too.", "green"))


def update_xray(home: Path) -> None:
    ensure_root()
    ensure_systemd()
    p = paths(home)
    _, _, previous_state = get_live_config(home)
    require_confirm("UPDATE XRAY CORE")
    stage = Path(tempfile.mkdtemp(prefix="nexus-update-", dir="/tmp"))
    backup: Path | None = None
    try:
        extracted, tag, digest = fetch_verified_xray(stage)
        backup = backup_files(home)
        old_binary = backup / "bin" / "xray"
        candidate = stage / "xray.new"
        shutil.copy2(extracted, candidate)
        os.chmod(candidate, 0o755)
        shutil.copy2(candidate, p["binary"])
        os.chown(p["binary"], 0, grp.getgrnam("nexus").gr_gid)
        xray_test(p["binary"], p["config"])
        systemctl("restart", SERVICE_NAME)
        if systemctl("is-active", SERVICE_NAME, check=False).stdout.strip() != "active":
            raise NexusError("Updated service did not become active.")
        state = dict(previous_state)
        state["xray_version"] = tag
        state["xray_sha256"] = digest
        state["updated_at"] = datetime.now(timezone.utc).isoformat()
        write_json(p["state"], state, 0o600)
        print(color(f"Xray updated to {tag}. Backup: {backup}", "green"))
    except Exception:
        if backup is not None:
            old_binary = backup / "bin" / "xray"
            if old_binary.is_file():
                shutil.copy2(old_binary, p["binary"])
                os.chown(p["binary"], 0, grp.getgrnam("nexus").gr_gid)
                os.chmod(p["binary"], 0o755)
            write_json(p["state"], previous_state, 0o600)
            if p["binary"].exists() and p["config"].exists():
                xray_test(p["binary"], p["config"])
                systemctl("restart", SERVICE_NAME, check=False)
        raise
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def restore_backup(home: Path, backup_arg: str) -> None:
    ensure_root()
    ensure_systemd()
    p = paths(home)
    backup = Path(backup_arg).expanduser().resolve()
    backup_root = p["backups"].resolve()
    internal_backup = backup_root in backup.parents
    purge_backup = (
        backup.parent == home.parent.resolve()
        and backup.name.startswith(f"{home.name}-pre-purge-")
    )
    if not (internal_backup or purge_backup) or not backup.is_dir():
        raise NexusError(
            "Backup must be inside the NEXUS backup folder or be a NEXUS pre-purge backup beside the data folder."
        )
    manifest = load_json(backup / "manifest.json", None)
    if not isinstance(manifest, dict):
        raise NexusError("Backup manifest is missing or invalid.")
    allowed = {"bin/xray", "conf/config.json", "conf/clients.json", "conf/state.json",
               "conf/tuning.json", "system/nexus-xray.service",
               "system/99-nexus-tcp-tuning.conf"}
    required = {"bin/xray", "conf/config.json", "conf/clients.json", "conf/state.json",
                "system/nexus-xray.service"}
    tuning_entries = {"conf/tuning.json", "system/99-nexus-tcp-tuning.conf"}
    if bool(tuning_entries.intersection(manifest)) and not tuning_entries.issubset(set(manifest)):
        raise NexusError("Backup contains an incomplete TCP tuning profile.")
    if not required.issubset(set(manifest)):
        raise NexusError("Backup is incomplete; it does not contain every required NEXUS service file.")
    for relative, expected in manifest.items():
        if relative not in allowed or not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
            raise NexusError(f"Backup manifest contains an invalid entry: {relative}")
        source = backup / relative
        if not source.is_file() or sha256_bytes(source.read_bytes()) != expected:
            raise NexusError(f"Backup integrity verification failed: {relative}")

    require_confirm("RESTORE NEXUS BACKUP")
    uid, gid, _ = ensure_service_user()
    ensure_dirs(p, uid, gid)
    current = backup_files(home)
    current_manifest = load_json(current / "manifest.json", {})
    backup_has_tuning = tuning_entries.issubset(set(manifest))
    current_has_tuning = tuning_entries.issubset(set(current_manifest))
    if bool(tuning_entries.intersection(current_manifest)) and not current_has_tuning:
        raise NexusError("Current TCP tuning files are incomplete; refusing automatic restore until manually reviewed.")
    try:
        if current_has_tuning and not backup_has_tuning:
            # Restore the pre-NEXUS kernel values before removing the managed sysctl profile.
            revert_tcp_tuning(home, require_user_confirmation=False)
        for relative in tuning_entries:
            if relative not in manifest:
                target = SYSCTL_FILE if relative.startswith("system/") else p["tuning_state"]
                target.unlink(missing_ok=True)
        for relative, expected in manifest.items():
            source = backup / relative
            if relative == "system/nexus-xray.service":
                target = SERVICE_FILE
            elif relative == "system/99-nexus-tcp-tuning.conf":
                target = SYSCTL_FILE
            else:
                target = home / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)

        # Re-apply the service's required ownership and permission model.
        os.chown(p["binary"], 0, gid)
        os.chmod(p["binary"], 0o755)
        os.chown(p["config"], 0, gid)
        os.chmod(p["config"], 0o640)
        for private_file in (p["registry"], p["state"], p["tuning_state"]):
            if private_file.exists():
                os.chown(private_file, 0, 0)
                os.chmod(private_file, 0o600)
        os.chown(SERVICE_FILE, 0, 0)
        os.chmod(SERVICE_FILE, 0o644)
        if SYSCTL_FILE.exists():
            os.chown(SYSCTL_FILE, 0, 0)
            os.chmod(SYSCTL_FILE, 0o644)
            run_command(["sysctl", "-p", str(SYSCTL_FILE)])

        systemctl("daemon-reload")
        xray_test(p["binary"], p["config"])
        systemctl("enable", "--now", SERVICE_NAME)
        if systemctl("is-active", SERVICE_NAME, check=False).stdout.strip() != "active":
            raise NexusError("Restored service did not become active.")
        restored_state = load_state(home)
        if restored_state.get("host"):
            for item in load_registry(home):
                save_client_profile(home, restored_state["host"], restored_state["ws_path"], item)
        print(color(f"Backup restored. Pre-restore snapshot: {current}", "green"))
    except Exception:
        print(color(f"Restore failed. Attempting rollback from pre-restore snapshot: {current}", "red"))
        try:
            newly_restored_tuning = load_json(p["tuning_state"], None)
            if "conf/tuning.json" not in current_manifest and isinstance(newly_restored_tuning, dict):
                run_command([
                    "sysctl", "-w",
                    f"net.core.default_qdisc={newly_restored_tuning.get('previous_default_qdisc', 'fq')}"
                ], check=False)
                run_command([
                    "sysctl", "-w",
                    f"net.ipv4.tcp_congestion_control={newly_restored_tuning.get('previous_congestion_control', 'cubic')}"
                ], check=False)
            for relative in allowed:
                if relative == "system/nexus-xray.service":
                    target = SERVICE_FILE
                elif relative == "system/99-nexus-tcp-tuning.conf":
                    target = SYSCTL_FILE
                else:
                    target = home / relative
                if relative in current_manifest:
                    source = current / relative
                    if source.is_file() and sha256_bytes(source.read_bytes()) == current_manifest[relative]:
                        target.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(source, target)
                else:
                    target.unlink(missing_ok=True)
            if SYSCTL_FILE.exists():
                run_command(["sysctl", "-p", str(SYSCTL_FILE)], check=False)
            systemctl("daemon-reload", check=False)
            if p["binary"].exists() and p["config"].exists() and SERVICE_FILE.exists():
                xray_test(p["binary"], p["config"])
                systemctl("enable", "--now", SERVICE_NAME, check=False)
            else:
                systemctl("disable", "--now", SERVICE_NAME, check=False)
        except Exception as rollback_error:
            print(color(f"Automatic rollback needs manual review: {rollback_error}", "red"))
        raise


def uninstall(home: Path, purge: bool, unpublish: bool) -> None:
    ensure_root()
    ensure_systemd()
    p = paths(home)
    state = load_state(home)
    print("NEXUS will be stopped and disabled. Configuration and backups will be kept by default.")
    if purge:
        print(color("PURGE selected: the NEXUS data directory will be permanently deleted after backup.", "red"))
    if unpublish:
        print("The InstaBox published port will also be unpublished.")
    require_confirm("UNINSTALL NEXUS")
    backup = backup_files(home)
    if p["tuning_state"].exists() or SYSCTL_FILE.exists():
        # The uninstall confirmation covers restoring the previous host tuning.
        revert_tcp_tuning(home, require_user_confirmation=False)
    if purge:
        retained_backup = home.parent / f"{home.name}-pre-purge-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
        shutil.copytree(backup, retained_backup)
        backup = retained_backup
    systemctl("disable", "--now", SERVICE_NAME, check=False)
    SERVICE_FILE.unlink(missing_ok=True)
    systemctl("daemon-reload")
    systemctl("reset-failed", SERVICE_NAME, check=False)
    if unpublish and state.get("platform") == "instabox" and state.get("port"):
        print(color(
            "Manual port cleanup required: use the InstaBox dashboard Ports tab, or run "
            f"instabox port unpublish MACHINE {state['port']} from the authenticated management CLI.",
            "yellow",
        ))
    if purge:
        shutil.rmtree(home)
    else:
        p["binary"].unlink(missing_ok=True)
        p["config"].unlink(missing_ok=True)
        p["registry"].unlink(missing_ok=True)
        state["uninstalled_at"] = datetime.now(timezone.utc).isoformat()
        write_json(p["state"], state, 0o600)
    print(color(f"NEXUS removed. Backup retained at: {backup}", "green"))


def print_plan(plan: list[str]) -> None:
    print(color("DEPLOYMENT PLAN — DRY RUN ONLY", "bold"))
    for i, item in enumerate(plan, 1):
        print(f" [{i:02d}] {item}")
    print("\nNo files, services, packages or firewall rules are changed by dry-run.")


def save_json_report(report: HostReport, path: str) -> None:
    target = Path(path).expanduser()
    payload = json.dumps(asdict(report), indent=2, ensure_ascii=False) + "\n"
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(payload)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    print(f"Report saved to: {target}")


def get_sysctl_value(key: str) -> str | None:
    return run_readonly(["sysctl", "-n", key])


def tuning_report() -> dict[str, str]:
    available = get_sysctl_value("net.ipv4.tcp_available_congestion_control") or "unknown"
    return {
        "available_congestion_controls": available,
        "current_congestion_control": get_sysctl_value("net.ipv4.tcp_congestion_control") or "unknown",
        "default_qdisc": get_sysctl_value("net.core.default_qdisc") or "unknown",
        "bbr_available": "yes" if "bbr" in available.split() else "no" if available != "unknown" else "unknown",
    }


def revert_tcp_tuning(home: Path, require_user_confirmation: bool = True) -> None:
    p = paths(home)
    snapshot = load_json(p["tuning_state"], None)
    if not isinstance(snapshot, dict):
        raise NexusError("NEXUS has no saved TCP tuning snapshot to restore.")
    if SYSCTL_FILE.exists():
        content = SYSCTL_FILE.read_bytes()
        if sha256_bytes(content) != snapshot.get("config_sha256"):
            raise NexusError("The NEXUS sysctl file was modified externally; refusing to delete it.")
    previous_cc = snapshot.get("previous_congestion_control")
    previous_qdisc = snapshot.get("previous_default_qdisc")
    if not previous_cc or not previous_qdisc:
        raise NexusError("Saved TCP tuning snapshot is incomplete.")
    if require_user_confirmation:
        require_confirm("RESTORE PREVIOUS TCP SETTINGS")
    first = run_command(["sysctl", "-w", f"net.core.default_qdisc={previous_qdisc}"], check=False)
    second = run_command(["sysctl", "-w", f"net.ipv4.tcp_congestion_control={previous_cc}"], check=False)
    if first.returncode != 0 or second.returncode != 0:
        # Return the runtime values to the NEXUS profile; keep its persistent file
        # and snapshot so the operator can retry safely.
        run_command(["sysctl", "-w", "net.core.default_qdisc=fq"], check=False)
        run_command(["sysctl", "-w", "net.ipv4.tcp_congestion_control=bbr"], check=False)
        raise NexusError("Could not restore the previous TCP settings; NEXUS tuning file and snapshot were kept.")
    SYSCTL_FILE.unlink(missing_ok=True)
    p["tuning_state"].unlink(missing_ok=True)
    print(color(f"TCP settings restored: congestion={previous_cc}, qdisc={previous_qdisc}", "green"))


def manage_tcp_tuning(platform_hint: str, apply: bool, revert: bool, home: Path) -> None:
    values = tuning_report()
    print(color("TCP PERFORMANCE CAPABILITY", "bold"))
    for key, value in values.items():
        print(f"  {key.replace('_', ' '):<32} {value}")
    if revert:
        if platform_hint != "linux":
            raise NexusError("For safety, TCP tuning rollback requires explicit --platform linux.")
        ensure_root()
        revert_tcp_tuning(home)
        return
    if not apply:
        if platform_hint == "instabox":
            print("InstaBox mode is read-only for kernel TCP tuning.")
        print("BBR can help some high-latency TCP paths; it does not bypass plan bandwidth or egress limits.")
        print("fq is a queuing discipline default for newly-created qdiscs; existing interfaces may need separate review.")
        return
    if platform_hint != "linux":
        raise NexusError("For safety, BBR/fq apply requires explicit --platform linux. InstaBox mode is read-only.")
    ensure_root()
    if values["bbr_available"] != "yes":
        raise NexusError("BBR is not listed in the kernel's available congestion controls.")
    previous_cc = values["current_congestion_control"]
    previous_qdisc = values["default_qdisc"]
    if previous_cc == "unknown" or previous_qdisc == "unknown":
        raise NexusError("Current TCP kernel settings could not be read; refusing to change them.")
    p = paths(home)
    if SYSCTL_FILE.exists() or p["tuning_state"].exists():
        raise NexusError("A NEXUS TCP tuning profile already exists. Use tune --revert first.")
    config = (
        "# Managed by NEXUS VPN ORCHESTRATOR. Do not edit manually.\n"
        "net.core.default_qdisc=fq\n"
        "net.ipv4.tcp_congestion_control=bbr\n"
    )
    require_confirm("APPLY BBR AND FQ TCP PROFILE")
    atomic_write(SYSCTL_FILE, config, 0o644, 0, 0)
    snapshot = {
        "previous_congestion_control": previous_cc,
        "previous_default_qdisc": previous_qdisc,
        "config_sha256": sha256_bytes(config.encode("utf-8")),
        "applied_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        run_command(["sysctl", "-p", str(SYSCTL_FILE)])
        after = tuning_report()
        if after["current_congestion_control"] != "bbr" or after["default_qdisc"] != "fq":
            raise NexusError("Kernel did not retain both BBR and fq values.")
        write_json(p["tuning_state"], snapshot, 0o600)
    except Exception:
        run_command(["sysctl", "-w", f"net.core.default_qdisc={previous_qdisc}"], check=False)
        run_command(["sysctl", "-w", f"net.ipv4.tcp_congestion_control={previous_cc}"], check=False)
        SYSCTL_FILE.unlink(missing_ok=True)
        p["tuning_state"].unlink(missing_ok=True)
        raise
    print(color("BBR + fq profile applied and saved for reboot.", "green"))
    print("This is a congestion-control change, not a guaranteed throughput increase. Measure before/after.")


def panel_list() -> None:
    rows = [
        ("NEXUS-managed Xray", "FULL SUPPORT", "InstaBox HTTPS + WebSocket; personal authenticated use"),
        ("Hiddify Manager", "EXTERNAL / DEDICATED HOST", "Requires supported Ubuntu and exclusive ports 80/443"),
        ("3X-UI", "EXTERNAL / PERSONAL USE", "Upstream says personal use only; not suitable as a production panel"),
        ("Remnawave", "EXTERNAL / MULTI-COMPONENT", "Separate panel/node architecture; Docker required"),
        ("Marzban", "EXTERNAL / XRAY PANEL", "Xray management panel; validate current requirements"),
        ("S-UI", "EXTERNAL / SING-BOX PANEL", "Validate current sing-box version and host requirements"),
        ("WireGuard / AmneziaWG", "NOT ON HTTP PORTS", "Requires public UDP ingress; not established by InstaBox web ports"),
    ]
    print(color("PANEL / ENGINE SELECTION MATRIX", "bold"))
    for name, status, note in rows:
        print(f"\n{name}\n  {status}\n  {note}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="NEXUS — safe VPN/proxy diagnostics and personal Xray service manager"
    )
    parser.add_argument("--version", action="version", version=f"NEXUS {VERSION}")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("report", help="Read-only host diagnostics")
    matrix = sub.add_parser("matrix", help="Protocol compatibility matrix")
    matrix.add_argument("--platform", choices=("unknown", "instabox", "https-only", "web-only"), default="unknown")

    plan = sub.add_parser("dry-run", help="Show the installation plan without changing the host")
    plan.add_argument("--platform", choices=("unknown", "instabox"), default="instabox")
    plan.add_argument("--port", type=int, default=18080)
    plan.add_argument("--host")
    plan.add_argument("--publish", action="store_true")
    plan.add_argument("--data-dir")

    install = sub.add_parser("install", help="Install NEXUS-managed VLESS/WebSocket service")
    install.add_argument("--platform", choices=("instabox", "linux"), default="instabox")
    install.add_argument("--port", type=int, default=18080)
    install.add_argument("--host", help="Existing public HTTPS hostname; omit when using --publish")
    install.add_argument("--publish", action="store_true", help="Publish this port using instabox-port")
    install.add_argument("--label", default="amir-phone")
    install.add_argument("--data-dir")

    status = sub.add_parser("status", help="Show service, version and endpoint")
    logs = sub.add_parser("logs", help="Show recent NEXUS service logs")
    logs.add_argument("--lines", type=int, default=100)
    logs.add_argument("--data-dir")
    status.add_argument("--data-dir")
    verify = sub.add_parser("verify", help="Verify local and public WebSocket connectivity")
    verify.add_argument("--full", action="store_true", help="Also run a real Xray client traffic test")
    verify.add_argument("--target", default="example.com")
    verify.add_argument("--data-dir")

    add = sub.add_parser("add-client", help="Add a profile for another personal device you own")
    add.add_argument("--label", required=True)
    add.add_argument("--data-dir")
    remove = sub.add_parser("remove-client", help="Revoke a personal device profile")
    remove.add_argument("--label", required=True)
    remove.add_argument("--data-dir")
    clients = sub.add_parser("list-clients", help="List personal device labels without exposing UUIDs")
    clients.add_argument("--data-dir")
    endpoint = sub.add_parser("set-endpoint", help="Set hostname for an already-published HTTPS port")
    endpoint.add_argument("host")
    endpoint.add_argument("--data-dir")

    backup = sub.add_parser("backup", help="Create a verified local backup")
    backup.add_argument("--data-dir")
    restore = sub.add_parser("restore", help="Restore a backup created by NEXUS")
    restore.add_argument("--backup", required=True)
    restore.add_argument("--data-dir")
    update = sub.add_parser("update", help="Update Xray from its official stable release with SHA256 verification")
    update.add_argument("--data-dir")
    remove_all = sub.add_parser("uninstall", help="Stop and remove NEXUS; keep data unless --purge-data is used")
    remove_all.add_argument("--purge-data", action="store_true")
    remove_all.add_argument("--unpublish", action="store_true",
                            help="Print manual InstaBox unpublish instructions")
    remove_all.add_argument("--data-dir")
    tune = sub.add_parser("tune", help="Inspect or manage safe TCP BBR/fq tuning")
    tune.add_argument("--platform", choices=("unknown", "instabox", "linux"), default="unknown")
    tune.add_argument("--apply", action="store_true", help="Apply BBR + fq after explicit confirmation")
    tune.add_argument("--revert", action="store_true", help="Restore saved previous TCP settings")
    tune.add_argument("--data-dir")

    sub.add_parser("panel-list", help="Show supported and external panel choices")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    home = Path(args.data_dir).expanduser().resolve() if getattr(args, "data_dir", None) else default_data_dir(getattr(args, "platform", "unknown"))
    if args.command is None:
        banner()
        print("  [1] Host preflight")
        print("  [2] Protocol matrix (InstaBox)")
        print("  [3] Dry-run install plan")
        print("  [4] Panel/engine selection matrix")
        print("  [5] Exit")
        choice = input("\nSelect an option: ").strip()
        if choice == "1":
            render_report(collect_report())
        elif choice == "2":
            report = collect_report()
            render_report(report)
            print_matrix(report, "instabox")
        elif choice == "3":
            print_plan(install_plan("instabox", 18080, None, True, home))
        elif choice == "4":
            panel_list()
        elif choice != "5":
            print(color("Invalid selection.", "yellow"))
        return 0

    if args.command == "report":
        banner()
        render_report(collect_report())
    elif args.command == "matrix":
        banner()
        report = collect_report()
        render_report(report)
        print_matrix(report, args.platform)
    elif args.command == "dry-run":
        if not 1024 <= args.port <= 65535:
            raise NexusError("Port must be between 1024 and 65535.")
        banner()
        print_plan(install_plan(args.platform, args.port, args.host, args.publish, home))
    elif args.command == "install":
        install_xray(args)
    elif args.command == "status":
        show_status(home)
    elif args.command == "logs":
        if not 1 <= args.lines <= 2000:
            raise NexusError("Log line count must be between 1 and 2000.")
        ensure_systemd()
        result = run_command(["journalctl", "-u", SERVICE_NAME, "-n", str(args.lines), "--no-pager"], check=False)
        if result.returncode != 0:
            raise NexusError("Could not read the system journal for the NEXUS service.")
        print(result.stdout)
    elif args.command == "verify":
        verify_service(home, args.full, args.target)
    elif args.command == "add-client":
        add_client(home, args.label)
    elif args.command == "remove-client":
        remove_client(home, args.label)
    elif args.command == "list-clients":
        list_clients(home)
    elif args.command == "set-endpoint":
        set_endpoint(home, args.host)
    elif args.command == "backup":
        ensure_root()
        print(backup_files(home))
    elif args.command == "restore":
        restore_backup(home, args.backup)
    elif args.command == "update":
        update_xray(home)
    elif args.command == "uninstall":
        uninstall(home, args.purge_data, args.unpublish)
    elif args.command == "tune":
        if args.apply and args.revert:
            raise NexusError("Choose --apply or --revert, not both.")
        if args.apply or args.revert:
            ensure_root()
        manage_tcp_tuning(args.platform, args.apply, args.revert, home)
    elif args.command == "panel-list":
        panel_list()
    else:
        parser.error("Unknown command.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (NexusError, OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(color(f"ERROR: {exc}", "red"), file=sys.stderr)
        raise SystemExit(1)
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled.", file=sys.stderr)
        raise SystemExit(130)
