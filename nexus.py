#!/usr/bin/env python3
"""NEXUS VPN ORCHESTRATOR — safe, read-only Linux preflight and deployment planner.

v0.2.0 deliberately does not install third-party panels or mutate host networking.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Sequence

VERSION = "0.2.0"
GITHUB = "https://github.com/AMIRTHRI/nexus-vpn-orchestrator"
COLORS = {
    "reset": "\033[0m", "cyan": "\033[96m", "blue": "\033[94m",
    "magenta": "\033[95m", "green": "\033[92m", "yellow": "\033[93m",
    "red": "\033[91m", "dim": "\033[2m", "bold": "\033[1m",
}
CAPABILITIES = {
    0: "CAP_CHOWN", 1: "CAP_DAC_OVERRIDE", 2: "CAP_DAC_READ_SEARCH",
    3: "CAP_FOWNER", 4: "CAP_FSETID", 5: "CAP_KILL", 6: "CAP_SETGID",
    7: "CAP_SETUID", 8: "CAP_SETPCAP", 9: "CAP_LINUX_IMMUTABLE",
    10: "CAP_NET_BIND_SERVICE", 11: "CAP_NET_BROADCAST", 12: "CAP_NET_ADMIN",
    13: "CAP_NET_RAW", 14: "CAP_IPC_LOCK", 15: "CAP_IPC_OWNER",
    16: "CAP_SYS_MODULE", 17: "CAP_SYS_RAWIO", 18: "CAP_SYS_CHROOT",
    19: "CAP_SYS_PTRACE", 20: "CAP_SYS_PACCT", 21: "CAP_SYS_ADMIN",
    22: "CAP_SYS_BOOT", 23: "CAP_SYS_NICE", 24: "CAP_SYS_RESOURCE",
    25: "CAP_SYS_TIME", 26: "CAP_SYS_TTY_CONFIG", 27: "CAP_MKNOD",
    28: "CAP_LEASE", 29: "CAP_AUDIT_WRITE", 30: "CAP_AUDIT_CONTROL",
    31: "CAP_SETFCAP", 32: "CAP_MAC_OVERRIDE", 33: "CAP_MAC_ADMIN",
    34: "CAP_SYSLOG", 35: "CAP_WAKE_ALARM", 36: "CAP_BLOCK_SUSPEND",
    37: "CAP_AUDIT_READ", 38: "CAP_PERFMON", 39: "CAP_BPF", 40: "CAP_CHECKPOINT_RESTORE",
}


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


def run_readonly(argv: Sequence[str], timeout: float = 3.0) -> str | None:
    """Run a fixed argument vector; no shell, stdin, or unbounded process."""
    if not argv or not shutil.which(argv[0]):
        return None
    try:
        result = subprocess.run(
            list(argv), stdin=subprocess.DEVNULL, capture_output=True,
            text=True, timeout=timeout, check=False,
        )
        if result.returncode == 0:
            return result.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        pass
    return None


def read_file(path: str) -> str | None:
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


def bytes_available(path: str) -> int | None:
    try:
        stat = os.statvfs(path)
        return stat.f_bavail * stat.f_frsize
    except OSError:
        return None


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
    """Read Linux proc socket tables. This is local-only, not a public probe."""
    path = "/proc/net/tcp" if proto == "tcp" else "/proc/net/udp"
    raw = read_file(path)
    if raw is None:
        return "unknown"
    try:
        target = f"{port:04X}"
        for line in raw.splitlines()[1:]:
            fields = line.split()
            if len(fields) > 3 and fields[1].rsplit(":", 1)[-1].upper() == target:
                state = fields[3]
                if proto == "tcp":
                    return "LISTEN" if state == "0A" else f"present(state={state})"
                return "bound"
        return "no local socket found"
    except (IndexError, ValueError):
        return "unknown"


@dataclass
class Finding:
    name: str
    value: str
    status: str = "INFO"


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
        disk_free_bytes=bytes_available("/"),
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
               for proto in ("tcp", "udp") for port in (80, 443, 51820, 3478)},
    )


def yes(value: bool | None) -> str:
    return "yes" if value is True else "no" if value is False else "unknown"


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
    print(color("INTERPRETATION", "bold"))
    print("- A local listener or UDP bind does not prove an Internet client can reach it.")
    print("- A platform HTTPS URL is not proof of arbitrary TCP/UDP forwarding.")
    print("- A working VPN requires a real client handshake and successful traffic test.")
    print("- Missing TUN or NET_ADMIN can block kernel-routed/full-tunnel configurations.")
    print()


def protocol_matrix(report: HostReport, platform_hint: str = "unknown") -> list[dict[str, str]]:
    linux = sys.platform.startswith("linux")
    tun = report.tun_exists and report.tun_readable and report.tun_writable
    net_admin = report.cap_net_admin
    platform_is_webport = platform_hint.lower() in {"instabox", "https-only", "web-only"}
    return [
        {"option": "VLESS / Xray over WebSocket or XHTTP + TLS",
         "status": "CANDIDATE — END-TO-END TEST REQUIRED",
         "reason": "Needs a working TCP/TLS ingress and a compatible reverse-proxy path; HTTPS publication alone is not proof."},
        {"option": "Standard WireGuard",
         "status": "NOT VERIFIED — UDP INGRESS UNKNOWN" if platform_is_webport else "UDP INGRESS UNKNOWN",
         "reason": "Needs public inbound UDP and a successful peer handshake; full-tunnel routing may also need TUN and NET_ADMIN."},
        {"option": "Hysteria2 / TUIC",
         "status": "BLOCKED BY UNKNOWN UDP INGRESS" if platform_is_webport else "UDP INGRESS UNKNOWN",
         "reason": "QUIC is UDP-based; local UDP socket state does not establish public reachability."},
        {"option": "AmneziaWG",
         "status": "UDP INGRESS UNKNOWN",
         "reason": "Userspace mode can avoid a kernel module but does not remove the UDP transport requirement."},
        {"option": "Xray / sing-box TUN mode",
         "status": "HOST CAPABILITY CHECK REQUIRED",
         "reason": f"Linux={yes(linux)}, TUN device usable={yes(tun)}, CAP_NET_ADMIN={yes(net_admin)}."},
    ]


def print_matrix(report: HostReport, platform_hint: str) -> None:
    print(color("PROTOCOL COMPATIBILITY — CONSERVATIVE ASSESSMENT", "bold"))
    for item in protocol_matrix(report, platform_hint):
        print(f"\n{color(item['option'], 'cyan')}\n  {item['status']}\n  {item['reason']}")
    print()


def make_plan(report: HostReport, panel: str, platform_hint: str) -> list[dict[str, str]]:
    notes = {
        "3x-ui": "Official upstream installer is a privileged third-party script; v0.2.0 does not execute it.",
        "hiddify": "Official deployment expects a supported Ubuntu host with ports 80/443 free; v0.2.0 does not execute it.",
        "marzban": "Xray-centric panel; current upstream install and node requirements must be pinned and reviewed.",
        "remnawave": "Requires separate panel/node components and Docker; likely unsuitable if container privileges are restricted.",
        "s-ui": "sing-box panel; exact upstream release and platform requirements must be checked before install.",
        "none": "No panel selected; diagnostics only.",
    }
    return [
        {"phase": "READ ONLY", "action": "Collect host, OS, architecture, kernel, init, container, TUN and capability data."},
        {"phase": "READ ONLY", "action": f"Evaluate network constraints for platform hint: {platform_hint}."},
        {"phase": "REVIEW", "action": f"Selected panel: {panel}. {notes[panel]}"},
        {"phase": "REVIEW", "action": "Confirm the platform permits the intended personal VPN/proxy use."},
        {"phase": "BLOCKED", "action": "Do not install UDP-based services until public UDP ingress is independently proven."},
        {"phase": "NOT IMPLEMENTED", "action": "No package install, firewall change, service creation, sysctl write or panel script execution occurs in this release."},
    ]


def print_plan(plan: list[dict[str, str]]) -> None:
    print(color("DEPLOYMENT PLAN — DRY RUN ONLY", "bold"))
    for item in plan:
        tone = "green" if item["phase"] == "READ ONLY" else "yellow" if item["phase"] in {"BLOCKED", "NOT IMPLEMENTED"} else "cyan"
        print(f" [{color(item['phase'], tone)}] {item['action']}")
    print()


def save_json(report: HostReport, path: str) -> None:
    target = Path(path).expanduser()
    payload = json.dumps(asdict(report), indent=2, ensure_ascii=False) + "\n"
    # Exclusive creation prevents accidentally overwriting an existing report.
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    fd = os.open(target, flags, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(payload)
    except Exception:
        try:
            target.unlink()
        except OSError:
            pass
        raise
    print(f"Report saved to: {target}")


def interactive(platform_hint: str) -> None:
    banner()
    while True:
        print("  [1] Full read-only host preflight")
        print("  [2] Protocol compatibility matrix")
        print("  [3] Deployment dry-run planner")
        print("  [4] Exit")
        choice = input("\nSelect an option: ").strip()
        if choice == "4":
            return
        if choice not in {"1", "2", "3"}:
            print(color("Invalid selection.", "yellow"))
            continue
        report = collect_report()
        if choice == "1":
            render_report(report)
        elif choice == "2":
            render_report(report)
            print_matrix(report, platform_hint)
        else:
            panel = choose_panel()
            print_plan(make_plan(report, panel, platform_hint))


def choose_panel() -> str:
    options = {"1": "3x-ui", "2": "hiddify", "3": "marzban",
               "4": "remnawave", "5": "s-ui", "6": "none"}
    print("\nPanel selection:")
    for key, value in options.items():
        print(f"  [{key}] {value}")
    return options.get(input("Choose: ").strip(), "none")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="NEXUS — safety-first VPN/proxy host preflight and planner"
    )
    parser.add_argument("--report", action="store_true", help="Print read-only host report")
    parser.add_argument("--matrix", action="store_true", help="Print conservative protocol matrix")
    parser.add_argument("--dry-run", action="store_true", help="Print deployment plan only")
    parser.add_argument("--panel", choices=("3x-ui", "hiddify", "marzban", "remnawave", "s-ui", "none"), default="none")
    parser.add_argument("--platform", choices=("unknown", "instabox", "https-only", "web-only"), default="unknown")
    parser.add_argument("--json", metavar="PATH", help="Save read-only report as JSON (mode 0600)")
    args = parser.parse_args()
    selected = sum((args.report, args.matrix, args.dry_run, bool(args.json)))
    if selected > 1:
        parser.error("Choose only one action among --report, --matrix, --dry-run and --json.")
    if selected:
        banner()
        report = collect_report()
        if args.report:
            render_report(report)
        elif args.matrix:
            render_report(report)
            print_matrix(report, args.platform)
        elif args.dry_run:
            print_plan(make_plan(report, args.panel, args.platform))
        else:
            save_json(report, args.json)
    else:
        interactive(args.platform)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled.", file=sys.stderr)
        raise SystemExit(130)
