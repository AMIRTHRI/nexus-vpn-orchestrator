"""Curated panel catalog with conservative host requirements."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Panel:
    key: str
    name: str
    engine: str
    supported_os: tuple[str, ...]
    min_ram_mib: int
    min_disk_mib: int
    docker_required: bool
    personal_use_note: str
    official_url: str


PANELS = {
    "hiddify": Panel(
        "hiddify", "Hiddify Manager", "Xray + sing-box",
        ("ubuntu",), 1024, 10240, False,
        "Review upstream terms and its supported Ubuntu versions before deployment.",
        "https://github.com/hiddify/Hiddify-Manager",
    ),
    "3x-ui": Panel(
        "3x-ui", "3X-UI", "Xray-core",
        ("debian", "ubuntu", "centos", "fedora", "alpine", "arch"),
        512, 2048, False,
        "Upstream README states personal use only and says not to use in production.",
        "https://github.com/MHSanaei/3x-ui",
    ),
    "marzban": Panel(
        "marzban", "Marzban", "Xray-core",
        ("debian", "ubuntu"), 1024, 4096, True,
        "Check the current upstream install guide and node requirements.",
        "https://github.com/Gozargah/Marzban",
    ),
    "remnawave": Panel(
        "remnawave", "Remnawave", "Xray-core node",
        ("debian", "ubuntu"), 2048, 20480, True,
        "Panel and node are separate services; verify Docker and network access.",
        "https://github.com/remnawave/panel",
    ),
    "s-ui": Panel(
        "s-ui", "S-UI", "sing-box",
        ("debian", "ubuntu", "alpine"), 512, 2048, False,
        "Verify current upstream release compatibility before installation.",
        "https://github.com/alireza0/s-ui",
    ),
}


def assess_panel(key: str, os_id: str, ram_mib: int | None,
                 disk_free_mib: int | None, docker_available: bool,
                 instabox: bool = False) -> list[str]:
    panel = PANELS[key]
    warnings = []
    if os_id.lower() not in panel.supported_os:
        warnings.append(f"OS {os_id!r} is not in the curated supported list for {panel.name}.")
    if ram_mib is None or ram_mib < panel.min_ram_mib:
        warnings.append(f"RAM requirement is not confirmed (minimum reference: {panel.min_ram_mib} MiB).")
    if disk_free_mib is None or disk_free_mib < panel.min_disk_mib:
        warnings.append(f"Free disk requirement is not confirmed (minimum reference: {panel.min_disk_mib} MiB).")
    if panel.docker_required and not docker_available:
        warnings.append("Docker is required by this deployment profile but was not detected.")
    if instabox:
        warnings.append(
            "InstaBox public ports are HTTPS web publishing, not raw UDP forwarding. "
            "Do not expect WireGuard/Hysteria2/TUIC to be reachable through that URL."
        )
        if key == "hiddify":
            warnings.append(
                "Current InstaBox machines are documented as Debian 13 by default; "
                "Hiddify's official guide lists Ubuntu 22.04/24.04/26.04. OS mismatch."
            )
    warnings.append(panel.personal_use_note)
    warnings.append("NEXUS does not execute third-party panel installers in this release.")
    return warnings
