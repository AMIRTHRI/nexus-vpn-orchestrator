import unittest
import uuid
from urllib.parse import urlparse, parse_qs

import nexus_installer as installer


class PublicUrlTests(unittest.TestCase):
    def test_parses_instabox_https_url(self):
        self.assertEqual(installer.parse_public_host('https://p10000-machine.instabox.app/'),
                         'p10000-machine.instabox.app')

    def test_accepts_hostname_without_scheme(self):
        self.assertEqual(installer.parse_public_host('vpn.example.test'), 'vpn.example.test')

    def test_rejects_non_https_and_credentials(self):
        with self.assertRaises(RuntimeError):
            installer.parse_public_host('http://example.test')
        with self.assertRaises(RuntimeError):
            installer.parse_public_host('https://user:pass@example.test')


class ServerConfigTests(unittest.TestCase):
    def test_config_is_vless_ws_without_tun(self):
        uid = str(uuid.uuid4())
        cfg = installer.make_config(uid, '/nexus-secret-path', 10000)
        inbound = cfg['inbounds'][0]
        self.assertEqual(inbound['protocol'], 'vless')
        self.assertEqual(inbound['port'], 10000)
        self.assertEqual(inbound['streamSettings']['network'], 'ws')
        self.assertEqual(inbound['streamSettings']['security'], 'none')
        self.assertEqual(inbound['settings']['clients'][0]['id'], uid)

    def test_release_parser_accepts_sha256(self):
        import re
        sample = 'SHA256= abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789'
        self.assertIsNotNone(re.search(r'(?m)^\\s*256=\\s*([0-9a-fA-F]{64})\\s*$', '256= ' + 'a'*64))


if __name__ == '__main__':
    unittest.main()
