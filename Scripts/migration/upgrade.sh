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
[ "$(hash "$image")" = '@IMAGE_SHA@' ] || fail "firmware SHA256"
[ "$(hash "$ipk")" = '@IPK_SHA@' ] || fail "OpenClash SHA256"
[ ! -e /overlay/etc/.extroot-uuid ] || fail "review existing extroot identity marker"
[ -z "$(uci changes)" ] || fail "save pending UCI changes first"
[ "$(uci -q get fstab.extroot.target)" = /overlay ] || fail "expected fstab.extroot"
[ "$(uci -q get fstab.extroot.enabled)" = 1 ] || fail "inactive extroot"
[ "$(uci -q show fstab | grep -c '=mount$')" = 1 ] || fail "review multiple mount entries"
uuid=$(uci -q get fstab.extroot.uuid)
echo "$uuid" | grep -Eq '^[0-9a-fA-F-]{36}$' || fail "missing UUID"
dev=$(awk '$2=="/overlay" && $3=="ext4" && $4~/^rw,/ {print $1}' /proc/mounts)
case "$dev" in /dev/sd[a-z][0-9]*) ;; *) fail "expected USB ext4 overlay" ;; esac
block info "$dev" | grep -Fq " UUID=\"$uuid\"" || fail "wrong USB UUID"
[ -d /overlay/upper ] && [ -d /overlay/work ] || fail "overlay layout"
[ "$(opkg status luci-app-openclash | awk '/^Version:/{print $2}')" = '0.48.002' ] || fail "OpenClash version"
[ "$(uci -q get openclash.config.enable)" = 0 ] || fail "disable OpenClash before migrating"
[ -x /etc/openclash/core/clash_meta ] || fail "Mihomo not found"
[ "$(cat /sys/class/ubi/ubi0_0/name)" = fit ] &&
[ "$(cat /sys/class/ubi/ubi0_1/name)" = rootfs_data ] || fail "UBI layout"
fit=$(cat /sys/class/ubi/ubi0_0/reserved_ebs)
data=$(cat /sys/class/ubi/ubi0_1/reserved_ebs)
leb=$(cat /sys/class/ubi/ubi0_0/usable_eb_size)
bytes=$(wc -c < "$image")
[ "$bytes" -le $(((fit+data)*leb-16*1024*1024)) ] || fail "less than 16 MiB internal reserve"
[ "$(df -k /overlay | awk 'END{print $4}')" -gt 524288 ] || fail "need 512 MiB free on USB"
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
[ -d /etc/openclash ] && [ ! -L /etc/openclash ] && [ ! -L /etc/config/openclash ] || fail "external OpenClash paths"
[ -z "$(find /etc/openclash -type l -print | head -1)" ] || fail "review symlinked OpenClash data"
need=$(du -sk /etc/openclash | awk '{print $1}')
[ "$(df -k /overlay | awk 'END{print $4}')" -gt $((need*2+262144)) ] || fail "insufficient space for migration"
[ "$(block info | grep -Fc " UUID=\"$uuid\"")" = 1 ] || fail "ambiguous USB"
[ -s /etc/config/openclash ] && [ -s /etc/shadow ] && [ -d /etc/dropbear ] || fail "missing config"
for key in network wireless system dhcp firewall ddns passwall; do
    [ -s "/etc/config/$key" ] || fail "missing $key"
    uci -q export "$key" >/dev/null || fail "invalid $key"
done
echo "Board, image, USB, space and OpenClash verified."
if [ "${1:---check}" != --upgrade ]; then
    rm "$runner"
    rmdir "$tmp"
    exit 0
fi

# Keep all private state local. Never copy the running upper, opkg database or old kmods.
id=$(cat /proc/sys/kernel/random/uuid)
job=/overlay/.mtk-migrate-$id
mkdir -m 700 "$job"
cfg=$tmp/config
state=$cfg/etc/mtk-migration
mkdir -p "$state" "$cfg/etc/config"
chmod 755 "$cfg/etc" "$cfg/etc/config"
for key in network wireless system dhcp firewall dropbear ddns passwall passwall_server \
           luci rpcd uhttpd upnpd easytier AdGuardHome adguardhome ttyd turboacc; do
    if [ -f "/etc/config/$key" ]; then cp -p "/etc/config/$key" "$cfg/etc/config/"; fi
done
for key in network wireless system dhcp firewall ddns passwall; do
    [ -s "$cfg/etc/config/$key" ] || fail "missing $key"
    uci -q export "$key" >/dev/null || fail "invalid $key"
done
for item in shadow passwd group hosts dropbear dnsmasq.conf passwall easytier \
            uhttpd.key uhttpd.crt crontabs rc.local nftables.d/10-custom-filter-chains.nft nftables.d/95-chat-media.nft; do
    if [ -e "/etc/$item" ]; then
        mkdir -p "$cfg/etc/$(dirname "$item")"
        [ "$(dirname "$item")" = . ] || chmod 755 "$cfg/etc/$(dirname "$item")"
        cp -a "/etc/$item" "$cfg/etc/$item"
    fi
done
# Preserve local firewall fragments and PassWall rules, but no vendor radio defaults.
[ -s "$cfg/etc/shadow" ] && [ -d "$cfg/etc/dropbear" ] || fail "login configuration"
cp /etc/config/fstab "$state/fstab"
printf "config global\n\toption anon_mount '0'\n\toption auto_mount '0'\n" > "$cfg/etc/config/fstab"
echo "$uuid" > "$state/uuid"
hash /etc/openclash/core/clash_meta > "$state/mihomo.sha256"
hash /etc/config/openclash > "$state/openclash.sha256"
echo "$id" > "$state/id"
# Capture service enablement independently of package defaults.
for svc in ddns passwall passwall_server easytier adguardhome AdGuardHome; do
    if [ -x "/etc/init.d/$svc" ]; then
        if "/etc/init.d/$svc" enabled; then echo enable; else echo disable; fi > "$state/$svc"
    fi
done
echo prepare > "$state/phase"
cp "$ipk" "$job/openclash.ipk"
[ "$(hash "$job/openclash.ipk")" = '@IPK_SHA@' ] || fail "USB copy"
tar -czf "$job/openclash.tgz" -C / etc/config/openclash etc/openclash
tar -tzf "$job/openclash.tgz" >/dev/null
(cd "$job" && sha256sum openclash.ipk openclash.tgz) > "$state/payload.sha256"
[ "$(du -sk "$cfg" | awk '{print $1}')" -lt 4096 ] || fail "review unusually large configuration"
tar -czf "$tmp/restore.tgz" -C "$cfg" etc
tar -tzf "$tmp/restore.tgz" >/dev/null
cp "$tmp/restore.tgz" "$job/restore.tgz"
sync
echo "Local migration backup: $job. Keep the USB connected during both boots."
umask 022
check_bus
[ "$(hash "$runner")" = "$runner_hash" ] || fail "runner changed"
sh "$runner" -T -f "$tmp/restore.tgz" "$image" || fail "restore validation"
exec sh "$runner" -f "$tmp/restore.tgz" "$image"
