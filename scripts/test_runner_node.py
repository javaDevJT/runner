import unittest

from update_runner_node import MODULE, ROOT, checksums, latest, update


class NodeUpdateTests(unittest.TestCase):
    def setUp(self):
        self.source = (ROOT / MODULE).read_text()
        self.version = "24.9999.0"
        self.digests = {"linux": "a" * 64, "alpine": "b" * 64}

    def test_matching_pair_and_repeat(self):
        result = update(self.source, self.version, self.digests)
        self.assertEqual(result.count(f"v{self.version}"), 5)
        self.assertIn(self.digests["linux"], result)
        self.assertIn(self.digests["alpine"], result)
        self.assertEqual(update(result, self.version, self.digests), result)
        self.assertEqual(self.source.split("new_local_repository", 1)[1], result.split("new_local_repository", 1)[1])

    def test_reject_drift_and_republished_assets(self):
        result = update(self.source, self.version, self.digests)
        with self.assertRaises(ValueError):
            update(result.replace(self.version, "24.0.0", 1), self.version, self.digests)
        with self.assertRaises(ValueError):
            update(result, "24.0.0", self.digests)
        with self.assertRaises(ValueError):
            update(result, self.version, {**self.digests, "linux": "d" * 64})

    def test_publisher_metadata(self):
        index = [{"version": version, "files": ["linux-x64"]} for version in ("v26.1.0", "v24.2.0", "v24.10.0")]
        self.assertEqual(latest(index), "24.10.0")
        sums = self.digests["linux"] + "  node-v24.10.0-linux-x64.tar.xz\n"
        asset = {"digest": "sha256:" + self.digests["alpine"], "name": "node-v24.10.0-alpine-x64.tar.gz"}
        release = {"assets": [asset], "tag_name": "v24.10.0", "draft": False, "prerelease": False}
        self.assertEqual(checksums("24.10.0", sums, release), self.digests)
        with self.assertRaises(ValueError):
            checksums("24.10.0", sums * 2, release)
        with self.assertRaises(ValueError):
            checksums("24.10.0", sums, {**release, "assets": []})
