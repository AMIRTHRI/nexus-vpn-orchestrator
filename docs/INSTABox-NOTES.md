# InstaBox Compatibility and Operating Notes

**Verified against official documentation on 3 December 2026. Re-check live terms and plan limits before each deployment.**

## Machine model and persistence

InstaBox documents its machine as a Linux VM with its own kernel, root and Docker. Its current general-purpose template uses Debian 13 amd64, Python 3.13, a persistent data disk mounted at /data, and machine lifecycle/idle-pause controls. Machine and plan specs can differ by template and subscription.

NEXUS defaults to /data/nexus in InstaBox mode so the Xray binary, config, client registry, profiles and backups are not placed in the temporary /tmp filesystem.

Sources:
- https://instabox.sh/docs
- https://instabox.sh/terms
- https://instabox.sh/docs/machines/storage
- https://instabox.sh/docs/machines/auto-pause

## Supported ingress model

A published InstaBox port gives a web server inside the machine an HTTPS URL. Incoming HTTP requests are routed to the service listening on that local port. The port proxy supports WebSocket upgrades. Private ports add an InstaBox bearer-token check. Private ports are separate from raw TCP preview.

Documented constraints:
- Web port publishing: local ports 1024–65535, up to 16 ports per machine.
- Public ports are reachable by anyone who has the URL.
- Private ports require the port token and support browser cookies and bearer authentication.
- WebSockets work through the proxy.
- Raw TCP publishing is separately marked Preview / admin-only until generally enabled; its docs describe TLS/SNI use for TCP applications.
- The public-port documentation does not describe UDP publishing.

Sources:
- https://instabox.sh/docs/access/ports
- https://instabox.sh/docs/access/custom-domains

## NEXUS deployment choice

NEXUS v1.0.0 uses:
- One local Xray VLESS inbound on a configurable port (default 18080).
- WebSocket transport on a high-entropy path.
- A public InstaBox HTTPS hostname on TCP 443.
- One random UUID per personal device.
- VLESS client TLS enabled for the HTTPS endpoint.
- A dedicated unprivileged Linux service account and systemd unit.

The endpoint is public, but the service requires a valid VLESS UUID to authenticate. The URL itself is not a password; the full VLESS URI and UUID are sensitive.

The current implementation does not use an InstaBox private-port bearer token. This keeps the generated profile compatible with standard VLESS links and common Android clients. Do not share profile files.

## Why WireGuard is not installed on this path

WireGuard, AmneziaWG, Hysteria2 and TUIC depend on inbound UDP. InstaBox documents web ports and a separate raw TCP preview, not raw UDP forwarding. Local UDP bind permission is not evidence of public UDP ingress. NEXUS therefore does not deploy or advertise these protocols in the InstaBox adapter.

A future UDP feature should be added only after the platform officially documents UDP ingress and a real external peer handshake can be tested.

## Platform plan / use conditions

The Terms last updated November 30, 2026 state:
- Free-plan users may not run a VPN/proxy/relay carrying web browsing or general Internet traffic through a Sandbox.
- Personal VPN/proxy traffic is permitted on paid plans, subject to the rest of the Terms.
- Open proxies, public VPN exits and relays that forward third parties' traffic are prohibited.

NEXUS is designed for the customer's own personal traffic and devices. It is not a proxy-selling or public-relay tool.

Paid plans can configure idle auto-suspend. The InstaBox CLI documents the auto-suspend MACHINE 0 command to turn idle pause off on eligible paid plans. This does not guarantee unlimited run time or override plan maximum-runtime limits. Use the machine name/ID from the user's account CLI outside the machine.

Sources:
- https://instabox.sh/terms
- https://instabox.sh/docs/machines/auto-pause
- https://instabox.sh/docs/limits

## Deployment checklist

1. Confirm the account is on a plan permitted to carry your own VPN/proxy traffic.
2. Confirm the current machine is a Linux template with /data, root and systemd.
3. Ensure the instabox-port in-machine command is available.
4. Run NEXUS preflight and dry-run.
5. Confirm no local service uses the selected TCP port.
6. Install only after typing the explicit confirmation phrase.
7. Save the generated VLESS URI/QR privately.
8. Run nexus verify --full.
9. Import the profile into your Android client and test actual phone traffic.
10. Review auto-pause and machine lifecycle limits for the plan.

## Operational caveats

- Public port URLs are not secrets.
- The port proxy is an additional network hop; trust the platform with traffic passing through its ingress.
- When a machine is paused or stopped, the service is unavailable until it resumes/starts.
- The NEXUS full test from the machine does not replace the final Android-device test.
