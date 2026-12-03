# Changelog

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
