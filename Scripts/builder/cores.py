"""Pin official PassWall binaries when planning the 7DR7299 MTK image."""
import json
import os
import re
import struct

from .common import ROOT
from .sources import request


REPOS = {"sing-box": "SagerNet/sing-box", "xray-core": "XTLS/Xray-core"}
# The 24.10 feed groups these optional outputs with the full core recipes.
OPTIONAL = {"sing-box": "sing-box-tiny", "xray-core": "xray-example"}


def latest_cores():
    result = {}
    for package, repo in REPOS.items():
        release = json.loads(request(f"https://api.github.com/repos/{repo}/releases/latest"))
        tag = release["tag_name"]
        if (release["draft"] or release["prerelease"] or not release.get("published_at")
                or not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag)):
            raise ValueError(f"Expected a stable {repo} release, got {tag}")
        version = tag[1:]
        filename = (f"sing-box-{version}-linux-arm64-musl.tar.gz"
                    if package == "sing-box" else "Xray-linux-arm64-v8a.zip")
        assets = [a for a in release["assets"] if a["name"] == filename and a["state"] == "uploaded"]
        if len(assets) != 1 or not re.fullmatch(r"sha256:[a-f0-9]{64}", assets[0].get("digest") or ""):
            raise ValueError(f"Missing stable ARM64 package or SHA256 for {repo} {tag}")
        asset = assets[0]
        result[package] = dict(repository=repo, tag=tag, version=version, asset=filename,
                               asset_id=int(asset["id"]), sha256=asset["digest"][7:])
        print(f"Locked {package} {tag} ({filename})")
    return result


def recipe(package, info):
    sing = package == "sing-box"
    binary = "sing-box" if sing else "xray"
    extension = ".tar.gz" if sing else ".zip"
    unpack = ("tar -xzf $(DL_DIR)/$(PKG_SOURCE) -C $(PKG_BUILD_DIR) --strip-components=1"
              if sing else "unzip -o $(DL_DIR)/$(PKG_SOURCE) xray LICENSE -d $(PKG_BUILD_DIR)")
    template = (ROOT / "Scripts/Makefiles/passwall-arm64.mk").read_text()
    return template.format(package=package, binary=binary, **info, unpack=unpack,
                           extension=extension, license="GPL-3.0-or-later" if sing else "MPL-2.0",
                           extra=" +kmod-inet-diag +kmod-netlink-diag +kmod-tun" if sing else "")


def check_binary(path):
    if not path.is_file() or path.is_symlink() or not os.access(path, os.X_OK):
        raise ValueError(f"Missing executable {path}")
    with path.open("rb") as stream:
        header = stream.read(64)
        if (len(header) != 64 or header[:6] != b"\x7fELF\x02\x01"
                or struct.unpack_from("<H", header, 18)[0] != 183):
            raise ValueError(f"Expected an ARM64 ELF executable: {path}")
        offset, = struct.unpack_from("<Q", header, 32)
        size, count = struct.unpack_from("<HH", header, 54)
        if size != 56 or not 0 < count < 256:
            raise ValueError(f"Invalid ELF program headers: {path}")
        for i in range(count):
            stream.seek(offset + size * i)
            entry = stream.read(size)
            if len(entry) != size:
                raise ValueError(f"Incomplete ELF: {path}")
            if struct.unpack_from("<I", entry)[0] == 3:  # PT_INTERP
                stream.seek(struct.unpack_from("<Q", entry, 8)[0])
                if stream.read(64).split(b"\0")[0] != b"/lib/ld-musl-aarch64.so.1":
                    raise ValueError(f"Incompatible dynamic loader in {path}")


def verify_cores(tree, manifest, cores):
    root, = (tree / "build_dir").glob("target-*/root-mediatek")
    packages = dict(line.split(" - ", 1) for line in manifest.read_text().splitlines() if " - " in line)
    for package in REPOS:
        version = cores[package]["version"]
        if packages.get(package) != version + "-r1":
            raise ValueError(f"Expected {package} {version}-r1 in manifest")
        check_binary(root / "usr/bin" / ("xray" if package == "xray-core" else package))
