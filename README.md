<div align="center">

# ImmortalWrt Build

TP-Link TL-7DR7299 v1 · MTK 闭源 · Linux 6.6.159 个人主线

[主分支发布](https://github.com/qunquanrui-coder/openwrt_build/releases) · [在线构建](https://github.com/qunquanrui-coder/openwrt_build/actions/workflows/build.yml) · [仓库检查](https://github.com/qunquanrui-coder/openwrt_build/actions/workflows/check.yml)

</div>

## 机型

| 机型 | 特性 | PassWall | 动态 DNS | 阿里云 DDNS | EasyTier | AdGuard Home | usteer |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| TL-7DR7299 · MTK<br><sub>[padavanonly/6.6][padavan]</sub> | MT7988A · MT7992 Wi-Fi 7（BE7200）· 10G SFP+ · 闭源无线 · HNAT / WARP · TurboACC / MTK QoS | ✅ | ✅ | ✅ | ✅ | ✅ | — |

`✅` 集成 · `—` 未集成。PassWall 只内置 Sing-Box，保留 GeoView 和 Nftables 透明代理。未选入 Daed、Honk 和 Xray。

### MTK 硬件 QoS

7299 MTK 增强版内置 `kmod-pce`，由 MTK QoS 在启用 PCE 分类时按需加载。不会强制打开 QoS。打包时核对软件包清单和 `pce.ko`，并附带同次构建的 `kmod-pce_*.ipk`。网页升级只需上传 sysupgrade 镜像。若单独安装模块，须先核对架构、内核完整 ABI 和依赖，不能只看 6.6.159 版本号。

### 在 LuCI 保留配置升级（增强版，实验功能）

已完成首次 U 盘迁移且已安装网页升级补丁的 TL-7DR7299 v1 可以直接使用「系统 → 备份与更新 → 更新固件」。当前系统和新镜像都需支持此流程。旧的 49191100765 镜像没有兼容标记，不能用它测试实际升级。

1. 先在电脑另存配置和 U 盘备份，确认救援方式。保持 U 盘连接及供电。确认 OpenClash 已关闭，保留 U 盘上当前迁移目录中的安装包。若本次发布包含新版 OpenClash 离线包，可先网页升级固件再按需更新该 IPK，或改用配套 `upgrade-7299.sh` 一并更新。
2. 选择同一主线新构建的 `*squashfs-sysupgrade-*.itb`，核对发布的 SHA-256。只勾选「保留配置」，不勾选跳过未修改文件或软件包列表。校验失败请取消，绝不强刷。
3. 预检通过再继续。升级会断网，准备新 U 盘可写层后会再重启一次。检查下方迁移状态和网络。

仅对使用 `/tmp/firmware.bin` 的标准 LuCI 流程启用。系统在原有镜像校验后再核对 `mtk_usb` 兼容标记、U 盘、余量及离线 IPK。标记只表示兼容性，不能证明发布者身份。备份按下方迁移清单进行，普通下载备份及恢复功能保持原样。清空设置、跨分支、第三方升级器和其他内核版本不在迁移范围内。

MaoFan 主页逐口查询交换机链路，避免全量读取导致管理后台超时。

### 首次从旧版 6.6.94 迁移到 U 盘增强版（实验功能）

**请勿使用构建 49191100765 压缩包里的原版升级脚本。** 原厂商升级流程在向 ubus 提交请求前卸载 USB 控制器，可能导致正在使用的 U 盘断开。该次构建的镜像和 IPK 可以配合单独校验的修正版脚本使用。仓库中的 `Scripts/migration/upgrade.sh` 是模板，不能直接在路由器运行。

修正版仅适配已核对的 6.6.94 系统升级脚本，按 SHA-256 匹配。它只在临时副本中跳过提前卸载 USB 驱动的一行，保留系统镜像检查。遇到版本不匹配或 ubus 不可用时请停止。请勿强刷。

仅用于 TL-7DR7299 v1 的 MTK 分支。旧系统须已将单个 ext4 分区按 UUID 挂载到 `/overlay`，挂载项名为 `fstab.extroot`，OpenClash 已关闭且保留 Mihomo 核心。首次从 6.6.94 迁移必须使用配套脚本。

1. 先把旧固件、路由器配置和 U 盘数据另存到可信设备，确认可以救援。保持供电和 U 盘连接。
2. 在旧路由器上执行 `mkdir -m 700 /tmp/mtk7299`，从同一次可信构建复制 `*squashfs-sysupgrade-*.itb`、`upgrade-7299.sh` 和同次发布的 `luci-app-openclash_*_all.ipk` 到该目录，保留原文件名。核对发布校验值。
3. 执行 `sh /tmp/mtk7299/upgrade-7299.sh --check`。默认只检查，要求内部空间估算至少余 16 MiB，U 盘至少余 512 MiB。失败请停止，不要强刷。
4. 仅在决定写入固件后执行 `sh /tmp/mtk7299/upgrade-7299.sh --upgrade`。这会在本机备份、调用 sysupgrade 并断网重启。首次启动从内部闪存准备新的可写层，成功后再自动重启一次。确认 U 盘已接管后才离线安装 OpenClash 并恢复配置、订阅和核心。保留 OpenClash 关闭状态和 PassWall 原启动设置。

迁移清单涵盖网络、无线、DHCP、防火墙、登录、DDNS 和 PassWall 等，详见 [升级脚本](Scripts/migration/upgrade.sh)。不会沿用旧内核模块、软件包数据库或任意第三方软件。构建只用仓库默认值，默认无线密码会公开。请勿填入个人密码。迁移产生的备份含明文密钥和订阅，不要上传或共享 U 盘备份目录。

升级后用 `df -h /overlay` 核对 U 盘，用 `cat /etc/mtk-migration/phase` 确认状态为 `done`，用 `opkg status luci-app-openclash` 核对安装，并实际测试网络与代理。异常时查看 `logread -e mtk-migrate`。若处于 `fallback`，系统正使用内部闪存。若在切换时断电，先检查 U 盘根目录下 `.mtk-migrate-*/previous/` 的旧 upper 和 work，不要盲目重复升级。脚本不会格式化 U 盘，也不会自动回刷旧固件。

### 动态 DNS

内置 OpenWrt 动态 DNS 客户端、服务商列表、阿里云扩展及 LuCI 中文界面。域名、AccessKey 和密钥在设备上设置，仓库不包含个人 DDNS 配置。请勿将路由器备份上传到仓库。

### Sing-Box 版本

每次手动生成构建计划时，从 [SagerNet](https://github.com/SagerNet/sing-box/releases/latest) 获取官方稳定版，使用 Linux ARM64 musl 包。版本、附件 ID 和 SHA-256 记录在 `build-info.json` 的 `stable_cores` 中。如果缺失匹配的稳定版或校验值，构建会停止。收集产物时检查核心版本、程序架构和 DDNS 软件包清单。

## 默认

- 管理：`192.168.2.2` · `root` / 空密码。保留配置升级时沿用原 LAN 地址。
- 无线：`ImmortalWrt` / `12345678` · US · 5G 160MHz（设备支持时）
- 界面：MaoFan（备选 bootstrap）· 简体中文
- 时区：Asia/Shanghai · 漫游：usteer · 802.11k/v/r（开源无线机型）

## 个人主线

从 2026 年 12 月 17 日起，每三天北京时间 03:17 检查一次。GitHub 每日唤醒日历任务，非检查日跳过。实际运行可能有排队延迟。以最近成功发布的插件指纹为准，首次对照构建 49191100765。跟踪 PassWall、MaoFan、EasyTier、AdGuard Home、SmartDNS、部分 LuCI 和 packages 目录（含 DDNS）、Sing-Box 稳定版以及 OpenClash 稳定版（USB 离线 IPK）。目录内容变化也会触发，内核和无线驱动仍固定。

同一检查周期会顺带监测上游 7DR7299 网卡/无线驱动源码（`padavanonly` PR #446 及主分支 `package/mtk/drivers`）和驱动补丁仓（`ahuangdadada` `patches/`）。检测到新提交时，自动在仓库创建或更新提醒 Issue（同一状态不重复打扰），不会自动盲换内核或无线驱动。

有变化才编译，校验通过后发布到 Releases。不会自动刷机。构建逐项比对最终 ITB 中的迁移脚本、LuCI 上传页面、主页链路查询和 PCE 模块。这些检查无法代替真机升级验证。请勿把路由器备份、密钥或订阅提交到仓库。

在 Actions 的 Build firmware 选择 main，勾选 check_updates_only 可模拟更新检测。validate_only 只验证源码、补丁和配置。手动构建需取消两项勾选。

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
- 本分支尚未经过真机测试。刷写前核对分区与恢复方式，备份内部配置和 U 盘。旧版 6.6.94 的内核模块不能直接复用，使用下方专用脚本可在原 U 盘上创建新系统的可写层。
- `recovery.itb` 用于恢复环境。首次登录请修改默认密码。

[padavan]: https://github.com/padavanonly/immortalwrt-mt798x-6.6/tree/07525c987cf7d91227c5223b1f8a9dac033c7580
