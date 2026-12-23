"""Check the single-platform BuildKit fixture archive without extracting any paths."""

import hashlib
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
