"""Verify the BuildKit OCI and Docker archives and the guest registry tag."""

import base64
from contextlib import closing
import gzip
import hashlib
import io
import json
import ssl
import tarfile
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, HTTPSHandler, ProxyHandler, Request, build_opener


def read_member(archive, name):
    item = archive.getmember(name)
    if not item.isfile():
        raise AssertionError("Expected a regular file in the OCI fixture")
    with archive.extractfile(item) as stream:
        return stream.read()


def blob(archive, descriptor):
    digest = descriptor["digest"]
    data = read_member(archive, "blobs/sha256/" + digest.removeprefix("sha256:"))
    if len(data) != descriptor["size"] or "sha256:" + hashlib.sha256(data).hexdigest() != digest:
        raise AssertionError("OCI descriptor does not match its blob")
    return data


def verify_image(path, digest, revision):
    with tarfile.open(path, "r:") as archive:
        if json.loads(read_member(archive, "oci-layout"))["imageLayoutVersion"] != "1.0.0":
            raise AssertionError("Unexpected OCI image layout")
        entry, = json.loads(read_member(archive, "index.json"))["manifests"]
        if entry["digest"] != digest:
            raise AssertionError("Build action digest does not identify the exported image")
        manifest = json.loads(blob(archive, entry))
        config = json.loads(blob(archive, manifest["config"]))
        if (config["os"], config["architecture"]) != ("linux", "amd64"):
            raise AssertionError("Wrong image platform")
        if config["config"]["Labels"]["org.opencontainers.image.revision"] != revision:
            raise AssertionError("Build argument did not reach the image label")
        layer, = manifest["layers"]
        with tarfile.open(fileobj=io.BytesIO(blob(archive, layer)), mode="r:*") as contents:
            if read_member(contents, "result") != (revision + "\n").encode():
                raise AssertionError("Wrong image layer payload")


def verify_cli_image(path, metadata_path, revision):
    """Check Buildx metadata against what a consumer of the Docker archive reads."""
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    with tarfile.open(path, "r:") as archive:
        image, = json.loads(read_member(archive, "manifest.json"))
        tags = {"127.0.0.1:5001/acme/fixture:cli", "127.0.0.1:5001/acme/fixture:secondary"}
        if len(image["RepoTags"]) != len(tags) or set(image["RepoTags"]) != tags:
            raise AssertionError("CLI tag list did not reach the Docker archive")
        raw_config = read_member(archive, image["Config"])
        if metadata["containerimage.config.digest"] != "sha256:" + hashlib.sha256(raw_config).hexdigest():
            raise AssertionError("CLI metadata identifies a different Docker image")
        config = json.loads(raw_config)
        if (config["os"], config["architecture"]) != ("linux", "amd64"):
            raise AssertionError("Wrong CLI image platform")
        expected = {"example.origin": "Commons CLI", "example.stage": "verified",
                    "org.opencontainers.image.revision": revision}
        if not expected.items() <= config["config"]["Labels"].items():
            raise AssertionError("CLI labels or build arguments were lost")
        layer, = image["Layers"]
        payload = read_member(archive, layer)
        if payload.startswith(b"\x1f\x8b"):
            payload = gzip.decompress(payload)
        if config["rootfs"]["diff_ids"] != ["sha256:" + hashlib.sha256(payload).hexdigest()]:
            raise AssertionError("CLI Docker layer differs from the image configuration")
        with tarfile.open(fileobj=io.BytesIO(payload), mode="r:") as contents:
            if read_member(contents, "result") != (revision + "\n").encode():
                raise AssertionError("Wrong CLI image payload")


def fixture_tls(ca):
    context = ssl.create_default_context(cafile=ca)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return context


class RejectRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Neither the tag lookup nor its credentials may leave the guest registry.
        return None


def verify_registry(password, digest, ca):
    # Read the tag back independently of Buildx. An open registry or a tag
    # that references any image other than the OCI export fails this job.
    auth = base64.b64encode(f"fixture:{password}".encode()).decode()
    opener = build_opener(ProxyHandler({}), RejectRedirect(), HTTPSHandler(context=fixture_tls(ca)))
    for authorized in (False, True):
        headers = {"Accept": "application/vnd.oci.image.manifest.v1+json"}
        if authorized:
            headers["Authorization"] = "Basic " + auth
        request = Request("https://127.0.0.1:5001/v2/acme/fixture/manifests/built", headers=headers)
        try:
            reply = opener.open(request, timeout=30)
        except HTTPError as error:
            reply = error
        with closing(reply) as response:
            if not authorized:
                if response.status != 401:
                    raise AssertionError("Registry did not require authentication")
            elif (response.status != 200 or response.headers.get("Docker-Content-Digest") != digest
                  or "sha256:" + hashlib.sha256(response.read()).hexdigest() != digest):
                raise AssertionError("The authenticated registry tag differs from the OCI export")
