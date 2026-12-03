#!/usr/bin/env python3
"""NEXUS VPN ORCHESTRATOR — read-only host diagnostics and dry-run planner.

This initial version never installs packages, edits firewall rules, writes
system configuration, or creates VPN credentials.
"""
from __future__ import annotations

import argparse
import os
import platform
import shutil
import socket
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

VERSION = "0.1.0"
C = {
    "reset": "\033[0m", "cyan": "\033[96m", "blue": "\033[94m",
    "magenta": "\033[95m", "green": "\033[92m", "yellow": "\033[93m",
    "red": "\033[91m", "dim": "\033[2m", "bold": "\033[1m",
}


def paint(value: str, color: str) -> str:
    if not sys.stdout.isatty() or os.getenv("NO_COLOR"):
        return value
    return f"{C[color]}{value}{C['reset']}"


def banner() -> None:
    print(paint(r"""
 _   _ _______  __  __ _   _ _____
| \ | | ____\ \/ / | | | / ____|
|  \| |  _|  \  /  | | | | (___
| |\  | |___ /  \  | |_| |\___ \
|_| \_|_____/_/\_\  \___/ |____/
""", "cyan"))
    print(paint(f" NEXUS VPN ORCHESTRATOR  v{VERSION}", "bold"))
    print(paint(" PROGRAMMER : AMIR TAHERI", "magenta"))
    print(paint(" https://github.com/AMIRTHRI", "blue"))
    print()


def command(args: Sequence[str]) -> str | None:
    """Run a bounded, read-only system query; never invoke a shell."""
    if not args or not shutil.which(args[0]):
        return None
    try:
        cp = subprocess.run(
            list(args), capture_output=True, text=True, timeout=4, check=False
        )
        if cp.returncode == 0:
            return (cp.stdout or "").strip()
    except (OSError, subprocess.TimeoutExpired):
        return None
    return None


def read_text(path: str) -> str | None:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return None


def probe_tcp(host: str, port: int, timeout: float = 1.5) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def probe_udp_local_bind(port: int) -> bool:
    """Only tests local bind permission; it does NOT test public reachability."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.bind(("0.0.0.0", port))
        return True
    except OSError:
        return False
    finally:
        sock.close()


@dataclass
class Finding:
    label: str
    value: str
    level: str = "info"


def collect() -> list[Finding]:
    findings: list[Finding] = []
    os_release = read_text("/etc/os-release") or "Unavailable"
    pretty = next((line.split("=", 1)[1].strip('"') for line in os_release.splitlines()
                   if line.startswith("PRETTY_NAME=")), os_release.splitlines()[0])
    findings.extend([
        Finding("Operating system", pretty),
        Finding("Kernel", platform.release()),
        Finding("Architecture", platform.machine()),
        Finding("Python", platform.python_version()),
        Finding("PID 1 / init", read_text("/proc/1/comm") or "Unknown"),
        Finding("systemd", "available" if shutil.which("systemctl") else "not detected"),
        Finding("Docker CLI", command(["docker", "--version"]) or "not detected"),
        Finding("Default route", command(["ip", "route", "show", "default"]) or "unknown"),
        Finding("Network interfaces", command(["ip", "-brief", "address"]) or "unknown"),
    ])

    tun = Path("/dev/net/tun")
    findings.append(Finding(
        "/dev/net/tun",
        "present" if tun.exists() else "not present",
        "ok" if tun.exists() else "warn",
    ))
    capeff = None
    status = read_text("/proc/self/status")
    if status:
        capeff = next((line.split(":", 1)[1].strip() for line in status.splitlines()
                       if line.startswith("CapEff:")), None)
    findings.append(Finding("Effective Linux capabilities", capeff or "unknown"))

    for port in (80, 443, 51820, 3478):
        tcp = probe_tcp("127.0.0.1", port)
        findings.append(Finding(f"Local TCP listener {port}", "accepting" if tcp else "no response"))
        udp_bind = probe_udp_local_bind(port)
        findings.append(Finding(
            f"Local UDP bind {port}",
            "bind permitted" if udp_bind else "bind unavailable",
            "ok" if udp_bind else "warn",
        ))

    nft = shutil.which("nft")
    iptables = shutil.which("iptables")
    findings.append(Finding("Firewall tooling", ", ".join(x for x in
        [f"nft ({nft})" if nft else "", f"iptables ({iptables})" if iptables else ""]
        if x) or "not detected"))
    return findings


def print_report(findings: list[Finding]) -> None:
    print(paint("HOST PREFLIGHT — READ ONLY", "bold"))
    print(paint("─" * 64, "dim"))
    for item in findings:
        color = {"ok": "green", "warn": "yellow", "error": "red"}.get(item.level, "cyan")
        print(f"{paint('•', color)} {item.label:<30} {item.value}")
    print()
    print(paint("NETWORK INTERPRETATION", "bold"))
    print("- Local TCP/UDP checks describe this host only; they do not prove public reachability.")
    print("- A UDP bind test is not an external UDP probe.")
    print("- A published HTTPS URL does not imply raw TCP/UDP port forwarding.")
    print("- Remote client handshake is required to confirm a usable VPN tunnel.")
    print()


def print_plan() -> None:
    print(paint("DRY-RUN — NO CHANGES WILL BE MADE", "bold"))
    steps = [
        ("READ ONLY", "Inspect host, kernel, capabilities and network environment"),
        ("READ ONLY", "Build a capability matrix; keep unverified transports unknown"),
        ("PLANNED", "Select an appropriate panel/engine only after compatibility review"),
        ("PLANNED", "Verify official release metadata and checksums before acquisition"),
        ("PLANNED", "Create a backup and rollback manifest before configuration changes"),
        ("PLANNED", "Apply changes only after a separate explicit confirmation"),
        ("PLANNED", "Verify service, port reachability and a real client handshake"),
    ]
    for kind, description in steps:
        print(f" [{kind:<9}] {description}")
    print()
    print("No install, write, firewall, service, or sysctl operation is implemented in v0.1.0.")


def interactive() -> None:
    banner()
    print("  [1] Run read-only preflight")
    print("  [2] Show deployment dry-run")
    print("  [3] Exit")
    choice = input("\nSelect an option: ").strip()
    if choice == "1":
        print_report(collect())
    elif choice == "2":
        print_plan()
    elif choice != "3":
        print(paint("Invalid selection.", "yellow"))


def main() -> int:
    parser = argparse.ArgumentParser(description="NEXUS host preflight and deployment planner")
    parser.add_argument("--report", action="store_true", help="Run read-only diagnostics")
    parser.add_argument("--dry-run", action="store_true", help="Display a no-side-effect plan")
    args = parser.parse_args()
    if args.report and args.dry_run:
        parser.error("Choose either --report or --dry-run.")
    if args.report or args.dry_run:
        banner()
        print_report(collect()) if args.report else print_plan()
    else:
        interactive()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nCancelled by user.", file=sys.stderr)
        raise SystemExit(130)
