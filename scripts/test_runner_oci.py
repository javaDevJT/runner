from email.message import Message
import gzip
import hashlib
import io
import json
from pathlib import Path
import ssl
import tarfile
import tempfile
import unittest
from unittest.mock import patch
from urllib.response import addinfourl

from runner_oci import fixture_tls, verify_cli_image, verify_image, verify_registry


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
    def test_cli_archive_matches_its_metadata_and_build_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory) / "cli.tar"
            meta = Path(directory) / "image.json"
            layer = pack({"result": b"rev\n"})
            labels = {"example.origin": "Commons CLI", "example.stage": "verified",
                      "org.opencontainers.image.revision": "rev"}
            tags = ["127.0.0.1:5001/acme/fixture:cli", "127.0.0.1:5001/acme/fixture:secondary"]

            def write(*, compress=False, corrupt=False, payload=layer, valid_tags=tags, platform="amd64"):
                digest = "sha256:" + hashlib.sha256(payload).hexdigest()
                config = json.dumps({"os": "linux", "architecture": platform, "config": {"Labels": labels},
                                     "rootfs": {"diff_ids": [digest]}}).encode()
                meta.write_text(json.dumps({"containerimage.config.digest": "sha256:" + hashlib.sha256(config).hexdigest()}))
                manifest = [{"RepoTags": valid_tags, "Config": "config", "Layers": ["layer"]}]
                data = payload + b"x" if corrupt else payload
                dest.write_bytes(pack({"manifest.json": json.dumps(manifest).encode(), "config": config,
                                       "layer": gzip.compress(data) if compress else data}))

            for compression in (False, True):
                write(compress=compression)
                verify_cli_image(dest, meta, "rev")
            for change in ({"corrupt": True}, {"valid_tags": tags[:1]}, {"valid_tags": tags * 2},
                           {"platform": "arm64"}, {"payload": pack({"result": b"other\n"})}):
                write(**change)
                with self.assertRaises(AssertionError):
                    verify_cli_image(dest, meta, "rev")
            write()
            with self.assertRaises(AssertionError):
                verify_cli_image(dest, meta, "stale")
            meta.write_text('{"containerimage.config.digest":"unrelated"}')
            with self.assertRaises(AssertionError):
                verify_cli_image(dest, meta, "rev")

    def test_fixture_tls_checks_the_peer_and_requires_modern_tls(self):
        context = fixture_tls(None)
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertEqual(context.minimum_version, ssl.TLSVersion.TLSv1_2)

    def test_registry_requires_credentials_and_verifies_tag_content(self):
        payload = b'{"schemaVersion":2}'
        digest = "sha256:" + hashlib.sha256(payload).hexdigest()
        target = "https://127.0.0.1:5001/v2/acme/fixture/manifests/built"

        def check(anonymous=401, status=200, header=digest, body=payload):
            requests = []
            responses = []

            def send(request):
                self.assertEqual(request.full_url, target)
                self.assertEqual(request.get_method(), "GET")
                self.assertEqual(request.timeout, 30)
                self.assertFalse(request.has_proxy())
                self.assertLess(len(requests), 2)
                headers = Message()
                headers["Docker-Content-Digest"] = header
                headers["Location"] = "https://elsewhere.invalid/manifest"
                reply = addinfourl(io.BytesIO(body), headers, target, status if requests else anonymous)
                reply.msg = "fixture"
                requests.append(request)
                responses.append(reply)
                return reply

            with patch("runner_oci.HTTPSHandler.https_open", side_effect=send):
                try:
                    verify_registry("disposable", digest, None)
                finally:
                    self.assertTrue(all(response.closed for response in responses))
            self.assertIsNone(requests[0].get_header("Authorization"))
            self.assertTrue(requests[1].get_header("Authorization").startswith("Basic "))

        check()
        for case in ({"anonymous": 200}, {"anonymous": 302}, {"status": 307}, {"status": 401},
                     {"header": "wrong"}, {"body": b"different"}):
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
