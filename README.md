<div align="center">

# ImmortalWrt Build

TP-Link TL-7DR7299 v1 · MTK 闭源驱动 · 手动构建

[下载固件](https://github.com/qunquanrui-coder/openwrt_build/releases) · [在线构建](https://github.com/qunquanrui-coder/openwrt_build/actions/workflows/build.yml) · [仓库检查](https://github.com/qunquanrui-coder/openwrt_build/actions/workflows/check.yml)

</div>

## 机型

| 机型 | 特性 | PassWall | daed | honk | EasyTier | AdGuard Home | usteer |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| TL-7DR7299 · MTK<br><sub>[padavanonly/6.6][padavan]</sub> | MT7988A · MT7992 Wi-Fi 7（BE7200）· 10G SFP+ · 闭源无线 · HNAT / WARP · TurboACC / eQoS | ✅ | ✅ | ✅ | ✅ | ✅ | — |

`✅` 集成 · `—` 未集成。PassWall 机型统一启用 Xray、GeoView 和 Nftables 透明代理。

## 默认

- 管理：`192.168.123.1` · `root` / 空密码
- 无线：`ImmortalWrt` / `12345678` · US · 5G 160MHz（设备支持时）
- 界面：MaoFan（备选 bootstrap）· 简体中文
- 时区：Asia/Shanghai · 漫游：usteer · 802.11k/v/r（开源无线机型）

## 使用

- **手动构建** 仅支持 `7dr7299-mtk`。在 Actions 中手动运行 Build firmware。勾选 `validate_only` 可只校验配置。
- 已关闭定时编译。推送代码只做仓库检查。
- **Dnsmasq** 对已核对的旧版配方应用 [ImmortalWrt 24.10 的 2.93 配方](https://github.com/immortalwrt/immortalwrt/tree/24a662bd8309844ccf51aba419de4978f4de3876/package/network/services/dnsmasq)。上游达到 2.93 时保留上游版本。如果旧版补丁集改变，构建会停止以便复核。发布前检查清单中的 `dnsmasq-full` 版本。
- **发布**：除 `validate_only=true` 外，所有构建都会发布成功机型的 Release，每机型保留 1 个
- **缓存**：ccache + host / toolchain 按兼容组共享，hostpkg 按机型独立

## 配置

| 文件 | 用途 |
| :--- | :--- |
| `Config/profiles.toml` | 机型、源码、特性、包策略 |
| `Config/devices/<机型>.config` | target / device 与差异配置 |
| `Config/packages.toml` | 第三方插件候选源 |
| `Config/firmware-defaults.toml` | 网络、主题、时区 |
| `Config/build-settings.toml` | 并发、定时、保留周期 |

可选私有覆盖：`Config/PRIVATE.config`、`Scripts/PRIVATE.sh`，不入库。

## 本地检查

需要 Python 3.11+。

```bash
python3 Scripts/build.py check
python3 Scripts/build.py plan --profile 7dr7299-mtk --force
```

编译需在 Linux 上进行，详见 `python3 Scripts/build.py --help`。

## 注意

- 构建以上游板级默认配置为基线，只叠加机型差异；未授权的包移除或替换会直接失败。
- MT76 / MTK 两版不保证互刷，S20P 同理；H01 与 H10 不可混刷。
- G7615 仅适用于 v1；上游当前以 TTL/TFTP 内存引导验证为主，持久化前请核对 CU / CT 分区方案。
- 赵云使用 LZMA / FIT 内核，保留上游 7 MiB 内核区与 eMMC 布局，刷前确认引导器兼容。
- `recovery.itb` 是恢复镜像，不是原厂首次刷入包；首次登录请修改默认密码。

[viking]: https://github.com/VIKINGYFY/immortalwrt/tree/owrt
[padavan]: https://github.com/padavanonly/immortalwrt-mt798x-6.6/tree/mt798x-mt799x-6.6-mtwifi
[chasey]: https://github.com/chasey-dev/immortalwrt-mt798x-rebase/tree/25.12
[rtl]: https://github.com/crysister/rtl9617c-immortalwrt/tree/master
[zwrt]: https://github.com/fxfall/ZWRT/tree/next
