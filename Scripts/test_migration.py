#!/usr/bin/env python3
"""Offline smoke test: fake /proc, hardware, opkg and sysupgrade. No privileges needed."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from builder import migration as m

SHELL = os.environ.get("TEST_SH", "sh")
USB = "01234567-89ab-cdef-0123-456789abcdef"
JOB = "beef1234-1234-1234-1234-123456789abc"


def put(path, data="test\n"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data, newline="\n")
    path.chmod(0o755)


def test(tmp, web):
    root = Path(tmp).resolve()
    # Use relative test paths anchored to the shell's working directory.
    tree = root / "source"
    m.stage_migration(tree)
    fs = tree / "build_dir/target-test/root-mediatek"
    shutil.copytree(tree / "files", fs)
    private = root / "private"
    put(private / "files/etc/config/ddns", "dummy")
    try:
        m.stage_migration(private)
    except ValueError as err:
        assert "Private data forbidden" in str(err)
    else:
        raise AssertionError("accepted personal configuration")
    out = root / "tmp/bundle"
    out.mkdir(parents=True)
    image = "test-squashfs-sysupgrade-7dr7299-mtk.itb"
    put(out / image)
    ipk = b"stub opkg payload"
    oc_version = "0.48.005" if not web else "0.48.002"
    openclash = dict(
        repository="vernesong/OpenClash",
        tag="v" + oc_version,
        version=oc_version,
        asset=f"luci-app-openclash_{oc_version}_all.ipk",
        asset_id=12345,
        url=f"https://github.com/vernesong/OpenClash/releases/download/v{oc_version}/luci-app-openclash_{oc_version}_all.ipk",
        sha256=hashlib.sha256(ipk).hexdigest(),
    )
    with patch.object(m, "verify_web"), patch.object(m, "request", return_value=ipk), \
            patch.object(Path, "is_symlink", lambda p: p.name == "S98mtk-migrate"):
        put(fs / "usr/libexec/mtk-web", m.render("web.sh"))
        m.collect_migration(tree, out, [image], openclash)
    for script in [out / "upgrade-7299.sh", *m.FILES.glob("*")]:
        if script.suffix != ".uc":
            subprocess.run([SHELL, "-n", str(script)], check=True)
    cwd = subprocess.check_output([SHELL, "-c", "pwd -P"], cwd=root, text=True).strip()
    assert re.fullmatch(r"[/A-Za-z0-9_.-]+", cwd)
    vendor = """#!/bin/sh
case "$1" in
 -T) exit 0 ;;
 -f) ;;
 *) exit 1 ;;
esac
rmmod xhci-mtk-hcd
cp "$2" backup.tgz
"""
    stub = root / "sbin/sysupgrade"
    put(stub, vendor)
    def script(path):
        text = path.read_text()
        # Rewrite all simulated system paths including paths in awk comparisons.
        text = re.sub(r'(?<![\w$/}])/(?:etc|tmp|proc|overlay|sys|mnt|www|usr)(?=/|\b)',
                      lambda match: cwd + match[0], text)
        text = text.replace(' -C / ', ' -C "' + cwd + '" ').replace(' -C /\n', ' -C "' + cwd + '"\n')
        text = text.replace('source_script=/sbin/sysupgrade', 'source_script=./sbin/sysupgrade')
        text = re.sub(r'^expected=[a-f0-9]{64}$', 'expected=' + hashlib.sha256(stub.read_bytes()).hexdigest(),
                      text, flags=re.M)
        # Never call real service, mount, upgrade or reboot commands.
        mock = """
