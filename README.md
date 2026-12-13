<div align="center">

# ImmortalWrt Build

TP-Link TL-7DR7299 v1 · MTK 闭源 · Linux 6.6.159 测试分支

[主分支发布](https://github.com/qunquanrui-coder/openwrt_build/releases) · [在线构建](https://github.com/qunquanrui-coder/openwrt_build/actions/workflows/build.yml) · [仓库检查](https://github.com/qunquanrui-coder/openwrt_build/actions/workflows/check.yml)

</div>

## 机型

| 机型 | 特性 | PassWall | daed | honk | EasyTier | AdGuard Home | usteer |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| TL-7DR7299 · MTK<br><sub>[padavanonly/6.6][padavan]</sub> | MT7988A · MT7992 Wi-Fi 7（BE7200）· 10G SFP+ · 闭源无线 · HNAT / WARP · TurboACC / MTK QoS | ✅ | ✅ | ✅ | ✅ | ✅ | — |

`✅` 集成 · `—` 未集成。PassWall 内置 Sing-Box 和 Xray，保留 GeoView 及 Nftables 透明代理。

### 双核心版本

每次手动生成构建计划时，从 [SagerNet](https://github.com/SagerNet/sing-box/releases/latest) 和 [XTLS](https://github.com/XTLS/Xray-core/releases/latest) 查询官方稳定版，选择 Linux ARM64 musl 的 Sing-Box 和 ARM64 v8a 的 Xray。锁定版本、附件 ID 和 SHA-256，写入 `build-info.json` 的 `stable_cores`。如官方未提供匹配的稳定版或校验值，停止构建。

PassWall 可按节点选择核心。两份程序均安装在 `/usr/bin`，无需同时运行。收集产物时核对软件包清单版本和暂存根目录内的 ARM64 可执行文件。双核心会增大镜像，刷写前需确认实际固件大小与设备分区兼容。

## 默认

- 管理：`192.168.123.1` · `root` / 空密码
- 无线：`ImmortalWrt` / `12345678` · US · 5G 160MHz（设备支持时）
- 界面：MaoFan（备选 bootstrap）· 简体中文
- 时区：Asia/Shanghai · 漫游：usteer · 802.11k/v/r（开源无线机型）

## 测试分支

在 Actions 的 Build firmware 中选择 `mtk-6.6.159` 分支。默认勾选 `validate_only`，只验证源码、补丁和配置。取消勾选后才编译，成果在本次运行的 Artifacts 中下载。此分支不定时编译，也不向主分支的 Releases 发布固件。

- 机型限定为 `tplink_tl-7dr7299-v1`，使用 swconfig、RTL837x 和 RTL8261D，目标为 `mediatek/filogic_hwifi_a73`。
- 采用 [PR #446](https://github.com/padavanonly/immortalwrt-mt798x-6.6/pull/446) 的[固定版本][padavan]，保留上游 WPA3、IPv6 和组播修复，使用源码自带的 dnsmasq-full 2.93-r3。
- 从 [ahuangdadada V6.5](https://github.com/ahuangdadada/openwrt-7dr7299-build/tree/cc9aa52354d56587973dabb61dcbdc9d13104f9e/patches) 按顺序应用 003 和 005–016。只读取指定补丁，保留本项目的 PassWall、界面和网络默认设置。未引入该项目的内存预留、全局内核调优和 TurboACC 阈值调整。
- 构建前后分别核对 BE7200-20260310 四个无线固件文件的 SHA-256，打包检查使用暂存根目录。检查内核、MT7992 驱动、WARP、WED、HNAT、USB 存储及 ext4 依赖，拒绝包含 TESTMODE 的暂存根目录。
- 更新源码时需一起复核 `Config/profiles.toml` 的两个固定提交、补丁顺序及 `Scripts/builder/hwifi.py` 的版本与哈希。此处的源码分支名称用于标记 PR 来源，实际检出使用提交 SHA。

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
- 本分支尚未经过真机测试。刷写前核对分区与恢复方式，备份内部配置和 U 盘。旧版 6.6.94 的内核模块不能直接复用，建议使用新的 extroot 并按需迁移配置。
- `recovery.itb` 用于恢复环境。首次登录请修改默认密码。

[padavan]: https://github.com/padavanonly/immortalwrt-mt798x-6.6/tree/07525c987cf7d91227c5223b1f8a9dac033c7580
