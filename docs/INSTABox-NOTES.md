# InstaBox Compatibility — machine-specific notes

Research checked: 4 December 2026. Verify live provider documentation before each deployment.

## Facts visible in the user's machine dashboard

The screenshots supplied in this conversation show:
- machine name: `connect`;
- state: Running;
- source template: `minimal`;
- resource display: 2 vCPU, 4 GiB RAM, 20 GiB disk;
- network policy: `Open: connects anywhere`;
- terminal prompt is a root shell under `/data/home`.

The resource display does not establish actual free disk; inspect `df -h / /data`.

## What current InstaBox documentation says

- Standard Debian templates have systemd. The `minimal` template is a small Debian 13 machine. The base tools include Python 3 with venv/pip, git and curl.
- The minimal template does not include Docker. NEXUS's InstaBox Xray adapter does not depend on Docker.
- Kernel modules are disabled in InstaBox templates (`CONFIG_MODULES` off). DKMS, out-of-tree modules, `modprobe`, and `insmod` cannot be used.
- `/data` is persistent storage. Store service state and client config there.
- The Settings option `Open: connects anywhere` is a network egress policy. It lets the machine initiate outbound connections. It does not publish an inbound port.
- A standard published port gives a web server an HTTPS URL. It is created separately in the dashboard's Ports tab.
- A private port-forward is an authenticated localhost tunnel for the operator, not a permanent public VPN listener.
- InstaBox documents WebSocket support for its private port/browser flow. The standard public web-port path is used by this NEXUS adapter, but public WebSocket Upgrade must still be confirmed by a real client handshake.
- **Raw TCP publishing is a separate Preview feature.** Where the server enables it, `instabox port publish MACHINE PORT --tcp` exposes a raw TCP stream on a special TLS/SNI endpoint. The service in the machine receives TCP. This is not UDP; raw TCP preview is admin-only until generally enabled, then paid-plan only. It is not the transport used by the current NEXUS WebSocket installer.
- SSH tokens are temporary bearer-like access credentials (default lifetime seven days). Anyone holding the one-line SSH command/token can open a shell; revoke it if disclosed.

Primary references:
- https://instabox.sh/docs/machines/templates
- https://instabox.sh/docs/access/ssh
- https://instabox.sh/docs/access/ports
- https://instabox.sh/docs/account/limits
- https://instabox.sh/terms

## Recommended fit for this machine

The current adapter installs Xray as a TCP WebSocket backend on local port 10000, with TLS expected at the standard InstaBox HTTPS public-port edge. It does not use Docker, TUN, a kernel module, WireGuard, or NET_ADMIN.

For this installer, publish **port 10000 as a normal Public HTTPS web port**. Do not select Raw TCP Preview: that is a different byte-stream transport and requires a different Xray/TLS configuration.

The 2 vCPU / 4 GiB profile is adequate for a modest personal Xray deployment. Real throughput depends on host egress limits, proxy path, client network, and account usage limits; it is not guaranteed by RAM/CPU alone.

## Protocol decisions

| Option | InstaBox consequence |
|---|---|
| VLESS WebSocket behind standard HTTPS publication | Current NEXUS candidate; publish local port 10000 and verify with a real V2RayNG/Xray handshake |
| Raw TCP Preview | Separate TCP stream feature; not UDP and not compatible with the current WebSocket config without a separate adapter |
| VLESS gRPC/XHTTP | Not automatically assumed; front-door HTTP/2 or HTTP semantics need separate validation |
| WireGuard kernel | Not suitable for this template: raw UDP public ingress is not documented and kernel modules are disabled |
| Hysteria2 / TUIC | Require UDP/QUIC ingress; not supported by the documented HTTPS or raw-TCP port feature |
| AmneziaWG userspace | No kernel module needed in userspace mode, but it still requires UDP; not a solution to missing UDP ingress |
| TUN mode | Requires accessible TUN device and NET_ADMIN; the TCP WS adapter avoids this requirement |

## Python package error

The Debian package named `python` is not the correct package to install. Use `python3` to run the app. `python-is-python3` is only needed if the `python` command alias is specifically desired.

The InstaBox minimal template includes Python 3, so check `python3 --version` first. If it is genuinely missing, refresh apt metadata and install `python3`, not `python`.

## Policy

The Terms updated 30 November 2026 prohibit general-traffic VPN/proxy relays on the free plan. Running a VPN/proxy for the account owner's own traffic is permitted on paid plans, subject to the rest of the agreement. Public ports are accessible to anyone with their URL, and the customer is responsible for what they expose.

This project is intended for the owner's personal use. It is not designed for selling access, operating a public VPN exit, or circumventing platform quotas, network rules, or auto-pause.
