import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import Mock, patch

from runner_oci import verify_image, verify_registry


def pack(files):
    target = io.BytesIO()
    with tarfile.open(fileobj=target, mode="w") as tar:
        for name, payload in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(payload)
            tar.addfile(info, io.BytesIO(payload))
    return target.getvalue()


def image(path, *, platform="amd64", payload=b"rev\n", tamper=False):
    files = {"oci-layout": b'{"imageLayoutVersion":"1.0.0"}'}

    def add(data):
        key = hashlib.sha256(data).hexdigest()
        files["blobs/sha256/" + key] = data
        return {"digest": "sha256:" + key, "size": len(data)}

    layer = add(pack({"result": payload}))
    config = add(json.dumps({"os": "linux", "architecture": platform,
                             "config": {"Labels": {"org.opencontainers.image.revision": "rev"}}}).encode())
    if tamper:
        layer["size"] += 1
    entry = add(json.dumps({"config": config, "layers": [layer]}).encode())
    files["index.json"] = json.dumps({"manifests": [entry]}).encode()
    path.write_bytes(pack(files))
    return entry["digest"]


class ImageTests(unittest.TestCase):
    def test_registry_requires_credentials_and_verifies_tag_content(self):
        payload = b'{"schemaVersion":2}'
        digest = "sha256:" + hashlib.sha256(payload).hexdigest()

        def check(anonymous=401, status=200, header=digest, body=payload):
            with patch("runner_oci.http.client.HTTPSConnection") as connect:
                first, second = Mock(), Mock()
                connect.side_effect = [first, second]
                first.getresponse.return_value.status = anonymous
                response = second.getresponse.return_value
                response.status = status
                response.getheader.return_value = header
                response.read.return_value = body
                verify_registry("disposable", digest, Mock())
                for client in (first, second):
                    client.close.assert_called_once()
                    self.assertEqual(client.request.call_args.args, ("GET", "/v2/acme/fixture/manifests/built"))
                self.assertNotIn("Authorization", first.request.call_args.kwargs["headers"])
                self.assertTrue(second.request.call_args.kwargs["headers"]["Authorization"].startswith("Basic "))

        check()
        for case in ({"anonymous": 200}, {"status": 401}, {"header": "wrong"}, {"body": b"different"}):
            with self.subTest(case=case), self.assertRaisesRegex(AssertionError, "registry|Registry"):
                check(**case)

    def test_verified_revision_and_payload(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "fixture.tar"
            digest = image(path)
            verify_image(path, digest, "rev")
            with self.assertRaisesRegex(AssertionError, "action digest"):
                verify_image(path, "sha256:" + "0" * 64, "rev")
            with self.assertRaisesRegex(AssertionError, "label"):
                verify_image(path, digest, "other")
            for error, options in (("platform", {"platform": "arm64"}), ("payload", {"payload": b"old\n"}),
                                   ("descriptor", {"tamper": True})):
                with self.subTest(error=error), self.assertRaisesRegex(AssertionError, error):
                    verify_image(path, image(path, **options), "rev")
