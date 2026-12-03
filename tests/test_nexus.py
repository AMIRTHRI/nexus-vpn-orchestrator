import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

import nexus


class ParseOsReleaseTests(unittest.TestCase):
    def test_parses_quoted_fields(self):
        parsed = nexus.parse_os_release('ID=ubuntu\nPRETTY_NAME="Ubuntu 26.04 LTS"\nVERSION_ID="26.04"')
        self.assertEqual(parsed["ID"], "ubuntu")
        self.assertEqual(parsed["PRETTY_NAME"], "Ubuntu 26.04 LTS")
        self.assertEqual(parsed["VERSION_ID"], "26.04")

    def test_missing_file_is_unknown(self):
        self.assertEqual(nexus.parse_os_release(None), {})


class CapabilityMatrixTests(unittest.TestCase):
    def setUp(self):
        self.report = nexus.HostReport(
            os_id="ubuntu", os_name="Ubuntu", os_version="24.04",
            kernel="6.8", architecture="x86_64", python="3.12",
            init="systemd", container="Docker marker", cpu_count=2,
            memory_bytes=2 * 1024**3, disk_free_bytes=10 * 1024**3,
            tun_exists=False, tun_readable=False, tun_writable=False,
            cap_net_admin=False, cap_net_raw=False, cap_sys_admin=False,
            docker="Docker version test", systemd="systemd test",
            default_route="unknown", interfaces="unknown",
            firewall_tools=["nft"], ports={},
        )

    def test_instabox_marks_udp_dependent_protocols_unknown_or_blocked(self):
        matrix = nexus.protocol_matrix(self.report, "instabox")
        by_name = {item["option"]: item for item in matrix}
        self.assertIn("UDP", by_name["Standard WireGuard"]["status"])
        self.assertIn("UDP", by_name["Hysteria2 / TUIC"]["status"])
        self.assertIn("UDP", by_name["AmneziaWG"]["reason"])

    def test_https_candidate_is_not_claimed_verified(self):
        matrix = nexus.protocol_matrix(self.report, "https-only")
        self.assertIn("CANDIDATE", matrix[0]["status"])
        self.assertIn("TEST REQUIRED", matrix[0]["status"])

    def test_tun_mode_requires_actual_device_and_capability(self):
        matrix = nexus.protocol_matrix(self.report, "unknown")
        self.assertIn("TUN device usable=no", matrix[-1]["reason"])
        self.assertIn("CAP_NET_ADMIN=no", matrix[-1]["reason"])


class ReadOnlyCommandTests(unittest.TestCase):
    def test_command_does_not_use_shell(self):
        with patch.object(nexus.shutil, "which", return_value="/usr/bin/example"), \
             patch.object(nexus.subprocess, "run") as mocked:
            mocked.return_value.returncode = 0
            mocked.return_value.stdout = "ok"
            result = nexus.run_readonly(["example", "--version"])
        self.assertEqual(result, "ok")
        self.assertFalse(mocked.call_args.kwargs.get("shell", False))
        self.assertEqual(mocked.call_args.kwargs["stdin"], nexus.subprocess.DEVNULL)

    def test_plan_explicitly_says_no_install(self):
        report = self.report_for_plan()
        plan = nexus.make_plan(report, "3x-ui", "instabox")
        self.assertTrue(any("No package install" in row["action"] for row in plan))
        self.assertTrue(any(row["phase"] == "BLOCKED" for row in plan))


    def test_json_report_refuses_to_overwrite_existing_file(self):
        report = self.report_for_plan()
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "report.json"
            target.write_text("keep-me", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                nexus.save_json(report, str(target))
            self.assertEqual(target.read_text(encoding="utf-8"), "keep-me")

    def report_for_plan(self):
        return nexus.HostReport(
            "ubuntu", "Ubuntu", "24.04", "6.8", "x86_64", "3.12",
            "systemd", "unknown", 2, 2_000_000_000, 10_000_000_000,
            False, False, False, False, False, False, "not detected",
            "systemd", "unknown", "unknown", [], {},
        )


if __name__ == "__main__":
    unittest.main()
