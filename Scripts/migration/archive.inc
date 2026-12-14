# Keep all private state local. Never copy the running upper, opkg database or old kmods.
id=$(cat /proc/sys/kernel/random/uuid)
job=/overlay/.mtk-migrate-$id
mkdir -m 700 "$job"
cfg=$tmp/config
state=$cfg/etc/mtk-migration
mkdir -p "$state" "$cfg/etc/config"
chmod 755 "$cfg/etc" "$cfg/etc/config"
for key in network wireless system dhcp firewall dropbear ddns passwall passwall_server \
           luci rpcd uhttpd upnpd easytier AdGuardHome adguardhome ttyd turboacc maofan rtl837x mtk-qos mtk_qos mtkhqos smartdns; do
    if [ -f "/etc/config/$key" ]; then cp -p "/etc/config/$key" "$cfg/etc/config/"; fi
done
for key in network wireless system dhcp firewall ddns passwall; do
    [ -s "$cfg/etc/config/$key" ] || fail "missing $key"
    uci -q export "$key" >/dev/null || fail "invalid $key"
done
for item in shadow passwd group hosts dropbear dnsmasq.conf passwall easytier smartdns \
            AdGuardHome.yaml adguardhome.yaml \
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
for svc in ddns passwall passwall_server easytier adguardhome AdGuardHome mtk_qos mtkhqos turboacc ttyd upnpd smartdns; do
    if [ -x "/etc/init.d/$svc" ]; then
        if "/etc/init.d/$svc" enabled; then echo enable; else echo disable; fi > "$state/$svc"
    fi
done
echo prepare > "$state/phase"
cp "$ipk" "$job/openclash.ipk"
[ "$(hash "$job/openclash.ipk")" = "$expected_ipk_sha" ] || fail "USB copy"
if [ -n "${expected_oc_ver:-}" ]; then
    printf '%s\n' "$expected_oc_ver" > "$state/openclash.version"
fi
tar -czf "$job/openclash.tgz" -C / etc/config/openclash etc/openclash
tar -tzf "$job/openclash.tgz" >/dev/null
(cd "$job" && sha256sum openclash.ipk openclash.tgz) > "$state/payload.sha256"
[ "$(du -sk "$cfg" | awk '{print $1}')" -lt 4096 ] || fail "review unusually large configuration"
tar -czf "$tmp/restore.tgz" -C "$cfg" etc
tar -tzf "$tmp/restore.tgz" >/dev/null
cp "$tmp/restore.tgz" "$job/restore.tgz"
sync
echo "Local migration backup: $job. Keep the USB connected during both boots."
