import socket
import threading
import unittest
from unittest.mock import patch
from pathlib import Path
import tempfile

import nexus


def sample_report():
    return nexus.HostReport(
        os_id="debian", os_name="Debian GNU/Linux 13", os_version="13",
        kernel="6.12", architecture="x86_64", python="3.13",
        init="systemd", container="unknown", cpu_count=4,
        memory_bytes=8 * 1024**3, disk_free_bytes=20 * 1024**3,
        tun_exists=False, tun_readable=False, tun_writable=False,
        cap_net_admin=False, cap_net_raw=False, cap_sys_admin=False,
        docker="Docker version test", systemd="systemd test",
        default_route="unknown", interfaces="unknown",
        firewall_tools=["nft"], ports={},
    )


class ParseAndValidationTests(unittest.TestCase):
    def test_parses_os_release(self):
        parsed = nexus.parse_os_release(
            'ID=debian\nPRETTY_NAME="Debian GNU/Linux 13"\nVERSION_ID="13"'
        )
        self.assertEqual(parsed["ID"], "debian")
        self.assertEqual(parsed["PRETTY_NAME"], "Debian GNU/Linux 13")

    def test_missing_os_release(self):
        self.assertEqual(nexus.parse_os_release(None), {})

    def test_normalizes_instabox_url(self):
        self.assertEqual(
            nexus.normalize_host("https://18080-machineid.instabox.tech/"),
            "18080-machineid.instabox.tech",
        )

    def test_rejects_credential_bearing_endpoint(self):
        with self.assertRaises(nexus.NexusError):
            nexus.normalize_host("https://user:secret@example.com")

    def test_rejects_non_default_https_port(self):
        with self.assertRaises(nexus.NexusError):
            nexus.normalize_host("https://example.com:8443")

    def test_rejects_endpoint_path(self):
        with self.assertRaises(nexus.NexusError):
            nexus.normalize_host("https://example.com/private/path")

    def test_rejects_invalid_client_label(self):
        with self.assertRaises(nexus.NexusError):
            nexus.validate_label("   ")

    def test_sanitizes_client_label(self):
        self.assertEqual(nexus.validate_label("Amir phone 2"), "Amir-phone-2")


class CompatibilityTests(unittest.TestCase):
    def test_instabox_explains_udp_limitation(self):
        matrix = nexus.protocol_matrix(sample_report(), "instabox")
        rows = {row["option"]: row for row in matrix}
        self.assertIn("UDP", rows["Standard WireGuard"]["status"])
        self.assertIn("UDP", rows["Hysteria2 / TUIC"]["status"])
        self.assertIn("UDP", rows["AmneziaWG"]["status"])
        self.assertIn("WebSocket", rows["VLESS / Xray over WebSocket + HTTPS"]["option"])

    def test_tun_mode_requires_device_and_capability(self):
        matrix = nexus.protocol_matrix(sample_report(), "unknown")
        self.assertIn("TUN device usable=no", matrix[-1]["reason"])
        self.assertIn("CAP_NET_ADMIN=no", matrix[-1]["reason"])


class XrayConfigurationTests(unittest.TestCase):
    def test_generates_authenticated_vless_websocket_inbound(self):
        client_id = "a8d4edaa-9ca3-48d2-8c77-5043434a3abc"
        client = {"uuid": client_id, "label": "amir-phone"}
        config = nexus.xray_server_config(18080, "/nexus/random", [client], Path("/data/nexus"))
        inbound = config["inbounds"][0]
        self.assertEqual(inbound["protocol"], "vless")
        self.assertEqual(inbound["port"], 18080)
        self.assertEqual(inbound["settings"]["clients"][0]["id"], client_id)
        self.assertEqual(inbound["settings"]["decryption"], "none")
        self.assertEqual(inbound["streamSettings"]["network"], "ws")
        self.assertEqual(inbound["streamSettings"]["wsSettings"]["path"], "/nexus/random")
        self.assertFalse(inbound["sniffing"]["enabled"])
        self.assertEqual(config["outbounds"][0]["protocol"], "freedom")
        self.assertEqual(config["log"], {"loglevel": "warning"})

    def test_vless_uri_has_tls_ws_and_path(self):
        uri = nexus.make_vless_uri(
            "18080-abc.instabox.tech", "/nexus/unique-path",
            "a8d4edaa-9ca3-48d2-8c77-5043434a3abc", "amir-phone"
        )
        self.assertTrue(uri.startswith("vless://a8d4edaa-"))
        self.assertIn("@18080-abc.instabox.tech:443?", uri)
        self.assertIn("security=tls", uri)
        self.assertIn("type=ws", uri)
        self.assertIn("path=%2Fnexus%2Funique-path", uri)

    def test_systemd_unit_uses_unprivileged_user_and_hardening(self):
        unit = nexus.systemd_unit(Path("/data/nexus"))
        self.assertIn("User=nexus", unit)
        self.assertIn("NoNewPrivileges=true", unit)
        self.assertIn("ProtectSystem=strict", unit)
        self.assertIn("Restart=on-failure", unit)


