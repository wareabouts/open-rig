from hashlib import sha256
from io import BytesIO
import unittest
from zipfile import ZipFile

from hosting.bridge_archive import archive, WHEEL
from hosting.prepare import WEB_FILES


class MacBridgeDistribution(unittest.TestCase):
    def test_download_is_reproducible_contains_runtime_and_no_private_data(self):
        package = archive(WEB_FILES)
        self.assertEqual(package, archive(WEB_FILES))
        with ZipFile(BytesIO(package)) as z:
            prefix = 'OpenRig Mac Bridge/'
            names = {name.removeprefix(prefix) for name in z.namelist()}
            self.assertTrue({'start_bridge.py', 'usb_bridge_server.py', 'usb_web/index.html',
                             'usb_web/wifi-client.mjs', 'usb_web/receiver.mjs', 'bridge_paths.py'} <= names)
            self.assertFalse(any(part.startswith('.') or part in ('runs', 'work', 'firmware')
                                 for name in names for part in name.split('/')))
            self.assertTrue(z.getinfo(prefix+'Start OpenRig Bridge.command').external_attr >> 16 & 0o100)
            self.assertEqual(sha256(z.read(prefix+WHEEL)).hexdigest(),
                             'c4451db6ba391ca6ca299fb3ec7bae67a5c55dde170964c7a14ceefec02f2cf0')
