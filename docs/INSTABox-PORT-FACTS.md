# InstaBox Port Model — Important distinction

The official InstaBox docs distinguish two features:

- **Public port publish**: gives a web server an HTTPS URL.
- **Private port-forward**: opens a private localhost tunnel while the CLI process remains running.

Neither description documents a generic public UDP forwarding feature. The second is useful for private admin access and development, but it is not a permanent public VPN endpoint.

## What this means

- Standard WireGuard, Hysteria2, TUIC and AmneziaWG need UDP ingress. Do not configure them as working through an HTTPS web URL.
- A VLESS WebSocket deployment behind an HTTPS reverse proxy is technically possible only if that proxy supports WebSocket Upgrade and routes the request path to the backend. InstaBox's retrieved public-port documentation does not establish that behavior, so NEXUS labels it experimental and requires an actual client handshake.
- gRPC/XHTTP also need the HTTP/2 or HTTP semantics they expect to be preserved by the front door. Do not assume this without provider documentation.
- The InstaBox free plan disallows a VPN/proxy/relay carrying general Internet traffic. Paid-plan personal VPN/proxy use is allowed subject to the current Terms.

Sources:
- https://instabox.sh/docs/ports.md
- https://instabox.sh/docs/api/ports.md
- https://instabox.sh/terms
