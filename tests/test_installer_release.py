import hashlib
import json
import unittest

from hosting.prepare import ROOT, verified_release


class InstallerRelease(unittest.TestCase):
    def setUp(self):
        self.image = (ROOT / 'firmware/application.bin').read_bytes()
        self.pin = json.loads((ROOT / 'firmware/release.json').read_text())
        self.source = (ROOT.parent / 'firmware/base_remote/base_remote.ino').read_text()

    def test_release_matches_firmware_and_browser_readback(self):
        release = verified_release(self.image, self.pin, self.source)
        self.assertEqual(release, dict(**self.pin, size=len(self.image),
                                      md5=hashlib.md5(self.image).hexdigest()))

    def test_source_bump_blocks_old_release(self):
        with self.assertRaisesRegex(ValueError, 'source'):
            verified_release(self.image, self.pin, self.source.replace(self.pin['build'], 'combined-rc-v999999'))

    def test_changed_bytes_block_deploy(self):
        with self.assertRaisesRegex(ValueError, 'digest'):
            verified_release(self.image[:-1], self.pin, self.source)

    def test_relabeling_an_old_image_cannot_promote_it(self):
        newer = 'combined-rc-v999999'
        with self.assertRaisesRegex(ValueError, 'binary'):
            verified_release(self.image, dict(self.pin, build=newer), self.source.replace(self.pin['build'], newer))
