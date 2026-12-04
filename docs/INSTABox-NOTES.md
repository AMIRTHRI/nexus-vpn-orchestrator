# InstaBox Compatibility — machine-specific notes

Research checked: 4 December 2026. Verify the live provider documentation before each deployment.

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

- All standard Debian templates have systemd; the `minimal` template is a small Debian 13 machine, and the base toolchain includes Python 3 with venv/pip, git, curl, jq, and passwordless sudo.
- The minimal template does not include Docker. NEXUS's InstaBox Xray adapter does not depend on Docker.
- Kernel modules are disabled in InstaBox templates (`CONFIG_MODULES` off). DKMS, out-of-tree modules, `modprobe`, and `insmod` cannot be used.
- `/data` is persistent storage. Store service state and client config there.
- The Settings option `Open: connects anywhere` is a network egress policy; it lets the machine initiate outbound connections. It does not publish an inbound port.
- A public port gives an internal web server a public HTTPS URL. It is created separately in the dashboard's Ports tab.
- A private port-forward is an authenticated localhost tunnel for the operator, not a permanent public VPN listener.
- Public port proxying documents WebSocket support for private ports. The same Xray VLESS-WebSocket pattern through a public URL must still be confirmed by an actual client handshake; do not claim it from a published URL alone.
- SSH tokens are temporary bearer-like access credentials (default lifetime seven days). Anyone holding the one-line SSH token can open a shell; revoke it if disclosed.

Primary references:
- https://instabox.sh/docs/machines/templates
- https://instabox.sh/docs/access/ssh
- https://instabox.sh/docs/access/ports
- https://instabox.sh/docs/account/limits
- https://instabox.sh/terms

## Recommended fit for this machine

The adapter installs Xray as a TCP WebSocket backend on local port 10000, with TLS terminated at the InstaBox HTTPS public port. It does not use Docker, TUN, a kernel module, WireGuard, or NET_ADMIN.

The 2 vCPU / 4 GiB profile is adequate for a modest personal Xray deployment. Real throughput depends on host egress limits, proxy path, client network, and usage caps; it is not guaranteed by RAM/CPU alone.

## Protocol decisions

| Option | InstaBox consequence |
|---|---|
| VLESS WebSocket behind HTTPS | Best candidate; publish the local backend port and verify with a real V2RayNG/Xray handshake |
| VLESS gRPC/XHTTP | Not automatically assumed; front-door HTTP semantics need separate validation |
| WireGuard kernel | Not suitable for this template: raw UDP public ingress is not documented and kernel modules are disabled |
| Hysteria2 / TUIC | Require UDP/QUIC ingress; not supported by the documented HTTPS public-port feature |
| AmneziaWG userspace | No kernel module needed in userspace mode, but it still requires UDP; not a solution to missing UDP ingress |
| TUN mode | Requires accessible TUN device and NET_ADMIN; the TCP WS adapter avoids this requirement |

## Python package error

The Debian package named `python` is not the correct package to install. Use:
- `python3` to run the app;
- `python-is-python3` only if a `python` command alias is specifically desired.

The current InstaBox minimal template includes Python 3, so check `python3 --version` first. If genuinely missing, refresh apt metadata and install `python3`, not `python`.

## Policy

The Terms updated 30 November 2026 prohibit general-traffic VPN/proxy relays on the free plan. Running a VPN/proxy for the account owner's own traffic is permitted on paid plans, subject to the rest of the agreement. Public ports are accessible to anyone with their URL, and the customer is responsible for what they expose.

This project is intended for the owner's personal use. It is not designed for selling access, operating a public VPN exit, or circumventing platform quotas, network rules, or auto-pause.
