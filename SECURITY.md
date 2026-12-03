# Security Policy

## Supported use

NEXUS manages a personal, UUID-authenticated VLESS/WebSocket service. It is not intended to operate an open proxy, public VPN exit, reseller service, or relay for third-party traffic. Check the hosting provider's current Terms and plan restrictions before use.

## Reporting a vulnerability

Do not publish VPN URIs, UUIDs, private keys, access tokens, private hostnames, unredacted logs, or full diagnostic reports in public issues.

Use GitHub's private vulnerability reporting if enabled for this repository. Otherwise contact the maintainer through a trusted private channel.

## Security controls in v1.0.0

- External Xray binary is downloaded from the official XTLS/Xray-core GitHub release.
- The release's companion .dgst SHA256 value is checked before extraction.
- Archive extraction is allow-listed to specific files; symlink entries are rejected.
- The server runs as a dedicated unprivileged nexus account.
- The systemd service enables NoNewPrivileges, ProtectSystem=strict, ProtectHome, and additional sandboxing.
- VLESS UUID authentication is required per personal device.
- The WebSocket path is randomly generated.
- Configuration is owned by root and readable by the service group only.
- Client profiles and private state are created with mode 0600.
- Device revocation changes the live Xray client list and restarts the service.
- Mutating operations require exact interactive confirmation.
- Backups carry SHA256 manifests; restore checks the manifest and only restores an allow-listed set of files.
- No shell=True, opaque remote shell pipeline, firewall-rule editing, or UDP exposure is used.
- Public network reachability and actual client traffic are tested separately.
- Optional BBR/fq tuning is disabled in InstaBox mode, requires explicit Linux-host selection, stores previous kernel values, and can be reverted.

## Important limitations

- The public InstaBox web port is public; protect the VLESS URI and UUID. Do not share profiles.
- TLS terminates at the platform's HTTPS ingress. Treat the platform as a trusted network intermediary.
- A public WebSocket HTTP 101 response proves the WebSocket route, not successful VLESS authentication or phone-level connectivity.
- The full test uses a temporary local Xray client from the server machine; it does not replace testing the profile on the actual phone.
- InstaBox documentation does not establish generic public UDP port forwarding. NEXUS therefore does not deploy WireGuard, AmneziaWG, Hysteria2 or TUIC through its InstaBox web-port adapter.
- Auto-pause and machine lifecycle limits remain controlled by the hosting provider.
- Restore/uninstall/update operations require root and a functioning systemd environment.
- NEXUS does not yet support automated deployment of external panels such as Hiddify, 3X-UI, Marzban, Remnawave or S-UI.

## Secret handling

Treat every vless:// URI as a password. Store it only on the intended device, keep profile files private, and revoke the corresponding client if a device is lost or its profile is exposed.
