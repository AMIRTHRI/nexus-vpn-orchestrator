# InstaBox Compatibility — Verified platform facts

Research checked: 4 December 2026. Re-check live provider documentation before deployment.

## What InstaBox documents

- A machine is a Firecracker microVM. The default machine is Debian 13 (trixie), amd64, kernel 6.18.60; other templates differ. Python is preinstalled on most templates. The default template includes Docker, but `herdr` and `orca` omit it.
- Persistent user data belongs under `/data`; the default persistent disk is 20 GiB.
- `instabox port publish MACHINE PORT` creates a **public HTTPS URL for a web server** on that machine.
- `instabox port-forward MACHINE PORT` creates a **private localhost tunnel** until the command exits.
- The public-port documentation does not describe generic public raw UDP or arbitrary TCP forwarding.
- Paid plans permit a VPN/proxy for the customer's own traffic subject to the Terms. The free plan prohibits a proxy/VPN/relay carrying general Internet traffic. A tunnel used only to reach the customer's own machine/apps is distinguished from that relay restriction.

Primary references:
- https://instabox.sh/terms
- https://instabox.sh/docs
- https://instabox.sh/docs/ports.md
- https://instabox.sh/docs/api/ports.md
- https://instabox.sh/docs/limits.md

## Protocol consequences

| Option | What is documented / required | NEXUS decision |
|---|---|---|
| VLESS WS behind HTTPS publication | Requires an HTTP reverse proxy that preserves WebSocket Upgrade and routes the path to the service. InstaBox public-port WebSocket behavior is not confirmed in the documentation retrieved here. | Experimental candidate only; require live handshake test |
| VLESS gRPC/XHTTP | Requires the front door to preserve the relevant HTTP/2 or HTTP semantics and route correctly. | Unknown until verified |
| WireGuard | Requires raw inbound UDP and a successful peer handshake. | Not supported by the documented HTTPS-only public-port feature |
| Hysteria2 / TUIC | Require UDP/QUIC ingress. | Not supported by the documented HTTPS-only public-port feature |
| AmneziaWG | Still uses UDP even in userspace mode. | Not supported by the documented HTTPS-only public-port feature |
| Private port-forward | Localhost tunnel from a client machine while the CLI tunnel is running. | Useful for private admin access, not a permanent public VPN endpoint |

## Default machine assumptions

NEXUS must detect, not assume:
- exact template and OS;
- whether Docker exists and works;
- current user and sudo rights;
- TUN device and Linux capabilities;
- persistence and free space;
- network ingress behavior.

The default template is not the only template. The actual machine may be Ubuntu or another supported image. NEXUS must not assume Debian 13 if `/etc/os-release` says otherwise.

## Safety and compliance

- Do not create artificial activity to defeat auto-pause or runtime limits.
- Do not attempt to expose raw UDP through a feature documented only for HTTPS web publishing.
- Do not publish an unauthenticated management panel.
- Do not put API keys, UUIDs, private keys, or subscription URLs into public GitHub files or logs.
- Use paid-plan personal VPN only within the current Terms.
