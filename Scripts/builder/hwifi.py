"""7DR7299 MTK test branch: PR 446 plus selected V6.5 driver fixes."""
from pathlib import Path
import shutil
import tempfile

from .common import file_hash, run
from .sources import checkout


FIRMWARE = {
    "WIFI_MT7992_PATCH_MCU_1_1_hdr.bin": "836ab41cb5c7266fc60e16c5312c9726a1bf3ab8e1cbd50fb8a8d340236b0e29",
    "WIFI_MT7992_PHY_RAM_CODE_1_1.bin": "1a90a88c0da90dc8e4259472b91cb0e1cb37ba131652da0530c8af6fe7b1e540",
    "WIFI_MT7992_WACPU_RAM_CODE_1_1.bin": "5c982d6c7f7346096d165374ce70c21beb2fc1a7d97d7ae1b837dfbe887c3f78",
    "WIFI_RAM_CODE_MT7992_1_1.bin": "8df1e82b58a64df7c693af01849a1a961f9f8a34cd3273512b771c00b8f9293f",
}


def verify_firmware(directory):
    for name, expected in FIRMWARE.items():
        path = directory / name
        if not path.is_file() or path.is_symlink() or file_hash(path) != expected:
            raise ValueError(f"Missing or unexpected BE7200-20260310 firmware: {path}")


def apply_driver_patches(tree, reference, numbers):
    verify_firmware(tree / "package/mtk/drivers/mt_hwifi/files/BE7200-20260310")
    drivers = tree / "package/mtk/drivers"
    for stem in ("mt_wifi7/patches/980-070-", "mt_wifi7/patches/980-150-", "mt_hwifi/patches/070-"):
        if not list(drivers.glob(stem + "*.patch")):
            raise ValueError("Missing upstream driver patch: " + stem)
    for number in numbers:
        patch, = (reference / "patches").glob(f"{number:03d}-*.patch")
        print("Applying V6.5 patch", patch.name, flush=True)
        run("git", "apply", "--whitespace=nowarn", str(patch.resolve()), cwd=tree)


def stage_driver_patches(tree, lock):
    source = lock["source"]
    if source["commit"] != source["pinned_commit"] or lock["platform"]["subtarget"] != "filogic_hwifi_a73":
        raise ValueError("Incompatible source or target for MT7992 patches")
    spec = lock["profile"]["driver_patches"]
    with tempfile.TemporaryDirectory(prefix="hwifi-") as tmp:
        reference = Path(tmp) / "reference"
        checkout(spec["repository"], spec["commit"], reference)
        apply_driver_patches(tree, reference, spec["numbers"])


def collect_pce(tree, output):
    candidates = [p for p in (tree / "bin").rglob("kmod-pce_*.ipk")
                  if p.is_file() and p.stat().st_size > 0 and not p.is_symlink()]
    if len({file_hash(p) for p in candidates}) != 1:
        raise ValueError("Missing or conflicting kmod-pce IPK for this build")
    shutil.copy2(candidates[0], output / candidates[0].name)


def verify_driver_output(tree, manifest):
    packages = dict(line.split(" - ", 1) for line in manifest.read_text().splitlines() if " - " in line)
    if not packages.get("kernel", "").startswith("6.6.159~"):
        raise ValueError("Expected Linux 6.6.159")
    if packages.get("kmod-mt7992") != "6.6.159.TEST-r15":
        raise ValueError("Unexpected MT7992 driver revision")
    roots = list((tree / "build_dir").glob("target-*/root-mediatek"))
    if len(roots) != 1:
        raise ValueError("Expected a single staged root-mediatek directory")
    pce = roots[0] / "lib/modules/6.6.159/pce.ko"
    if "kmod-pce" not in packages or not pce.is_file() or not pce.stat().st_size:
        raise ValueError("Expected kmod-pce in manifest and pce.ko in staged firmware")
    directory = roots[0] / "lib/firmware"
    verify_firmware(directory)
    if (directory / "WIFI_RAM_CODE_MT7992_1_1_TESTMODE.bin").exists():
        raise ValueError("Unexpected factory TESTMODE firmware in rootfs")
    print("Verified Linux 6.6.159, MT7992 r15 and all four BE7200-20260310 firmware files")
