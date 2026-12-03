# InstaBox deployment guide

## 1. Inspect the machine

Run from the InstaBox machine shell:

    python3 nexus.py report
    python3 nexus.py matrix --platform instabox
    python3 nexus.py dry-run --platform instabox --publish --port 18080

The default port is 18080 because InstaBox web ports use the 1024–65535 range. Change it if another local service is already using that port.

## 2. Confirm platform eligibility

Read the current [InstaBox Terms](https://instabox.sh/terms). The Terms dated 30 November 2026 prohibit VPN/proxy relays on the free plan and prohibit open proxies, public VPN exits and relays for third-party traffic. Personal VPN/proxy traffic is permitted on paid plans subject to the agreement.

NEXUS is for your own traffic and devices only. Do not share device profiles or use this as a public relay.

## 3. Verify prerequisites

The installer expects:
- Linux and Python 3.10+
- Root
- Running systemd
- Persistent /data directory
- instabox-port CLI for automatic port publishing
- Outbound HTTPS access to GitHub releases and the Xray asset host

If the port tool is not present, consult the current InstaBox instructions for setting it up from the machine-management CLI. Do not substitute an unknown third-party port-publishing tool.

## 4. Install

    sudo python3 nexus.py install --platform instabox --publish --port 18080 --label amir-phone

Review the plan. Type exactly:

    INSTALL NEXUS PERSONAL VPN

NEXUS fetches the latest stable Xray-core release from the official GitHub API, retrieves the matching .dgst file, verifies SHA256 and only then installs the executable. It does not pipe a remote shell script into bash.

## 5. Import the phone profile

The VLESS link is written under:

    /data/nexus/clients/amir-phone.txt

If QR support is installed, a PNG is written beside it. From the authenticated InstaBox management CLI on your own computer, download the files (replace MACHINE with your actual machine name):

    instabox cp MACHINE:/data/nexus/clients/amir-phone.png .
    instabox cp MACHINE:/data/nexus/clients/amir-phone.txt .

Open the PNG on your computer and scan it with a compatible Android VLESS/Xray client, or import the text URI. If QR generation is not installed, the TXT file is still available. Treat the URI as a password: it contains a UUID that authenticates the device.

The port's HTTPS URL is public, but a client without a valid VLESS UUID cannot authenticate to the proxy.

## 6. Verify

    sudo python3 nexus.py status
    sudo python3 nexus.py verify
    sudo python3 nexus.py verify --full

- Local WebSocket PASS proves the Xray listener accepts WebSocket upgrade requests.
- Public WebSocket PASS proves the InstaBox HTTPS URL reaches the listener.
- Full VLESS PASS proves a temporary Xray client can authenticate through the public endpoint and make an outbound HTTPS request.
- None of these replaces the final test from the actual Android device.

## 7. Manage devices

    sudo python3 nexus.py add-client --label amir-tablet
    sudo python3 nexus.py list-clients
    sudo python3 nexus.py remove-client --label amir-tablet

Use labels for devices you own. Removing a client revokes its UUID in the server config and restarts the service.

## 8. Backup and update

    sudo python3 nexus.py backup
    sudo python3 nexus.py update

Backups include the Xray binary, server configuration, client registry, state and service unit. Backup contents are SHA256-manifested. Store an additional copy outside the machine for disaster recovery.

## 9. Auto-pause

InstaBox paid plans can configure the machine's idle auto-suspend setting. From the authenticated InstaBox CLI outside the guest machine, use the documented machine command if your plan permits it:

    instabox auto-suspend MACHINE 0

Replace MACHINE with the actual machine name/ID. This disables idle auto-pause only; it does not bypass maximum-runtime or plan limits. A stopped/paused machine cannot serve VPN traffic.

## 10. Remove

    sudo python3 nexus.py uninstall

This removes the service while retaining the data folder and backup. Add --unpublish to print the exact manual cleanup path. Remove the port from the InstaBox dashboard Ports tab or, from the authenticated management CLI, run `instabox port unpublish MACHINE PORT`. Add --purge-data only when you intentionally want the local NEXUS data removed; it first copies a recovery backup beside the data folder, which can later be restored with the restore command.
