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
