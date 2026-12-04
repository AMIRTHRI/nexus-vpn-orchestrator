#!/usr/bin/env python3
"""NEXUS InstaBox installer: Xray VLESS-WebSocket behind InstaBox HTTPS publishing.

Uses only Python's standard library. It refuses unsupported hosts and performs
no mutation until the exact confirmation phrase is entered.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import pwd
import grp
import re
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile
from pathlib import Path
from typing import Any

VERSION = "0.4.0"
REPO = "AMIRTHRI/nexus-vpn-orchestrator"
API_RELEASE = "https://api.github.com/repos/XTLS/Xray-core/releases/latest"
BASE = Path("/data/nexus-xray")
BIN_DIR = BASE / "bin"
ETC_DIR = BASE / "etc"
BACKUP_DIR = Path("/data/nexus-backups")
SERVICE = "nexus-xray.service"
SERVICE_PATH = Path("/etc/systemd/system") / SERVICE
RUN_USER = "nexus-xray"
LISTEN_PORT = 10000
CONFIRM_INSTALL = "INSTALL NEXUS XRAY"
CONFIRM_REMOVE = "REMOVE NEXUS XRAY"


def banner() -> None:
    print(r"""
 _   _ _______  __  __ _   _ _____
| \ | | ____\ \/ / | | | / ____|
|  \| |  _|  \  /  | | | | (___
| |\  | |___ /  \  | |_| |\___ \
|_| \_|_____/_/\_\  \___/ |____/
""")
    print(f"NEXUS VPN ORCHESTRATOR v{VERSION}")
    print("PROGRAMMER : AMIR TAHERI")
    print(f"https://github.com/{REPO}")
    print()


def run(argv: list[str], *, check: bool = False, timeout: int = 30) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        argv, stdin=subprocess.DEVNULL, capture_output=True, text=True,
        check=check, timeout=timeout,
    )


def read_os() -> dict[str, str]:
    result: dict[str, str] = {}
    try:
        for line in Path("/etc/os-release").read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.startswith("#"):
                key, value = line.split("=", 1)
                result[key] = value.strip().strip('"').strip("'")
    except OSError:
        pass
    return result


def is_root() -> bool:
    return hasattr(os, "geteuid") and os.geteuid() == 0


def systemd_ready() -> bool:
    return (
        Path("/run/systemd/system").exists()
        and shutil.which("systemctl") is not None
        and run(["systemctl", "show-environment"]).returncode == 0
    )


def host_report() -> dict[str, Any]:
    os_data = read_os()
    mem_total = None
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                mem_total = int(line.split()[1]) // 1024
                break
    except (OSError, ValueError, IndexError):
        pass
    disk = shutil.disk_usage("/data" if Path("/data").exists() else "/")
    tun = Path("/dev/net/tun")
    capeff = None
    try:
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith("CapEff:"):
                capeff = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    return {
        "os_id": os_data.get("ID", "unknown"),
        "os_name": os_data.get("PRETTY_NAME", "unknown"),
        "os_version": os_data.get("VERSION_ID", "unknown"),
        "kernel": platform.release(),
        "architecture": platform.machine(),
        "python": platform.python_version(),
        "cpu_count": os.cpu_count(),
        "memory_mib": mem_total,
        "data_disk_free_gib": round(disk.free / (1024**3), 2),
        "systemd": systemd_ready(),
        "root": is_root(),
        "tun_exists": tun.exists(),
        "tun_readable": os.access(tun, os.R_OK),
        "tun_writable": os.access(tun, os.W_OK),
        "docker": bool(shutil.which("docker")),
        "container_hints": [p for p in ("/.dockerenv", "/run/.containerenv") if Path(p).exists()],
        "instabox_data_mount": Path("/data").exists(),
        "capeff_hex": capeff,
    }


def print_report(report: dict[str, Any]) -> None:
    print("NEXUS — host preflight (read-only)")
    for key, value in report.items():
        print(f"  {key:<22} {value}")
    print("\nInstaBox notes:")
    print("  * Public ports publish HTTPS web traffic; this is not generic UDP forwarding.")
    print("  * Kernel modules are disabled on InstaBox templates; DKMS/WireGuard kernel modules will not load.")
    print("  * This installer uses a TCP WebSocket backend and does not need TUN or NET_ADMIN.")
    print("  * The first client handshake must still be tested from a separate device.")


def require_host(report: dict[str, Any]) -> None:
    if not is_root():
        raise RuntimeError("Run with sudo/root. The service and systemd unit require root setup.")
    if not sys.platform.startswith("linux"):
        raise RuntimeError("This installer supports Linux only.")
    if report["architecture"] not in ("x86_64", "amd64"):
        raise RuntimeError(f"Unsupported architecture: {report['architecture']}; only amd64 is packaged in this adapter.")
    if report["os_id"] not in ("debian", "ubuntu"):
        raise RuntimeError(f"Unsupported OS ID {report['os_id']!r}; Debian/Ubuntu only.")
    if not report["systemd"]:
        raise RuntimeError("A working systemd system service manager is required.")
    if not report["instabox_data_mount"]:
        raise RuntimeError("/data is not mounted; refusing installation because persistent storage was expected.")
    if report["data_disk_free_gib"] < 1.0:
        raise RuntimeError("Less than 1 GiB free under /data; free space before installing.")
    if shutil.which("curl") is None and shutil.which("wget") is None:
        raise RuntimeError("No curl or wget found; install curl first.")


def fetch(url: str, timeout: int = 40) -> bytes:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "NEXUS-VPN-ORCHESTRATOR/0.4.0", "Accept": "application/vnd.github+json"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def release_info(version: str | None = None) -> tuple[str, str, str]:
    if version:
        tag = version if version.startswith("v") else "v" + version
        data = json.loads(fetch(f"https://api.github.com/repos/XTLS/Xray-core/releases/tags/{tag}"))
    else:
        data = json.loads(fetch(API_RELEASE))
    tag = data.get("tag_name")
    if not tag or data.get("draft"):
        raise RuntimeError("Could not resolve a stable Xray release from the official GitHub API.")
    if data.get("prerelease"):
        raise RuntimeError("The selected Xray release is a pre-release; refusing it by default.")
    assets = {asset.get("name"): asset.get("browser_download_url") for asset in data.get("assets", [])}
    archive_name = "Xray-linux-64.zip"
    archive_url = assets.get(archive_name)
    digest_url = assets.get(archive_name + ".dgst")
    if not archive_url or not digest_url:
        raise RuntimeError(f"Official release {tag} does not include {archive_name} and its .dgst file.")
    return tag, archive_url, digest_url


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_sha256_digest(text: str) -> str:
    match = re.search(r"(?im)^.*256=\s*([0-9a-fA-F]{64})\s*$", text)
    if not match:
        raise RuntimeError("The official .dgst file contains no valid SHA-256 value.")
    return match.group(1).lower()


def install_downloaded_xray(version: str | None) -> str:
    tag, archive_url, digest_url = release_info(version)
    print(f"Official Xray release: {tag}")
    archive = fetch(archive_url)
    digest_text = fetch(digest_url).decode("utf-8", errors="replace")
    expected = parse_sha256_digest(digest_text)
    actual = sha256(archive)
    if actual != expected:
        raise RuntimeError("Xray archive SHA-256 mismatch; downloaded artifact rejected.")
    print(f"SHA-256 verified: {actual}")

    BIN_DIR.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(__import__("io").BytesIO(archive)) as package:
        names = package.namelist()
        allowed = {"xray", "geoip.dat", "geosite.dat", "LICENSE"}
        for name in names:
            if name not in allowed:
                continue
            target = BIN_DIR / name
            data = package.read(name)
            target.write_bytes(data)
            if name == "xray":
                target.chmod(0o755)
            else:
                target.chmod(0o644)
    binary = BIN_DIR / "xray"
    if not binary.exists():
        raise RuntimeError("Verified archive did not contain the xray executable.")
    version_output = run([str(binary), "version"], timeout=10)
    if version_output.returncode != 0:
        raise RuntimeError(f"Downloaded Xray binary did not start: {version_output.stderr[:500]}")
    return tag


def atomic_private(path: Path, data: str, mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
        path.chmod(mode)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def make_config(uid: str, ws_path: str, port: int) -> dict[str, Any]:
    return {
        "log": {"loglevel": "warning"},
        "inbounds": [{
            "tag": "nexus-vless-ws",
            "listen": "0.0.0.0",
            "port": port,
            "protocol": "vless",
            "settings": {"clients": [{"id": uid, "email": "personal-device"}],
                         "decryption": "none"},
            "streamSettings": {
                "network": "ws",
                "security": "none",
                "wsSettings": {"path": ws_path},
            },
        }],
        "outbounds": [
            {"tag": "direct", "protocol": "freedom"},
            {"tag": "block", "protocol": "blackhole"},
        ],
    }


def create_service_user() -> bool:
    created = False
    try:
        pwd.getpwnam(RUN_USER)
    except KeyError:
        run(["useradd", "--system", "--user-group", "--home-dir", str(BASE), "--no-create-home",
             "--shell", "/usr/sbin/nologin", RUN_USER], check=True)
        created = True
    try:
        group = grp.getgrnam(RUN_USER)
        gid = group.gr_gid
    except KeyError:
        raise RuntimeError(f"Dedicated group {RUN_USER} is missing after user creation.")
    os.chown(BASE, 0, gid)
    os.chown(ETC_DIR, 0, gid)
    BASE.chmod(0o750)
    BIN_DIR.chmod(0o755)
    ETC_DIR.chmod(0o750)
    config_path = ETC_DIR / "config.json"
    if config_path.exists():
        os.chown(config_path, 0, gid)
        config_path.chmod(0o640)
    return created


def restore_backup(snapshot: Path) -> None:
    """Restore only the expected NEXUS data subtree; reject unsafe tar paths."""
    shutil.rmtree(BASE, ignore_errors=True)
    with tarfile.open(snapshot, "r:gz") as archive:
        for member in archive.getmembers():
            path = Path(member.name)
            if path.is_absolute() or ".." in path.parts or not member.isfile():
                continue
            if not member.name.startswith("nexus-xray/"):
                continue
            relative = Path(*path.parts[1:])
            if not relative.parts:
                continue
            destination = BASE / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            source = archive.extractfile(member)
            if source is None:
                continue
            with source, destination.open("wb") as output:
                shutil.copyfileobj(source, output)
            destination.chmod(member.mode & 0o777)
    BASE.mkdir(parents=True, exist_ok=True)


def unit_text() -> str:
    return f"""[Unit]
Description=NEXUS Xray Personal VLESS WebSocket Service
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User={RUN_USER}
Group={RUN_USER}
ExecStart={BIN_DIR}/xray run -config {ETC_DIR}/config.json
Restart=on-failure
RestartSec=3
LimitNOFILE=65535
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths={BASE}
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6
LockPersonality=true
MemoryDenyWriteExecute=true

[Install]
WantedBy=multi-user.target
"""


def make_backup() -> Path | None:
    if not BASE.exists():
        return None
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    BACKUP_DIR.chmod(0o700)
    archive = BACKUP_DIR / f"nexus-xray-{time.strftime('%Y%m%d-%H%M%S')}.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(BASE, arcname="nexus-xray")
        if SERVICE_PATH.exists():
            tar.add(SERVICE_PATH, arcname="systemd/nexus-xray.service")
    archive.chmod(0o600)
    return archive


def service_active() -> bool:
    result = run(["systemctl", "is-active", "--quiet", SERVICE], timeout=10)
    return result.returncode == 0


def local_listener(port: int, timeout: float = 2.0) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False


def ensure_port_available(port: int) -> None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind(("0.0.0.0", port))
    except OSError as exc:
        raise RuntimeError(f"TCP port {port} is already in use or cannot be bound: {exc}") from exc
    finally:
        sock.close()


def install(public_url: str | None, version: str | None, port: int, ws_path: str | None,
            confirm: bool) -> None:
    report = host_report()
    print_report(report)
    require_host(report)
    if not 1024 <= port <= 65535:
        raise RuntimeError("Backend port must be between 1024 and 65535.")
    if SERVICE_PATH.exists() or service_active():
        raise RuntimeError("NEXUS service already exists. Use --status or --client-url; do not run installation again.")
    ensure_port_available(port)
    print("\nPlanned changes:")
    print(f"  - Download latest stable Xray from XTLS/Xray-core and verify .dgst SHA-256")
    print(f"  - Install binary under {BIN_DIR}")
    print(f"  - Create dedicated unprivileged service account: {RUN_USER}")
    print(f"  - Write private VLESS WebSocket configuration (listen port {port})")
    print(f"  - Create and enable {SERVICE}")
    print("  - No firewall rule, kernel module, routing, or sysctl setting will be changed")
    print("  - InstaBox public URL is created separately from the Dashboard Ports tab")
    if not confirm:
        answer = input(f"\nType exactly '{CONFIRM_INSTALL}' to continue: ").strip()
        if answer != CONFIRM_INSTALL:
            print("Aborted. No system changes were made.")
            return

    had_existing_data = BASE.exists()
    snapshot = make_backup()
    if snapshot:
        print(f"Existing NEXUS data backed up to {snapshot}")
    created_user = False
    service_written = False
    try:
        ETC_DIR.mkdir(parents=True, exist_ok=True)
        version_tag = install_downloaded_xray(version)
        uid = str(uuid.uuid4())
        secret_path = ws_path or "/" + __import__("secrets").token_urlsafe(24)
        if not re.fullmatch(r"/[A-Za-z0-9._~-]{15,119}", secret_path):
            raise RuntimeError("WebSocket path must be a /-prefixed 16–120 character URL-safe path.")
        config = make_config(uid, secret_path, port)
        config_path = ETC_DIR / "config.json"
        atomic_private(config_path, json.dumps(config, indent=2) + "\n", 0o600)
        atomic_private(ETC_DIR / "credentials.json",
                       json.dumps({"uuid": uid, "path": secret_path, "port": port,
                                   "xray_version": version_tag}, indent=2) + "\n", 0o600)
        created_user = create_service_user()
        os.chown(config_path, 0, grp.getgrnam(RUN_USER).gr_gid)
        config_path.chmod(0o640)
        unit = unit_text()
        atomic_private(SERVICE_PATH, unit, 0o644)
        service_written = True
        check = run([str(BIN_DIR / "xray"), "run", "-test", "-config", str(config_path)], timeout=20)
        if check.returncode != 0:
            raise RuntimeError("Xray config validation failed: " + (check.stderr or check.stdout)[-1200:])
        run(["systemctl", "daemon-reload"], check=True)
        run(["systemctl", "enable", "--now", SERVICE], check=True, timeout=45)
        time.sleep(2)
        if not service_active():
            raise RuntimeError("systemd did not report NEXUS as active.")
        if not local_listener(port):
            raise RuntimeError(f"Xray service is active but TCP/{port} did not accept a local connection.")
        print("\nINSTALLATION COMPLETE — local service is running.")
        print(f"  Service: systemctl status {SERVICE}")
        print(f"  Backend: TCP {port}, WebSocket path stored privately")
        print(f"  Xray version: {version_tag}")
        print("  Public reachability: NOT TESTED")
        print("  Client handshake: NOT TESTED")
        if public_url:
            write_client_files(public_url)
        else:
            print("\nNEXT: In InstaBox Dashboard open Ports, publish this machine's TCP port")
            print(f"      {port} as a Public HTTPS URL, then run:")
            print(f"      python3 nexus_installer.py --client-url https://YOUR-PUBLISHED-HOST")
    except Exception:
        print("\nInstallation failed; attempting scoped rollback.", file=sys.stderr)
        try:
            run(["systemctl", "disable", "--now", SERVICE], timeout=20)
        except Exception:
            pass
        if service_written:
            try:
                SERVICE_PATH.unlink(missing_ok=True)
                run(["systemctl", "daemon-reload"], timeout=20)
            except Exception:
                pass
        if snapshot:
            try:
                restore_backup(snapshot)
                print(f"Previous NEXUS data restored from {snapshot}", file=sys.stderr)
            except Exception as rollback_error:
                print(f"Rollback needs manual review: {rollback_error}", file=sys.stderr)
            print(f"Backup retained: {snapshot}", file=sys.stderr)
        elif not had_existing_data:
            shutil.rmtree(BASE, ignore_errors=True)
        if created_user:
            try:
                run(["userdel", RUN_USER], timeout=10)
            except Exception:
                pass
        raise


def parse_public_host(raw: str) -> str:
    parsed = urllib.parse.urlparse(raw if "://" in raw else "https://" + raw)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise RuntimeError("Enter the HTTPS URL or hostname printed by InstaBox, without credentials.")
    if parsed.port not in (None, 443):
        raise RuntimeError("The HTTPS published endpoint should use the provider's standard HTTPS port.")
    return parsed.hostname


def write_client_files(public_url: str) -> Path:
    host = parse_public_host(public_url)
    if not SERVICE_PATH.exists() or not service_active():
        raise RuntimeError("NEXUS systemd service is not active; run --status and start it first.")
    credentials = json.loads((ETC_DIR / "credentials.json").read_text(encoding="utf-8"))
    uid, path, port = credentials["uuid"], credentials["path"], credentials["port"]
    from urllib.parse import quote
    query = (
        "encryption=none&security=tls"
        f"&sni={quote(host, safe='')}&type=ws"
        f"&host={quote(host, safe='')}&path={quote(path, safe='')}"
    )
    uri = f"vless://{uid}@{host}:443?{query}#NEXUS-Personal"
    client = BASE / "client-vless-uri.txt"
    atomic_private(client, uri + "\n", 0o600)
    print(f"Client URI written to {client} (permissions 0600; treat it as a password).")
    print("Copy this URI into V2RayNG / v2rayN / a compatible Xray client.")
    print("The URL, TLS and WebSocket parameters are generated; connection is NOT yet verified.")
    return client


def status() -> int:
    report = host_report()
    print_report(report)
    result = run(["systemctl", "status", SERVICE, "--no-pager"], timeout=15)
    print(result.stdout or result.stderr or "Service is not installed.")
    if service_active():
        try:
            credentials = json.loads((ETC_DIR / "credentials.json").read_text(encoding="utf-8"))
            port = int(credentials["port"])
            print(f"Local TCP/{port} listener: " + ("ACCEPTING" if local_listener(port) else "NO RESPONSE"))
        except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
            print(f"Local listener check unavailable: {exc}")
    print("Public reachability / client handshake: not proven by local status.")
    return result.returncode


def uninstall(purge: bool) -> None:
    if not is_root():
        raise RuntimeError("Run as root.")
    phrase = CONFIRM_REMOVE if purge else "REMOVE NEXUS SERVICE"
    answer = input(f"Type exactly '{phrase}' to continue: ").strip()
    if answer != phrase:
        print("Aborted.")
        return
    run(["systemctl", "disable", "--now", SERVICE], timeout=30)
    SERVICE_PATH.unlink(missing_ok=True)
    run(["systemctl", "daemon-reload"], timeout=20)
    if purge:
        shutil.rmtree(BASE, ignore_errors=False)
        try:
            run(["userdel", RUN_USER], timeout=10)
        except Exception:
            pass
        print("NEXUS service and credentials removed.")
    else:
        print(f"Service removed. Config and credentials preserved at {BASE}.")
    print("Any public port must be unpublished separately in InstaBox Dashboard.")



def require_installed() -> None:
    if not is_root():
        raise RuntimeError("Run with sudo/root.")
    if not SERVICE_PATH.exists() or not (ETC_DIR / "config.json").exists():
        raise RuntimeError("NEXUS Xray is not installed; run --install first.")


def create_backup_action() -> Path:
    require_installed()
    snapshot = make_backup()
    if snapshot is None:
        raise RuntimeError("There is no NEXUS data directory to back up.")
    print(f"Backup saved: {snapshot}")
    return snapshot


def update_xray(version: str | None) -> None:
    report = host_report()
    print_report(report)
    require_host(report)
    require_installed()
    if not service_active():
        raise RuntimeError("NEXUS service is not active. Start it before updating.")
    answer = input("Type exactly 'UPDATE NEXUS XRAY' to continue: ").strip()
    if answer != "UPDATE NEXUS XRAY":
        print("Update cancelled. No changes made.")
        return
    snapshot = make_backup()
    if snapshot is None:
        raise RuntimeError("Could not create a backup before update; refusing to continue.")
    try:
        tag = install_downloaded_xray(version)
        config_path = ETC_DIR / "config.json"
        check = run([str(BIN_DIR / "xray"), "run", "-test", "-config", str(config_path)], timeout=20)
        if check.returncode != 0:
            raise RuntimeError("Updated Xray rejected the current config: " + (check.stderr or check.stdout)[-1000:])
        credentials_path = ETC_DIR / "credentials.json"
        credentials = json.loads(credentials_path.read_text(encoding="utf-8"))
        credentials["xray_version"] = tag
        atomic_private(credentials_path, json.dumps(credentials, indent=2) + "\n", 0o600)
        run(["systemctl", "restart", SERVICE], check=True, timeout=45)
        if not service_active() or not local_listener(int(credentials["port"])):
            raise RuntimeError("Updated service did not pass local health checks.")
        print(f"Xray updated to {tag}. Local service is active; public reachability is not tested.")
        print(f"Backup retained: {snapshot}")
    except Exception:
        print("Update failed; restoring previous binary and configuration.", file=sys.stderr)
        run(["systemctl", "stop", SERVICE], timeout=20)
        restore_backup(snapshot)
        run(["systemctl", "start", SERVICE], timeout=30)
        print(f"Rollback completed from {snapshot}", file=sys.stderr)
        raise
def main() -> int:
    parser = argparse.ArgumentParser(description="NEXUS InstaBox Xray personal-use installer")
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--check", action="store_true", help="Read-only preflight")
    actions.add_argument("--dry-run", action="store_true", help="Show installation plan without changes")
    actions.add_argument("--install", action="store_true", help="Install Xray VLESS-WebSocket service")
    actions.add_argument("--status", action="store_true", help="Show service status")
    actions.add_argument("--backup", action="store_true", help="Create a private data/config backup")
    actions.add_argument("--update", action="store_true", help="Update Xray with backup and rollback")
    actions.add_argument("--client-url", help="Generate client URI after publishing HTTPS port")
    actions.add_argument("--uninstall", action="store_true", help="Remove service, preserve credentials")
    actions.add_argument("--purge", action="store_true", help="Remove service and all local config/credentials")
    parser.add_argument("--public-url", help="Published HTTPS URL; optional during initial installation")
    parser.add_argument("--version", help="Pin an exact stable Xray tag, e.g. v26.11.9")
    parser.add_argument("--port", type=int, default=LISTEN_PORT, help="Local backend port (default 10000)")
    parser.add_argument("--path", help="Optional WS path; generated securely if omitted")
    args = parser.parse_args()

    banner()
    try:
        if args.check:
            report = host_report()
            print_report(report)
            require_host(report)
            return 0
        if args.dry_run:
            report = host_report()
            print_report(report)
            require_host(report)
            print("\nDRY-RUN: no files, services or network settings will be changed.")
            print(f"Would install Xray into {BIN_DIR}, configure VLESS WS on TCP/{args.port}, and create {SERVICE}.")
            return 0
        if args.install:
            install(args.public_url, args.version, args.port, args.path, False)
            return 0
        if args.status:
            return status()
        if args.backup:
            create_backup_action()
            return 0
        if args.update:
            update_xray(args.version)
            return 0
        if args.client_url:
            if not is_root():
                raise RuntimeError("Run with sudo/root to read the protected server credentials.")
            write_client_files(args.client_url)
            return 0
        if args.uninstall:
            uninstall(False)
            return 0
        if args.purge:
            uninstall(True)
            return 0
    except (OSError, ValueError, urllib.error.URLError, zipfile.BadZipFile,
            subprocess.CalledProcessError, subprocess.TimeoutExpired, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
