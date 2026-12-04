import json
import tempfile
import unittest
import uuid
from pathlib import Path

from nexus_core import atomic_write_private
from nexus_adapters.catalog import assess_panel
from nexus_adapters.xray_ws import generate_config, generate_client_uri


class XrayConfigTests(unittest.TestCase):
    def test_generated_config_is_vless_ws(self):
        uid = str(uuid.uuid4())
        config = generate_config(uid, 10000, "/nexus-path-123")
        inbound = config["inbounds"][0]
        self.assertEqual(inbound["protocol"], "vless")
        self.assertEqual(inbound["streamSettings"]["network"], "ws")
        self.assertEqual(inbound["streamSettings"]["wsSettings"]["path"], "/nexus-path-123")
        self.assertEqual(inbound["settings"]["clients"][0]["id"], uid)

    def test_invalid_port_and_path_rejected(self):
        uid = str(uuid.uuid4())
        with self.assertRaises(ValueError):
            generate_config(uid, 80, "/nexus-path-123")
        with self.assertRaises(ValueError):
            generate_config(uid, 10000, "bad-path")

    def test_client_uri_contains_tls_ws_parameters(self):
        uid = str(uuid.uuid4())
        uri = generate_client_uri(uid, "proxy.example.test", 443, "/nexus-path-123")
        self.assertTrue(uri.startswith(f"vless://{uid}@proxy.example.test:443?"))
        self.assertIn("security=tls", uri)
        self.assertIn("type=ws", uri)


class PrivateFileTests(unittest.TestCase):
    def test_create_private_file_and_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "secret.json"
            atomic_write_private(path, '{"safe": true}')
            self.assertEqual(path.read_text(), '{"safe": true}')
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(FileExistsError):
                atomic_write_private(path, '{"safe": false}')
            self.assertEqual(json.loads(path.read_text()), {"safe": True})


class PanelAssessmentTests(unittest.TestCase):
    def test_default_debian_insta_hiddify_warns_about_os_mismatch(self):
        warnings = assess_panel("hiddify", "debian", 8192, 20480, True, instabox=True)
        self.assertTrue(any("OS 'debian'" in warning for warning in warnings))
        self.assertTrue(any("Debian 13" in warning for warning in warnings))


if __name__ == "__main__":
    unittest.main()
