# Architecture

## Runtime model

NEXUS is a single Python CLI. It deploys one Xray-core process on the Linux machine and uses the hosting provider's HTTPS/WebSocket public port as the ingress.

    Android client
        |
        | VLESS + WebSocket + TLS (HTTPS/443)
        v
    InstaBox HTTPS/WebSocket port proxy
        |
        | HTTP WebSocket (local TCP)
        v
    Xray VLESS inbound (local TCP :18080)
        |
        v
    Xray freedom outbound
        |
        v
    Internet

The public port is not itself an authentication mechanism. The VLESS UUID authenticates each configured personal device. The full profile URI is secret and must not be shared.

## File layout

- /data/nexus/bin/xray — verified Xray executable
- /data/nexus/conf/config.json — Xray server config (root-owned, service group readable)
- /data/nexus/conf/clients.json — per-device UUID registry (root-only)
- /data/nexus/conf/state.json — endpoint, random WebSocket path and version state (root-only)
- /data/nexus/clients — per-device VLESS URI and optional QR (root-only directory)
- /data/nexus/backups — timestamped backup sets and SHA256 manifests
- /etc/systemd/system/nexus-xray.service — hardened unprivileged service

## Provisioning flow

1. Read-only preflight and explicit install plan.
2. Root/systemd/data-disk and TCP-port checks.
3. User confirmation.
4. Discover the latest non-prerelease Xray release from the official GitHub API.
5. Download matching Linux archive and official digest; verify SHA256 before extraction.
6. Extract only allow-listed binary/geodata members; reject symlinks.
7. Create the unprivileged service account and directories.
8. Generate random UUID and high-entropy WebSocket path.
9. Validate config using Xray's own run-test command.
10. Install and enable the systemd service.
11. Confirm local WebSocket HTTP 101.
12. Publish the port via the official InstaBox CLI if requested.
13. Generate a VLESS URI and optionally QR.
14. Do not report phone connectivity until the Android client is tested.

## Security boundaries

- TLS is terminated by the platform HTTPS ingress. The service sees WebSocket traffic inside the machine; trust the host provider as a network intermediary.
- Each device uses a different UUID. Revocation removes the UUID from the Xray user list.
- The service runs as nexus, not root.
- No inbound UDP is configured.
- No open admin panel or unauthenticated HTTP/SOCKS inbound is created.
- Outbound proxying is only available to a client with a configured UUID; the intended use remains the owner's devices and traffic.
- Public reachability is tested independently from service state.
- User confirmation is required before install, update, restore, device changes and uninstall.

## Recovery model

Backups include the binary, Xray config, device registry, state and systemd unit. Each file gets a SHA256 manifest entry. Restore verifies the manifest and allow-lists every restore path. It takes a pre-restore snapshot first and attempts to roll back if restore fails. Purge mode writes a recovery backup outside the data directory before deleting it.

## Non-goals of v1.0.0

- No raw UDP, WireGuard, AmneziaWG, Hysteria2 or TUIC adapter for InstaBox.
- No multi-tenant or public VPN service.
- No billing/subscription panel, reseller functions, public signup or admin web dashboard.
- No automatic deployment of third-party management panels.
- No artificial traffic or workaround for provider pause/usage policies.
