# InstaBox Compatibility Notes

**Status: verify the current account, machine and service behavior before deployment.**

## What the official documentation establishes

InstaBox describes Public Ports as a way to give a web server in a machine an HTTPS URL. The public-port API is therefore a web publishing feature; an HTTPS endpoint is not evidence of generic inbound TCP or UDP forwarding.

- Docs: https://instabox.sh/docs
- Public ports API: https://instabox.sh/docs/api/ports.md
- Terms: https://instabox.sh/terms

## Consequences for VPN transports

| Component | Transport dependency | What must be proven |
|---|---|---|
| VLESS over WebSocket + TLS | TCP/HTTPS | A client must complete a real authenticated connection through the published route |
| VLESS XHTTP/gRPC over TLS | TCP/HTTPS | The full proxy handshake and traffic flow must work |
| Standard WireGuard | UDP | Inbound UDP delivery to the machine and a successful peer handshake |
| Hysteria2 | UDP/QUIC | Inbound UDP delivery and client handshake |
| TUIC | UDP/QUIC | Inbound UDP delivery and client handshake |
| AmneziaWG | UDP | Inbound UDP delivery; userspace implementation does not remove UDP requirement |

Do not infer that a web port can carry arbitrary raw UDP. Do not assume a local UDP bind proves that a packet can arrive from the public Internet.

## Plan eligibility

The current InstaBox Terms (check the live version before use) state that:
- The free plan may not run a proxy/VPN/relay carrying general Internet traffic.
- Personal VPN/proxy traffic is permitted on paid plans, subject to the Terms.
- Customer is responsible for what is exposed through public ports.

This project targets authorized personal use, not bypassing platform limits.
