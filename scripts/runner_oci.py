"""Verify the single-platform BuildKit archive and the guest registry tag."""

import base64
import hashlib
import http.client
import io
import json
import tarfile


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


def verify_registry(password, digest, context):
    # Read the tag back independently of Buildx. An open registry or a tag
    # that references any image other than the OCI export fails this job.
    auth = base64.b64encode(f"fixture:{password}".encode()).decode()
    for authorized in (False, True):
        headers = {"Accept": "application/vnd.oci.image.manifest.v1+json"}
        if authorized:
            headers["Authorization"] = "Basic " + auth
        client = http.client.HTTPSConnection("127.0.0.1", 5001, timeout=30, context=context)
        try:
            client.request("GET", "/v2/acme/fixture/manifests/built", headers=headers)
            response = client.getresponse()
            if not authorized:
                if response.status != 401:
                    raise AssertionError("Registry did not require authentication")
            elif (response.status != 200 or response.getheader("Docker-Content-Digest") != digest
                  or "sha256:" + hashlib.sha256(response.read()).hexdigest() != digest):
                raise AssertionError("The authenticated registry tag differs from the OCI export")
        finally:
            client.close()
