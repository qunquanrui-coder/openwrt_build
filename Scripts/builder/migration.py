"""Install a dormant first-boot service; ship the offline USB installer separately."""
import json
import re
import shutil
import subprocess

from .common import ROOT, file_hash
from .sources import request

FILES = ROOT / "Scripts/migration"
IPK = "luci-app-openclash_0.48.002_all.ipk"
DIGEST = "f3f0d0514553aea8d542c62dc52ac26d1f79dbda24204280f1cb8ea7fff71e9e"
URL = "https://github.com/vernesong/OpenClash/releases/download/v0.48.002/" + IPK
SCRIPTS = {"etc/init.d/mtk-migrate": "mtk-migrate.init", "usr/libexec/mtk-migrate": "mtk-migrate"}


MARKER = "7299-hwifi-6.6.159-usb-v1"
SYS = "package/base-files/files/sbin/sysupgrade"
PLATFORM = "target/linux/mediatek/filogic_hwifi_a73/base-files/lib/upgrade/platform.sh"


def render(name):
    text = (FILES / name).read_text()
    for part in ("storage", "checks", "archive"):
        text = replace_one(text, "# @" + part + "@", (FILES / (part + ".inc")).read_text().rstrip())
    return text.replace("@IPK_SHA@", DIGEST).replace("@MARKER@", MARKER)


def replace_one(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Unexpected source for USB upgrade: " + old)
    return text.replace(old, new)


def patch_sysupgrade(text):
    anchor = 'if [ -n "$CONF_IMAGE" ]; then'
    if text.index("/usr/libexec/validate_firmware_image") > text.index(anchor) or "mtk-web" in text:
        raise ValueError("Unexpected sysupgrade validation order")
    return replace_one(text, anchor, (FILES / "web-hook.inc").read_text() + "\n" + anchor)


def patch_platform(text):
    unload = "rmmod xhci-mtk-hcd 2>/dev/null || true"
    return replace_one(text, unload, "grep -q ' /overlay ext4 ' /proc/mounts || " + unload)


def patch_snapshot(text):
    start = text.index("function read_switch_links(")
    end = text.index("function is_physical_wired_dev(", start)
    if " show 2>/dev/null" not in text[start:end] or text[start:end].count("function ") != 1:
        raise ValueError("Review upstream MaoFan port reporting")
    return text[:start] + (FILES / "links.uc").read_text() + "\n" + text[end:]


def stage_web(tree):
    for path, patch in [(tree / SYS, patch_sysupgrade), (tree / PLATFORM, patch_platform)]:
        path.write_text(patch(path.read_text()))
    meta = tree / "include/image-commands.mk"
    key = '"metadata_version": "1.1"'
    meta.write_text(replace_one(meta.read_text(), key, f'"mtk_usb": "{MARKER}", ' + key))
    snapshots = [p for p in (tree / "package").rglob("snapshot.uc")
                 if p.as_posix().endswith("/usr/share/maofan/snapshot.uc")]
    snapshot, = snapshots
    snapshot.write_text(patch_snapshot(snapshot.read_text()))


def verify_snapshot(snapshot):
    expected = (FILES / "links.uc").read_text().strip()
    if snapshot.count(expected) != 1 or re.search(r"swconfig[^\n]*\bshow\b", snapshot):
        raise ValueError("Missing MaoFan port fix or unsafe switch dump")


def verify_payload(root, image):
    # Same reserve as storage.inc on the target device. Device preflight checks live UBI.
    if image.stat().st_size > 930 * 126976 - 16 * 1024**2:
        raise ValueError("Insufficient internal reserve for USB migration")
    data = image.read_bytes()
    offset, = [i for i in range(0, len(data), 4096) if data.startswith(b"hsqs", i)]
    flash = "www/luci-static/resources/view/system/flash.js"
    for path in [*SCRIPTS, "usr/libexec/mtk-web", "sbin/sysupgrade", "lib/upgrade/platform.sh",
                 "usr/share/maofan/snapshot.uc", "lib/modules/6.6.159/pce.ko", flash]:
        actual = subprocess.check_output(["unsquashfs", "-cat", "-o", str(offset), str(image), path])
        if not actual or actual != (root / path).read_bytes():
            raise ValueError("Unexpected sysupgrade payload: " + path)
        if path == flash and not all(s in actual for s in
                                     (b"/tmp/firmware.bin", b"/sbin/sysupgrade", b"--test", b"keep")):
            raise ValueError("Review LuCI keep-settings workflow")


def verify_web(tree, root, image):
    for source, dest in [(SYS, "sbin/sysupgrade"), (PLATFORM, "lib/upgrade/platform.sh")]:
        if file_hash(tree / source) != file_hash(root / dest):
            raise ValueError("Upgrade scripts changed in image: " + dest)
    snapshot = (root / "usr/share/maofan/snapshot.uc").read_text()
    verify_snapshot(snapshot)
    verify_payload(root, image)
    fwtool = tree / "staging_dir/host/bin/fwtool"
    meta = json.loads(subprocess.check_output([str(fwtool.resolve()), "-i", "-", str(image)]))
    if meta.get("mtk_usb") != MARKER or "tplink,tl-7dr7299-v1" not in meta["supported_devices"]:
        raise ValueError("Wrong sysupgrade metadata")


def stage_migration(tree):
    for relative, name in SCRIPTS.items():
        dest = tree / "files" / relative
        if dest.exists() or dest.is_symlink():
            raise ValueError("Unexpected migration script override")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(FILES / name, dest)
        dest.chmod(0o755)
    web = tree / "files/usr/libexec/mtk-web"
    if web.exists() or web.is_symlink():
        raise ValueError("Unexpected web helper")
    web.write_text(render("web.sh"))
    web.chmod(0o755)
    for path in ("etc/mtk-migration", "etc/config/ddns", "etc/openclash", "etc/config/openclash",
                 "etc/config/passwall", "etc/passwall", "etc/config/wireless", "etc/config/fstab",
                 "etc/shadow", "etc/dropbear", "overlay", "sysupgrade.tgz"):
        if (tree / "files" / path).exists() or (tree / "files" / path).is_symlink():
            raise ValueError("Private data forbidden in the image overlay: " + path)


def collect_migration(tree, output, images):
    root, = (tree / "build_dir").glob("target-*/root-mediatek")
    for relative, name in SCRIPTS.items():
        if file_hash(root / relative) != file_hash(FILES / name):
            raise ValueError("Missing or modified migration service")
    if not (root / "etc/rc.d/S98mtk-migrate").is_symlink():
        raise ValueError("Missing migration boot hook")
    if (root / "etc/mtk-migration").exists() or (root / "etc/init.d/openclash").exists():
        raise ValueError("OpenClash and migration state must stay off the internal image")
    if (root / "usr/libexec/mtk-web").read_text() != render("web.sh"):
        raise ValueError("Missing USB web helper")
    image, = [name for name in images if "-sysupgrade-" in name and name.endswith(".itb")]
    if not re.fullmatch(r"[A-Za-z0-9_.+-]+", image):
        raise ValueError("Unexpected sysupgrade filename")
    verify_web(tree, root, output / image)
    ipk = output / IPK
    ipk.write_bytes(request(URL))
    if file_hash(ipk) != DIGEST:
        raise ValueError("OpenClash asset mismatch")
    script = render("upgrade.sh")
    for key, value in {"IMAGE": image, "IMAGE_SHA": file_hash(output / image),
                       "IPK": IPK, "IPK_SHA": DIGEST}.items():
        script = script.replace("@" + key + "@", value)
    (output / "upgrade-7299.sh").write_text(script, newline="\n")
