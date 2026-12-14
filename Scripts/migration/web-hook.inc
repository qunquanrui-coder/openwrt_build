# Keep settings in LuCI on a USB-backed 7299. Leave backup, restore and CLI alone.
if [ "$IMAGE" = /tmp/firmware.bin ] && [ "$SAVE_CONFIG" = 1 ] && [ -z "$CONF_IMAGE" ] &&
   { [ -e /etc/mtk-migration/phase ] || grep -q ' /overlay ext4 ' /proc/mounts; }; then
    [ "$FORCE" = 0 ] && [ "$SKIP_UNCHANGED" = 0 ] && [ "$SAVE_INSTALLED_PKGS" = 0 ] && [ "$SAVE_OVERLAY" = 0 ] || {
        echo "USB migration: select only Keep settings. Do not force." >&2
        exit 1
    }
    web_tmp=$(mktemp -d /tmp/mtk-web.XXXXXX) || exit 1
    if ! /bin/sh /usr/libexec/mtk-web "$IMAGE" "$web_tmp" "$TEST"; then
        rmdir "$web_tmp" 2>/dev/null
        exit 1
    fi
    if [ "$TEST" = 1 ]; then
        rmdir "$web_tmp"
        exit 0
    fi
    CONF_IMAGE="$web_tmp/restore.tgz"
    [ -s "$CONF_IMAGE" ] || exit 1
fi
