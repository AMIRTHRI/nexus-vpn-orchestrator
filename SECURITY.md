# Security Policy

## Scope

NEXUS is an early-stage host diagnostics and deployment-planning project.

## Reporting

Please do not publish credentials, VPN private keys, access tokens, public IPs tied to private systems, or full configuration dumps in public issues.

Use GitHub's private vulnerability reporting if enabled for this repository. Otherwise contact the maintainer through a trusted private channel.

## Safety guarantees in v0.2.0

- No shell execution through `shell=True`.
- No remote installer script is downloaded or executed.
- No firewall, routing, sysctl, package, service, or account changes are made.
- Local socket observations are never presented as proof of public reachability.
- JSON diagnostic reports are written with restrictive mode 0600 where supported.

## Known limitations

- Linux-oriented diagnostics; non-Linux hosts are not supported as deployment targets.
- Capability detection is based on the current process's effective capability mask.
- Public TCP/UDP reachability cannot be conclusively established from local inspection alone.
- Do not expose diagnostic reports publicly without reviewing host and network metadata.
