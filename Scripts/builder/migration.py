"""Install a dormant first-boot service; ship the offline USB installer separately."""
import re
import shutil

from .common import ROOT, file_hash
from .sources import request

FILES = ROOT / "Scripts/migration"
IPK = "luci-app-openclash_0.48.002_all.ipk"
DIGEST = "f3f0d0514553aea8d542c62dc52ac26d1f79dbda24204280f1cb8ea7fff71e9e"
URL = "https://github.com/vernesong/OpenClash/releases/download/v0.48.002/" + IPK
SCRIPTS = {"etc/init.d/mtk-migrate": "mtk-migrate.init", "usr/libexec/mtk-migrate": "mtk-migrate"}


def stage_migration(tree):
    for relative, name in SCRIPTS.items():
        dest = tree / "files" / relative
        if dest.exists() or dest.is_symlink():
            raise ValueError("Unexpected migration script override")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(FILES / name, dest)
        dest.chmod(0o755)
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
    image, = [name for name in images if "-sysupgrade-" in name and name.endswith(".itb")]
    if not re.fullmatch(r"[A-Za-z0-9_.+-]+", image):
        raise ValueError("Unexpected sysupgrade filename")
    ipk = output / IPK
    ipk.write_bytes(request(URL))
    if file_hash(ipk) != DIGEST:
        raise ValueError("OpenClash asset mismatch")
    script = (FILES / "upgrade.sh").read_text()
    for key, value in {"IMAGE": image, "IMAGE_SHA": file_hash(output / image),
                       "IPK": IPK, "IPK_SHA": DIGEST}.items():
        script = script.replace("@" + key + "@", value)
    (output / "upgrade-7299.sh").write_text(script, newline="\n")
