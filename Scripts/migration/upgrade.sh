#!/bin/sh
# Generated for one exact sysupgrade image. Run on the OLD router as root.
set -eu
umask 077
fail() { echo "Migration refused: $*" >&2; exit 1; }
hash() { sha256sum "$1" | awk '{print $1}'; }
base=$(CDPATH='' cd "$(dirname "$0")" && pwd -P)
image="$base/@IMAGE@"
ipk="$base/@IPK@"
[ "$#" -le 1 ] || fail "too many arguments"
case "${1:---check}" in --check|--upgrade) ;; *) fail "use --check or --upgrade" ;; esac
[ "$(id -u)" = 0 ] || fail root
[ "$(cat /tmp/sysinfo/board_name)" = tplink,tl-7dr7299-v1 ] || fail board
case "$base" in /tmp/*) ;; *) fail "copy the three files into a private directory under /tmp" ;; esac
expected_ipk_sha='@IPK_SHA@'
expected_oc_ver='@OPENCLASH_VERSION@'
[ "$(hash "$image")" = '@IMAGE_SHA@' ] || fail "firmware SHA256"
[ "$(hash "$ipk")" = "$expected_ipk_sha" ] || fail "OpenClash SHA256"
# @storage@
# On the verified 6.6.94 build, sysupgrade removes the controller carrying
# /overlay before it calls ubus. Leave ROM untouched and use a private copy.
check_bus() {
    ubus -t 3 list system | grep -qx system || fail "ubus system unavailable"
    ubus -t 3 call system board >/dev/null || fail "ubus system not responding"
}
check_bus
source_script=/sbin/sysupgrade
expected=7c5eb43cb13df79805945cecfab97e1bec8c243612c9eb0856c7af806ff92afc
[ "$(hash "$source_script")" = "$expected" ] || fail "unreviewed sysupgrade version"
tmp=$(mktemp -d /tmp/mtk-migration.XXXXXX)
runner=$tmp/sysupgrade
sed 's/^rmmod xhci-mtk-hcd$/: # keep USB extroot mounted/' "$source_script" > "$runner"
sh -n "$runner" || fail "sysupgrade syntax"
[ "$(grep -c '^: # keep USB extroot mounted$' "$runner")" = 1 ] || fail "unexpected USB handling"
if grep -Eq 'rmmod|xhci' "$runner"; then fail "unexpected module removal"; fi
runner_hash=$(hash "$runner")
[ -n "$runner_hash" ] || fail "missing runner"
sh "$runner" -T "$image" || fail "sysupgrade validation"
# @checks@
echo "Board, image, USB, space and OpenClash verified."
if [ "${1:---check}" != --upgrade ]; then
    rm "$runner"
    rmdir "$tmp"
    exit 0
fi

# @archive@
umask 022
check_bus
[ "$(hash "$runner")" = "$runner_hash" ] || fail "runner changed"
sh "$runner" -T -f "$tmp/restore.tgz" "$image" || fail "restore validation"
exec sh "$runner" -f "$tmp/restore.tgz" "$image"