fwtool() { cat "$3"; }
jsonfilter() { cat; }
id() { echo 0; }
uname() { echo 6.6.159; }
block() { cat mock-device; }
uci() {
 case "$*" in
 *fstab.extroot.target) echo "$PWD/overlay";;
 *fstab.extroot.enabled) echo 1;;
 *'show fstab') echo fstab.extroot=mount;;
 *fstab.extroot.uuid) cat uuid;;
 *openclash.config.enable) echo 0;;
 esac
}
opkg() {
 case "$1" in
 status) echo "Version: $(cat oc-version)"; [ ! -f installed ] || echo 'Status: install ok installed';;
 install) [ ! -f broken ] || return 1; touch installed;;
 esac
}
df() { echo "dev 1000000 0 1000000"; }
ubus() { [ ! -f no-bus ] || return 1; echo system; }
mount() { exit 55; }
umount() { exit 55; }
sync() { :; }
sleep() { :; }
logger() { echo "$*" >> messages; }
reboot() { echo reboot >> boots; }
"""
        put(path, mock + text)
    prep = out / "upgrade-7299.sh"
    boot = root / "boot.sh"
    shutil.copyfile(m.FILES / "mtk-migrate", boot)
    script(prep)
    script(boot)

    def check(cmd, success=True):
        result = subprocess.run([SHELL, *cmd], cwd=root, capture_output=True, text=True)
        assert (result.returncode == 0) == success, (cmd, result.returncode, result.stdout, result.stderr, (root / "messages").read_text() if (root / "messages").exists() else "")

    def device(uuid):
        put(root / "mock-device", f'/dev/sdb1: UUID="{uuid}" TYPE="ext4"\n')

    usb = root / "overlay"
    state = root / "etc/mtk-migration"
    job = ".mtk-migrate-" + JOB
    put(root / "uuid", USB + "\n")
    put(root / "oc-version", oc_version + "\n")
    device(USB)
    put(root / "proc/sys/kernel/random/uuid", JOB + "\n")
    put(root / "tmp/sysinfo/board_name", "tplink,tl-7dr7299-v1\n")
    mounts = root / "proc/mounts"
    put(mounts, f"/dev/sdb1 {cwd}/overlay ext4 rw,noatime 0 0\n")
    for n, value in enumerate(("fit", "rootfs_data")):
        vol = root / f"sys/class/ubi/ubi0_{n}"
        put(vol / "name", value)
        put(vol / "reserved_ebs", "465")
    put(root / "sys/class/ubi/ubi0_0/usable_eb_size", "126976")
    put(usb / "upper/usr/bin/old-core")
    put(usb / "work/old-work")
    for key in "network wireless dhcp firewall system ddns passwall fstab openclash smartdns".split():
        put(root / "etc/config" / key, "saved-" + key)
    put(root / "etc/shadow")
    put(root / "etc/AdGuardHome.yaml", "http:\n  address: 0.0.0.0:3000\n")
    put(root / "etc/dropbear/hostkey")
    put(root / "usr/bin/sing-box", "#!/bin/sh\nexit 0\n")
    for name in ["passwall", "openclash", "mtk_qos", "turboacc"]:
        put(root / "etc/init.d" / name, "#!/bin/sh\nexit 0\n")
    for name in ["adguardhome", "smartdns"]:
        put(root / "etc/init.d" / name, "#!/bin/sh\n[ \"$1\" = enabled ] && exit 1\nexit 0\n")
    for idx, old_id in enumerate((
        "11111111-1111-1111-1111-111111111111",
        "22222222-2222-2222-2222-222222222222",
        "33333333-3333-3333-3333-333333333333",
    )):
        snap = usb / (".mtk-migrate-" + old_id)
        put(snap / "marker", old_id)
        ts = 1700000000 + idx * 100
        os.utime(snap, (ts, ts))
    put(root / "etc/openclash/core/clash_meta", "#!/bin/sh\n# preserved\n")
    upgrade = ["tmp/bundle/upgrade-7299.sh"]
    put(root / "no-bus")
    check(upgrade + ["--upgrade"], False)
    (root / "no-bus").unlink()
    put(stub, vendor + "# different build\n")
    check(upgrade + ["--upgrade"], False)
    put(stub, vendor)
    assert not (root / "backup.tgz").exists()
    check(upgrade)
    check(upgrade + ["--upgrade", "--check"], False)
    (out / image).write_bytes(b"wrong image")
    check(upgrade, False)
    put(out / image)
    check(["boot.sh"])  # clean installs have no ticket
    assert not (usb / job).exists()
    device(JOB)
    check(upgrade + ["--upgrade"], False)
    device(USB)
    if web:
        # Exercise the real sysupgrade insertion and backup, with no flash command.
        original = """: /usr/libexec/validate_firmware_image
IMAGE=$PWD/tmp/firmware.bin
SAVE_CONFIG=$1
TEST=$2
FORCE=$3
CONF_IMAGE=
SAVE_OVERLAY=0
SKIP_UNCHANGED=0
SAVE_INSTALLED_PKGS=0
if [ -n "$CONF_IMAGE" ]; then
    cp "$CONF_IMAGE" backup.tgz
else
    touch bypass
