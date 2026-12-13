# 开源资源清单

工具箱里「开源资源」组（48 条）的完整列表。

数据来自 GitHub API 实时查询，star 数为查询时数值。

| 仓库 | ★ | 说明 |
|---|---|---|
| [`bkerler/edl`](https://github.com/bkerler/edl) | 2770 Python | 高通 EDL 开源实现：Sahara/Firehose/Streaming/Diag。 装：pip install -e . → edl --loader=xxx printgpt PlayKit 内置的 edl 就是这 |
| [`qualcomm/qdl`](https://github.com/qualcomm/qdl) | 485 C | 高通官方开源 qdl：只做 Firehose 刷写，跨平台（Linux/macOS 好用）。 编译：meson build && ninja，依赖 libusb。 |
| [`alephsecurity/firehorse`](https://github.com/alephsecurity/firehorse) | 418 Python | 研究 Firehose 协议的框架（含漏洞利用与 fuzz）。 看它怎么构造 XML 命令，比自己读 edl.py 快。 |
| [`bkerler/mtkclient`](https://github.com/bkerler/mtkclient) | 1718 Python | MTK 全能工具：BROM/Preloader 读写、解锁、刷机。 命令：mtk printgpt / r <part> / w <part> / rf（全盘） |
| [`shomykohai/penumbra`](https://github.com/shomykohai/penumbra) | 556 Rust | Rust 写的 MTK 刷机工具，比 mtkclient 快，依赖少。 适合批量。 |
| [`ssut/payload-dumper-go`](https://github.com/ssut/payload-dumper-go) | 3674 Go | OTA payload.bin 提取，并发解压。 playkit 的 --fw-list 就是给这类包看的。 |
| [`vm03/payload_dumper`](https://github.com/vm03/payload_dumper) | 1804 Python | 老牌 payload 提取，支持 diff 包。 遇到 go 版解不出的包用它。 |
| [`5ec1cff/payload-dumper`](https://github.com/5ec1cff/payload-dumper) | 850 Python | 另一套实现，处理大包稳。 |
| [`skylot/jadx`](https://github.com/skylot/jadx) | 52301 Java | DEX → Java 反编译，可读性最好。 --deobf 反混淆，-e 导出 gradle 工程。 |
| [`iBotPeaches/Apktool`](https://github.com/iBotPeaches/Apktool) | 27579 Java | APK 反编译（资源 + smali），重打包。 改包后必重签（apksigner）。 |
| [`niklashigi/apk-mitm`](https://github.com/niklashigi/apk-mitm) | 5157 Node | 自动给 APK 打网络配置补丁（允许用户证书），免 root 抓包。 改完要重签。 |
| [`frida/frida`](https://github.com/frida/frida) | 23232 | 动态插桩。Android 上 push frida-server 或嵌 gadget。 frida-ps -Uai 列应用，frida -U -f <pkg> -l s.js 注入。 |
| [`sensepost/objection`](https://github.com/sensepost/objection) | 9562 Python | Frida 封装，一条命令关 pinning/root 检测。 objection -g <pkg> explore → android sslpinning disable |
| [`Genymobile/scrcpy`](https://github.com/Genymobile/scrcpy) | 157236 C | 投屏控制（本工具箱也内置思路）。--otg 走 USB 主机模式免 ADB。 |
| [`snake-4/Zygisk-Assistant`](https://github.com/snake-4/Zygisk-Assistant) | 2703 | Zygisk 隐藏模块，KSU/Magisk/APatch 通用。 比 Shamiko 更激进（隐藏更多路径与属性）。 |
| [`awesome-android-root/awesome-android-root`](https://github.com/awesome-android-root/awesome-android-root) | 6806 | root 应用与模块的索引清单。找模块先看这个，别乱装来源不明的。 |
| [`MMRLApp/MMRL`](https://github.com/MMRLApp/MMRL) | 2306 Kotlin | 第三方 Magisk 模块管理器（官方 App 砍掉的功能它补）。 支持仓库订阅。 |
| [`Fox2Code/FoxMagiskModuleManager`](https://github.com/Fox2Code/FoxMagiskModuleManager) | 2200 Kotlin | 另一个模块管理器，支持在线仓库。 |
| [`siavash79/PixelXpert`](https://github.com/siavash79/PixelXpert) | 2444 | Pixel 专属功能解锁（Xposed+Magisk 混合）。 非 Pixel 机型有类似项目。 |
| [`Kingsman44/Pixelify`](https://github.com/Kingsman44/Pixelify) | 1918 | 把 Pixel 特性移植到其他机型（相机/相册/录音）。 |
| [`twrpdtgen/twrpdtgen`](https://github.com/twrpdtgen/twrpdtgen) | 911 Python | 从 boot/recovery 镜像自动生成 TWRP 设备树。 省掉手写 BoardConfig 的功夫。 |
| [`bkerler/dump_avb_signature`](https://github.com/bkerler/dump_avb_signature) | 67 Python | 导出 AVB 签名结构，看 vbmeta 到底签了什么。 |
| [`Interested-Deving-1896/BlacksmithOS`](https://github.com/Interested-Deving-1896/BlacksmithOS) | 8 | AVB 重签脚本合集（签名 boot/vbmeta）。 自编译 ROM 打签名用得上。 |
| [`MisterZtr/LineageOS_gsi`](https://github.com/MisterZtr/LineageOS_gsi) | 594 | LineageOS GSI 构建脚本（Treble 机型通用）。 刷 GSI 前先看它的兼容列表。 |
| [`Verlintas/NOIR`](https://github.com/Verlintas/NOIR) | 3890 Python | 用 adb 扫应用的权限、上报端点、数据流向。 审计自己装的 App 用。 |
| [`APKLab/APKLab`](https://github.com/APKLab/APKLab) | 4091 | VS Code 里的 APK 逆向工作台（整合 apktool/jadx）。 |
| [`zinja-coder/jadx-ai-mcp`](https://github.com/zinja-coder/jadx-ai-mcp) | 3104 Java | 给 jadx 挂 MCP，用 AI 辅助读反编译代码。 |
| [`rhythmcache/payload-dumper-gui`](https://github.com/rhythmcache/payload-dumper-gui) | 122 | payload 提取的图形界面（Windows/Android），不用记命令。 |
| [`codefl0w/mtkclient-windows-installer`](https://github.com/codefl0w/mtkclient-windows-installer) | 160 | mtkclient 的 Windows 一键装（省掉 python 环境折腾）。 |
| [`mino-ali/Xiaomi-MTK-Bootloader-Unlock`](https://github.com/mino-ali/Xiaomi-MTK-Bootloader-Unlock) | 34 | 小米 MTK 机型的 LK 解锁脚本。版本敏感，先看 issue。 |
| [`strongtz/edl-ng`](https://github.com/strongtz/edl-ng) | 149 Rust | 现代重写的 EDL 工具，命令行更友好。 |
| [`KaliRootSuperUser/EDL`](https://github.com/KaliRootSuperUser/EDL) | 10 | 多平台刷机工具（Qualcomm EDL + MTK BROM 合一）。 |
| [`ABDO10DZ/devtical`](https://github.com/ABDO10DZ/devtical) | 9 | 底层设备编程工具链（研究向）。 |
| [`AgentFabulous/xiaomi_mtk_brom_experiments`](https://github.com/AgentFabulous/xiaomi_mtk_brom_experiments) | 19 | 小米 MTK BROM 实验记录（研究价值 > 实用价值）。 |
| [`itz-termux-dev/MTKClient-NoRoot-Termux`](https://github.com/itz-termux-dev/MTKClient-NoRoot-Termux) | 16 | 在 Termux 里跑 mtkclient（免 root 部分功能）。 |
| [`Aditya1404Sal/wasmdroid`](https://github.com/Aditya1404Sal/wasmdroid) | 1476 | 浏览器里跑 Android（LineageOS 24 / wasm）。纯好玩。 |
| [`techlore/plexus`](https://github.com/techlore/plexus) | 705 | de-Googled 设备的应用兼容性查询（装 GSI 前查能不能用）。 |
| [`TheGammaSqueeze/GammaOS`](https://github.com/TheGammaSqueeze/GammaOS) | 561 | LineageOS 分支（Anbernic 掌机）。移植参考。 |
| [`mateusseiboth/android_device_pc_x86_64`](https://github.com/mateusseiboth/android_device_pc_x86_64) | 609 | LineageOS 的 x86_64 PC 设备树（在 PC 上跑 Android）。 |
| [`rajmani7584/Payload-Dumper-Android`](https://github.com/rajmani7584/Payload-Dumper-Android) | 472 | 手机上直接抽 payload（不用电脑）。 |
| [`rcmiku/Payload-Dumper-Compose`](https://github.com/rcmiku/Payload-Dumper-Compose) | 1013 Kotlin | 给 OTA URL 直接抽镜像（连着网就能拿）。 |
| [`youyim/Signing-boot-images`](https://github.com/youyim/Signing-boot-images) | 8 | AVB 签名 boot 镜像的最小示例（读代码最快懂流程）。 |
| [`embetrix/meta-avb`](https://github.com/embetrix/meta-avb) | 7 | Yocto 层的 AVB/dm-verity 集成（做定制系统用）。 |
| [`xXDaYtOoNaMeNXx/samsung-android-mtp-tft-unlock-tool-2026-ranoven`](https://github.com/xXDaYtOoNaMeNXx/samsung-android-mtp-tft-unlock-tool-2026-ranoven) | 176 | 三星 MTP/TFT 维护工具（第三方，慎用）。 |
| [`thefirefox12537/qctools_tff`](https://github.com/thefirefox12537/qctools_tff) | 142 | 高通设备解锁与刷写工具（第三方）。 |
| [`aniketlab/DriverHub`](https://github.com/aniketlab/DriverHub) | 75 | 开源 Android USB 驱动安装器 + 内置 scrcpy。 |
| [`dlenski/tetherback`](https://github.com/dlenski/tetherback) | 165 | 通过 adb 备份设备（含 tether 配置）。 |
| [`timvisee/apbf`](https://github.com/timvisee/apbf) | 149 | 通过 TWRP 爆破图案锁（研究向）。 |

---

## 怎么选

| 需求 | 推荐 |
|---|---|
| 高通 9008 刷机 | `bkerler/edl`（本工具内置）、`qualcomm/qdl` |
| MTK 刷机 | `bkerler/mtkclient`、`shomykohai/penumbra` |
| 提取官方包镜像 | `ssut/payload-dumper-go` |
| 反编译 APK | `skylot/jadx`、`iBotPeaches/Apktool` |
| 抓 HTTPS | `niklashigi/apk-mitm` + `frida` + `objection` |
| 隐藏 root | `snake-4/Zygisk-Assistant` |
| 找 Magisk 模块 | `awesome-android-root`、`MMRLApp/MMRL` |
| 做 TWRP | `twrpdtgen/twrpdtgen` |
| 审计自己装的 App | `Verlintas/NOIR` |

## 注意

- 清单里所有项目**都没有打包进本工具**，只有 `bkerler/edl` 是例外（在 `edl/` 目录，见 [THIRD-PARTY.md](../THIRD-PARTY.md)）
- 各自的许可证不同，商用或再分发前请自行核对
- star 数会变，这里只是查询时的快照
