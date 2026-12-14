#!/bin/sh
# Called only after standard sysupgrade image validation. Never flashes directly.
set -eu
umask 077
fail() { echo "USB migration refused: $*" >&2; exit 1; }
hash() { sha256sum "$1" | awk '{print $1}'; }
[ "$#" = 3 ] || fail arguments
image=$1
tmp=$2
test_only=$3
[ "$(cat /tmp/sysinfo/board_name)" = tplink,tl-7dr7299-v1 ] || fail board
[ "$(uname -r)" = 6.6.159 ] || fail kernel
[ "$(cat /etc/mtk-migration/phase)" = done ] || fail "previous migration incomplete"
[ "$(fwtool -i - "$image" | jsonfilter -e '@.mtk_usb')" = '@MARKER@' ] || fail "use a compatible enhanced 7299 sysupgrade image"
id=$(cat /etc/mtk-migration/id)
echo "$id" | grep -Eq '^[0-9a-f-]{36}$' && [ "${#id}" = 36 ] || fail "invalid migration id"
expected_ipk_sha=$(awk '$2=="openclash.ipk"{print $1}' /etc/mtk-migration/payload.sha256)
echo "$expected_ipk_sha" | grep -Eq '^[0-9a-f]{64}$' || fail "invalid cached OpenClash checksum"
expected_oc_ver=
ipk=/overlay/.mtk-migrate-$id/openclash.ipk
[ -f "$ipk" ] && [ ! -L "$ipk" ] && [ "$(hash "$ipk")" = "$expected_ipk_sha" ] || fail "missing or changed offline OpenClash package"
ubus -t 3 call system board >/dev/null || fail "ubus unavailable"
# @storage@
# @checks@
[ "$(cat /etc/mtk-migration/uuid)" = "$uuid" ] || fail "changed USB"
case "$test_only" in
    1) exit 0 ;;
    0) ;;
    *) fail mode ;;
esac
before=$(hash "$image")
[ -n "$before" ] || fail "image missing"
# @archive@
[ "$(hash "$image")" = "$before" ] || fail "image changed during backup"
ubus -t 3 call system board >/dev/null || fail "ubus unavailable"