fi
"""
        hook = m.patch_sysupgrade(original)
        hook = hook.replace('/bin/sh /usr/libexec/mtk-web', 'sh ./web.sh')
        hook = hook.replace('IMAGE=$PWD/tmp/firmware.bin', 'IMAGE=/tmp/firmware.bin')
        put(root / "hook.sh", hook)
        script(root / "hook.sh")
        put(root / "web.sh", m.render("web.sh"))
        script(root / "web.sh")
        put(state / "phase", "done")
        put(state / "uuid", USB)
        put(state / "id", USB)
        put(state / "payload.sha256", f"{openclash['sha256']}  openclash.ipk\n")
        cache = usb / (".mtk-migrate-" + USB) / "openclash.ipk"
        put(cache, "bad")
        put(root / "tmp/firmware.bin", "old")
        cmd = ["hook.sh", "1", "1", "0"]
        check(cmd, False)
        cache.write_bytes(ipk)
        check(cmd, False)  # unmarked old image
        put(root / "tmp/firmware.bin", m.MARKER)
        check(cmd)
        check(["hook.sh", "1", "0", "1"], False)
        assert not (root / "bypass").exists()
        check(["hook.sh", "0", "0", "0"])
        assert (root / "bypass").exists()
        assert not (usb / job).exists() and not (root / "backup.tgz").exists()
        check(["hook.sh", "1", "0", "0"])
    else:
        check(upgrade + ["--upgrade"])
    assert (root / "backup.tgz").is_file()
    assert stub.read_text() == vendor
    old = root / "mnt/sdb1"
    old.parent.mkdir()
    usb.rename(old)
    (root / "etc").rename(root / "old-etc")
    subprocess.run([SHELL, "-c", "tar xzf backup.tgz"], cwd=root, check=True)
    assert not (root / "etc/openclash").exists()
    assert "saved-fstab" not in (root / "etc/config/fstab").read_text()
    assert (root / "etc/mtk-migration/fstab").read_text() == "saved-fstab"
    assert (root / "etc/mtk-migration/adguardhome").read_text().strip() == "disable"
    assert (root / "etc/mtk-migration/smartdns").read_text().strip() == "disable"
    assert (root / "etc/mtk-migration/mtk_qos").read_text().strip() == "enable"
    assert (root / "etc/mtk-migration/turboacc").read_text().strip() == "enable"
    assert (root / "etc/AdGuardHome.yaml").read_text() == "http:\n  address: 0.0.0.0:3000\n"
    assert (root / "etc/config/smartdns").read_text() == "saved-smartdns"
    assert (root / "etc/config/ddns").read_text() == "saved-ddns"
    assert not (root / "etc/config/openclash").exists()
    shutil.copytree(root / "etc", usb / "upper/etc")
    shutil.copytree(root / "old-etc/init.d", root / "etc/init.d")
    put(mounts, f"ubi0:rootfs_data {cwd}/overlay ubifs rw,noatime 0 0\n/dev/sdb1 {cwd}/mnt/sdb1 ext4 rw,noatime 0 0\n")
    device(JOB)
    check(["boot.sh"], False)
    put(root / "mock-device", "")
    check(["boot.sh"], False)
    device(USB)
    with (root / "mock-device").open("a") as f:
        f.write(f'/dev/sdc1: UUID="{USB}" TYPE="ext4"\n')
    check(["boot.sh"], False)
    device(USB)
    original = (old / job / "openclash.ipk").read_bytes()
    put(old / job / "openclash.ipk", "corrupt")
    check(["boot.sh"], False)
    assert (old / "upper/usr/bin/old-core").exists() and not (root / "boots").exists()
    (old / job / "openclash.ipk").write_bytes(original)
    check(["boot.sh"])
    assert (old / job / "previous/upper/usr/bin/old-core").exists()
    assert (old / job / "previous/work/old-work").exists()
    assert not (old / "upper/usr/bin/old-core").exists()
    assert (root / "etc/config/fstab").read_text() == "saved-fstab"
    assert (state / "phase").read_text().strip() == "fallback"
    check(["boot.sh"])
    usb.rename(root / "flash")
    old.rename(usb)
    shutil.copytree(usb / "upper/etc", root / "etc", dirs_exist_ok=True)
    check(["boot.sh"], False)  # not yet mounted
    assert not (root / "installed").exists()
    put(mounts, f"/dev/sdb1 {cwd}/overlay ext4 rw,noatime 0 0\n")
    put(root / "broken")
    check(["boot.sh"], False)
    assert (state / "phase").read_text().strip() == "install"
    (root / "broken").unlink()
    if not web:
        put(root / "oc-version", "0.48.002\n")
        check(["boot.sh"], False)
        put(root / "oc-version", oc_version + "\n")
    check(["boot.sh"])
    assert (state / "phase").read_text().strip() == "done"
    assert (root / "etc/openclash/core/clash_meta").read_text() == "#!/bin/sh\n# preserved\n"
    assert (root / "etc/config/openclash").read_text() == "saved-openclash"
    assert (usb / job).is_dir()
    assert not (usb / ".mtk-migrate-11111111-1111-1111-1111-111111111111").exists()
    assert (usb / ".mtk-migrate-33333333-3333-3333-3333-333333333333").is_dir()
    if web:
        assert (usb / (".mtk-migrate-" + USB)).is_dir()
        assert not (usb / ".mtk-migrate-22222222-2222-2222-2222-222222222222").exists()
    else:
        assert (usb / ".mtk-migrate-22222222-2222-2222-2222-222222222222").is_dir()
    check(["boot.sh"])
    assert (root / "boots").read_text().splitlines() == ["reboot"]
    print("Migration simulation passed")


if __name__ == "__main__":
    for web in (False, True):
        with tempfile.TemporaryDirectory(dir=".") as tmp:
            test(tmp, web)
