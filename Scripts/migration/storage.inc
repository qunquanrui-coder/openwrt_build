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
oc_ver=$(opkg status luci-app-openclash | awk '/^Version:/{print $2}')
echo "$oc_ver" | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+([._-][0-9A-Za-z]+)*$' || fail "OpenClash version"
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