class ReleaseAndSafetyTests(unittest.TestCase):
    def test_architecture_mapping(self):
        with patch.object(nexus.platform, "machine", return_value="x86_64"):
            self.assertEqual(nexus.xray_asset_name(), "Xray-linux-64.zip")
        with patch.object(nexus.platform, "machine", return_value="aarch64"):
            self.assertEqual(nexus.xray_asset_name(), "Xray-linux-arm64-v8a.zip")

    def test_unsupported_architecture_fails_closed(self):
        with patch.object(nexus.platform, "machine", return_value="mips"):
            with self.assertRaises(nexus.NexusError):
                nexus.xray_asset_name()

    def test_parses_official_xray_dgst_sha256_line(self):
        digest = b"1=abcd\n256=" + (b"a" * 64) + b"\n"
        self.assertEqual(nexus.parse_sha256_digest(digest), "a" * 64)

    def test_rejects_malformed_xray_dgst(self):
        with self.assertRaises(nexus.NexusError):
            nexus.parse_sha256_digest(b"sha256: deadbeef")

    def test_command_never_uses_shell(self):
        with patch.object(nexus.shutil, "which", return_value="/usr/bin/example"), \
             patch.object(nexus.subprocess, "run") as mocked:
            mocked.return_value.returncode = 0
            mocked.return_value.stdout = "ok"
            result = nexus.run_readonly(["example", "--version"])
        self.assertEqual(result, "ok")
        self.assertFalse(mocked.call_args.kwargs.get("shell", False))
        self.assertEqual(mocked.call_args.kwargs["stdin"], nexus.subprocess.DEVNULL)

    def test_dry_run_contains_no_mutating_execution(self):
        rows = nexus.install_plan("instabox", 18080, None, True, Path("/data/nexus"))
        self.assertTrue(any("PUBLIC InstaBox HTTPS port" in row for row in rows))
        self.assertTrue(any("no inbound UDP" in row for row in rows))
        self.assertTrue(any("SHA256" in row for row in rows))

    def test_cli_exposes_full_lifecycle_commands(self):
        parser = nexus.build_parser()
        for command in ("install", "status", "logs", "verify", "add-client",
                        "remove-client", "list-clients", "backup", "restore",
                        "update", "uninstall", "tune", "panel-list"):
            with self.subTest(command=command):
                extra = ["--label", "tablet"] if command in {"add-client", "remove-client"} else []
                if command == "restore":
                    extra = ["--backup", "/tmp/nexus-backup"]
                args = parser.parse_args([command] + extra)
                self.assertEqual(args.command, command)


class LocalPortTests(unittest.TestCase):
    def test_detects_ipv6_tcp_listener(self):
        tcp4 = "  sl local_address rem_address st\n"
        tcp6 = "  sl local_address rem_address st\n   0: 00000000000000000000000000000000:1F90 00000000000000000000000000000000:0000 0A"
        def fake_read(path):
            if path == "/proc/net/tcp":
                return tcp4
            if path == "/proc/net/tcp6":
                return tcp6
            return None
        with patch.object(nexus, "read_file", side_effect=fake_read):
            self.assertEqual(nexus.local_port_state(8080, "tcp"), "LISTEN")

    def test_unknown_if_proc_socket_tables_are_unavailable(self):
        with patch.object(nexus, "read_file", return_value=None):
            self.assertEqual(nexus.local_port_state(8080, "tcp"), "unknown")


class SocketTests(unittest.TestCase):
    def test_recv_exact_handles_fragmented_stream(self):
        receiver, sender = socket.socketpair()
        try:
            def send_fragments():
                for part in (b"\x05", b"\x00", b"OK"):
                    sender.sendall(part)
            worker = threading.Thread(target=send_fragments)
            worker.start()
            self.assertEqual(nexus.recv_exact(receiver, 4), b"\x05\x00OK")
            worker.join(timeout=2)
            self.assertFalse(worker.is_alive())
        finally:
            receiver.close()
            sender.close()

    def test_recv_exact_reports_premature_close(self):
        receiver, sender = socket.socketpair()
        sender.close()
        try:
            with self.assertRaises(nexus.NexusError):
                nexus.recv_exact(receiver, 1)
        finally:
            receiver.close()


class TcpTuningTests(unittest.TestCase):
    def test_detects_bbr_from_kernel_available_list(self):
        values = {
            "net.ipv4.tcp_available_congestion_control": "reno cubic bbr",
            "net.ipv4.tcp_congestion_control": "cubic",
            "net.core.default_qdisc": "fq_codel",
        }
        with patch.object(nexus, "get_sysctl_value", side_effect=lambda key: values.get(key)):
            report = nexus.tuning_report()
        self.assertEqual(report["bbr_available"], "yes")
        self.assertEqual(report["current_congestion_control"], "cubic")
        self.assertEqual(report["default_qdisc"], "fq_codel")

    def test_unknown_kernel_support_is_not_claimed(self):
        with patch.object(nexus, "get_sysctl_value", return_value=None):
            report = nexus.tuning_report()
        self.assertEqual(report["bbr_available"], "unknown")


class FileSafetyTests(unittest.TestCase):
    def test_atomic_write_uses_requested_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "secret.txt"
            nexus.atomic_write(target, "secret", 0o600)
            self.assertEqual(target.read_text(), "secret")
            self.assertEqual(target.stat().st_mode & 0o777, 0o600)

    def test_json_export_never_overwrites(self):
        report = sample_report()
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "report.json"
            target.write_text("preserve", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                nexus.save_json_report(report, str(target))
            self.assertEqual(target.read_text(encoding="utf-8"), "preserve")

    def test_backup_path_builder_isolated(self):
        p = nexus.paths(Path("/data/nexus"))
        self.assertEqual(p["binary"], Path("/data/nexus/bin/xray"))
        self.assertEqual(p["registry"], Path("/data/nexus/conf/clients.json"))


if __name__ == "__main__":
    unittest.main()
