# Changelog

## 0.4.1 — Existing-service detection
- Check whether the NEXUS systemd service already exists before checking whether its backend port is occupied.
- Improve `--status` to show whether the local TCP listener accepts a connection.
- Prevent an already-running NEXUS instance from producing a misleading port-in-use installation error.

## 0.4.0 — InstaBox installer and deployment guide
- Added a standard-library InstaBox-specific installer for Xray VLESS-WebSocket.
- Added Debian/Ubuntu amd64, systemd, root and persistent /data preflight gates.
- Added official Xray stable release resolution and .dgst SHA-256 verification.
- Added private config/credential generation, a dedicated unprivileged service account and hardened systemd unit.
- Added service status, client URI generation, uninstall and purge operations with explicit confirmations.
- Updated the InstaBox guide for the minimal template, SSH tokens, outbound network policy, public ports and Python 3 command.
- Added tests and CI coverage for the InstaBox installer.

## 0.3.0 — Adapter catalog and private config generation
- Added panel compatibility catalog for Hiddify, 3X-UI, Marzban, Remnawave and S-UI.
- Added conservative panel preflight warnings for OS, RAM, disk, Docker and InstaBox constraints.
- Added VLESS-over-WebSocket Xray configuration and client URI artifact generator.
- Added private atomic file writing and overwrite protection for generated credentials.
- Added documentation that InstaBox public ports are HTTPS web publishing, while port-forward is a private localhost tunnel.
- Clarified that WebSocket forwarding must be verified with an actual client handshake.
- No privileged install, firewall mutation or remote installer execution is performed by the artifact generator.

## 0.2.0 — Host preflight and protocol planner
- Expanded host detection: OS, kernel, architecture, init, container hints, CPU, memory and disk.
- Added TUN device and effective Linux capability checks.
- Added read-only local TCP/UDP socket-table inspection.
- Added conservative protocol compatibility matrix and panel dry-run selection.
- Added JSON report export with mode 0600 and exclusive-create protection.
- Added unit tests and GitHub Actions CI for Python 3.10–3.13.
- Clarified that unknown UDP ingress is not the same as proven blocked ingress.
- Kept all privileged installation and network mutation disabled.

## 0.1.0 — Initial scaffold
- Created the initial Python CLI.
- Added read-only system and host capability inspection.
- Added a no-side-effect dry-run.
- Documented InstaBox web-port and UDP constraints.
- Explicitly deferred all privileged installers and configuration changes.
