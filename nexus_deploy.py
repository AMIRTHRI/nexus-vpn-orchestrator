#!/usr/bin/env python3
"""NEXUS deployment artifact generator.

Generates reviewable config artifacts; it does not install Xray, open ports,
publish InstaBox ports, alter firewall rules, or claim reachability.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from nexus import collect_report, banner, render_report
from nexus_core import atomic_write_private
from nexus_adapters.catalog import PANELS, assess_panel
from nexus_adapters.xray_ws import generate_config, generate_client_uri, new_credentials


def panel_check(panel_key: str, instabox: bool) -> int:
    report = collect_report()
    render_report(report)
    ram_mib = report.memory_bytes // (1024 * 1024) if report.memory_bytes else None
    disk_mib = report.disk_free_bytes // (1024 * 1024) if report.disk_free_bytes else None
    warnings = assess_panel(
        panel_key, report.os_id, ram_mib, disk_mib,
        report.docker != "not detected", instabox=instabox,
    )
    panel = PANELS[panel_key]
    print(f"\nPANEL: {panel.name} — {panel.engine}")
    print(f"Official source: {panel.official_url}")
    for warning in warnings:
        print(f"  [REVIEW] {warning}")
    print("\nThis is a compatibility pre-check, not an installation or reachability guarantee.")
    return 0


def generate_ws(host: str, public_port: int, listen_port: int, output: str,
                overwrite: bool = False) -> int:
    user_uuid, path = new_credentials()
    config = generate_config(user_uuid, listen_port, path)
    uri = generate_client_uri(user_uuid, host, public_port, path)
    directory = Path(output).expanduser()
    directory.mkdir(parents=True, exist_ok=True)
    expected = [directory / "xray-server.json", directory / "client-vless-uri.txt",
                directory / "DEPLOYMENT-NOTES.txt"]
    if not overwrite:
        collisions = [str(path) for path in expected if path.exists()]
        if collisions:
            raise FileExistsError("Refusing to overwrite: " + ", ".join(collisions))
    server_path = atomic_write_private(
        directory / "xray-server.json",
        json.dumps(config, indent=2, ensure_ascii=False) + "\n",
        overwrite=overwrite,
    )
    client_path = atomic_write_private(
        directory / "client-vless-uri.txt", uri + "\n", overwrite=overwrite,
    )
    note = (
        "NEXUS generated artifacts\n"
        "=========================\n"
        f"Server config: {server_path.name}\n"
        f"Client URI: {client_path.name}\n"
        f"Local listener port: {listen_port}\n"
        f"Public TLS endpoint: {host}:{public_port}\n"
        f"WebSocket path: {path}\n\n"
        "IMPORTANT: This is a template for a TLS-terminating HTTP front door.\n"
        "The front door must preserve WebSocket Upgrade and route this path to\n"
        f"the server listener on port {listen_port}. InstaBox WebSocket support\n"
        "is not verified by this tool. No service was installed or started.\n"
        "Do not share the client URI; it contains a credential.\n"
    )
    atomic_write_private(directory / "DEPLOYMENT-NOTES.txt", note, overwrite=overwrite)
    print(f"Generated private files in: {directory}")
    print("  xray-server.json        (0600)")
    print("  client-vless-uri.txt    (0600; contains a secret)")
    print("  DEPLOYMENT-NOTES.txt    (0600)")
    print("\nNOT VERIFIED: the HTTP front door's WebSocket Upgrade behavior.")
    print("No network or system configuration was changed.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="NEXUS deployment artifact tools")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--panel-check", choices=tuple(PANELS))
    group.add_argument("--generate-vless-ws", action="store_true")
    parser.add_argument("--instabox", action="store_true",
                        help="Apply InstaBox-specific warnings to panel check")
    parser.add_argument("--host", help="Public TLS hostname for generated client URI")
    parser.add_argument("--public-port", type=int, default=443)
    parser.add_argument("--listen-port", type=int, default=10000)
    parser.add_argument("--output", default="./nexus-generated")
    parser.add_argument("--overwrite", action="store_true",
                        help="Replace existing generated files (otherwise refuses)")
    args = parser.parse_args()
    banner()
    if args.panel_check:
        return panel_check(args.panel_check, args.instabox)
    if not args.host:
        parser.error("--host is required with --generate-vless-ws")
    try:
        return generate_ws(args.host, args.public_port, args.listen_port,
                           args.output, args.overwrite)
    except (OSError, ValueError, FileExistsError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
