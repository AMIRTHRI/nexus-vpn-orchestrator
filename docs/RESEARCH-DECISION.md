# Decision Notes: Panels and Transports for Constrained Hosts

**Research snapshot: 3 December 2026.** Treat release numbers and feature matrices as time-sensitive; refresh official documentation before implementing installers.

## Executive recommendation

For a host whose only confirmed public ingress is an HTTPS web-port publisher, prioritize a TCP/TLS-based Xray or sing-box deployment path and treat UDP protocols as conditional. The most important design decision is not the panel brand: it is whether the host can accept the transport required by the client.

Do not assume that an HTTPS URL supplied by a platform is equivalent to a raw public TCP or UDP listener.

## Panel comparison

| Project | Main engine / role | Relevant strengths | Constraints for this project |
|---|---|---|---|
| Hiddify Manager | Multi-protocol management panel | Official guide lists VLESS, VMess, Trojan, Reality, Shadowsocks, Hysteria2, TUIC, WireGuard and additional transports | Broad support list does not prove reachability on every host; WireGuard/Hysteria2/TUIC remain UDP-dependent |
| 3X-UI | Xray-based panel | Current docs list VLESS, VMess, Trojan, Shadowsocks, WireGuard, AmneziaWG, Hysteria2, TUIC, HTTP/SOCKS and tunnel inbounds; supports TCP, WebSocket, gRPC, HTTPUpgrade and XHTTP | Respect its personal-use positioning; multiple transports need UDP and/or specific host capabilities |
| Remnawave | Panel + separate Xray node | Modern panel/node separation and managed node lifecycle | Panel alone does not include Xray-core; official docs require a separately deployed Node with Docker |
| Marzban | Xray management panel | Python-centric stack and API-driven management | Narrower Xray scope; assess current release and maintenance before selection |
| S-UI | sing-box-based panel | Tracks sing-box capabilities and provides a panel layer | Verify exact protocol and release support upstream before automating |

## Transport compatibility principles

| Transport / feature | Network or host requirement | NEXUS rule |
|---|---|---|
| VLESS over WebSocket/TLS, gRPC/TLS, XHTTP/TLS | Working TCP/TLS ingress end-to-end | Mark as candidate only; require client-side authentication and traffic test |
| WireGuard | Inbound UDP and working peer handshake; TUN/routing capabilities may be required for full-tunnel setup | Never mark compatible based only on local UDP bind |
| Hysteria2 | UDP/QUIC ingress | Require external UDP test and client handshake |
| TUIC | UDP/QUIC ingress | Require external UDP test and client handshake |
| AmneziaWG | UDP remains fundamental, including userspace implementations | Userspace does not solve blocked inbound UDP |
| Xray/sing-box TUN mode | TUN device and required privileges/capabilities | Require explicit device and capability checks |

## InstaBox: key platform boundary

Official InstaBox docs describe Public Ports as HTTPS URLs for web servers. The public-port API should not be treated as generic raw TCP/UDP forwarding. The Terms (retrieved 3 December 2026) distinguish paid and free use: personal VPN/proxy traffic is permitted on paid plans subject to the agreement, while the free plan prohibits a relay carrying general Internet traffic.

Implications:
- A reachable HTTPS page does not prove UDP port publication.
- WireGuard, Hysteria2 and TUIC remain unavailable/unknown until a confirmed raw UDP ingress path exists.
- If public exposure only supports web traffic, investigate supported TCP/TLS proxy transports instead.
- Do not attempt to circumvent platform restrictions. Operate within the account plan and current Terms.

## Candidate choices

1. First candidate for broad protocol choice: Hiddify Manager, when the host is a supported conventional Linux server and its network requirements are met.
2. Candidate for Xray-centric personal deployments: 3X-UI, subject to its personal-use notice and transport requirements.
3. Candidate when a panel/node architecture is needed: Remnawave, but its node is a separate component and requires Docker.
4. For sing-box-centric environments: S-UI, after validating exact current upstream versions.

For the constrained InstaBox machine, NEXUS must not automatically install any panel until published-port behavior, privileges, OS support, persistence, and inbound transport are proven. A preflight report may recommend a TCP/TLS candidate, but end-to-end client validation is still mandatory.

## Installer engineering requirements

- Use exact upstream release URLs and pinned versions, not floating latest tags.
- Verify checksums/signatures where upstream publishes them.
- Avoid opaque shell-pipe installers. Download, inspect, verify, then run a transparent installer only after consent.
- Print each planned file, package, service, port and firewall change.
- Snapshot existing configuration before every mutation.
- Keep rollback scoped to files and services the installer itself changed.
- Use secure permissions for generated credentials; never print private keys into logs.
- Separate local service health, public transport reachability, and actual client handshake into distinct statuses.
- Mark anything not externally measured as UNKNOWN / NOT TESTED, never success.

## Primary sources

- InstaBox docs: https://instabox.sh/docs
- InstaBox public ports API: https://instabox.sh/docs/api/ports.md
- InstaBox Terms: https://instabox.sh/terms
- Hiddify Manager official guide: https://hiddify.com/manager/
- Hiddify Manager repository: https://github.com/hiddify/Hiddify-Manager
- 3X-UI official repository: https://github.com/MHSanaei/3x-ui
- 3X-UI inbound and protocol docs: https://docs.sanaei.dev/docs/config/inbounds/
- Remnawave Node docs: https://docs.rw/install/remnawave-node/
- Remnawave requirements: https://docs.rw/install/requirements/
- sing-box upstream: https://github.com/SagerNet/sing-box
- Xray-core upstream: https://github.com/XTLS/Xray-core
