# Changelog

## 1.0.0 — Personal Xray service manager
- Added official stable Xray release discovery and SHA256 digest verification.
- Added VLESS/WebSocket personal service deployment on a local high TCP port.
- Added unprivileged service account and hardened systemd service.
- Added InstaBox public HTTPS/WebSocket port publishing integration.
- Added per-device UUID provisioning, VLESS URI export and optional QR generation.
- Added service status, local/public WebSocket checks and full Xray client traffic test.
- Added per-device add/revoke, backup, manifest-verified restore, update and uninstall.
- Added rollback for failed install, device changes, update and restore.
- Added journal-based service log viewing.
- Added endpoint hostname validation and safer SOCKS5 response parsing.
- Added optional BBR + fq TCP tuning for explicitly selected conventional Linux hosts, with saved prior values and rollback; InstaBox mode remains read-only.
- Added InstaBox-specific operational and deployment documentation.
- WireGuard and UDP-based transports remain uninstalled because the documented InstaBox Public Port does not establish public UDP ingress.

## 0.2.0 — Host preflight and protocol planner
- Expanded host detection: OS, kernel, architecture, init, container hints, CPU, memory and disk.
- Added TUN device and effective Linux capability checks.
- Added read-only local TCP/UDP socket-table inspection.
- Added conservative protocol compatibility matrix and panel dry-run selection.
- Added JSON report export with mode 0600 and exclusive-create protection.
- Added unit tests and GitHub Actions CI for Python 3.10–3.13.
- Clarified that unknown UDP ingress is not the same as proven blocked ingress.

## 0.1.0 — Initial scaffold
- Created the initial Python CLI.
- Added read-only system and host capability inspection.
- Added a no-side-effect dry-run.
- Documented InstaBox web-port and UDP constraints.
