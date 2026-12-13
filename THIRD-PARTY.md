# 第三方组件与许可

本项目（PlayKit）以 **GPL-3.0** 发布，因为它包含或调用了下列 GPL 组件。

每一条都注明了：组件、版本、许可证、用途、来源。分发时请连同本文件一起提供。

---

## 一、纳入分发的组件

### 1. bkerler/edl

| 项 | 内容 |
|---|---|
| 版本 | 随包内 `edl/` 目录 |
| 许可证 | **GPL-3.0** |
| 用途 | 高通 EDL（Sahara / Firehose）读写与分区操作 |
| 来源 | https://github.com/bkerler/edl |
| 修改 | 未修改源码，仅作为子目录打包调用 |

> 这是本项目必须采用 GPL-3.0 的直接原因。

### 2. CPython 3.11（嵌入式发行版）

| 项 | 内容 |
|---|---|
| 版本 | 3.11（Windows embeddable） |
| 许可证 | **PSF-2.0**（Python Software Foundation License） |
| 用途 | Windows 免安装版的内嵌解释器 |
| 文件 | `python311.dll`、`python3.dll`、`python311.zip`、`*.pyd`、`LICENSE.txt` |
| 来源 | https://www.python.org/downloads/windows/ |

完整许可文本随包提供于 `LICENSE.txt`（PSF 原文）。

### 3. Android SDK Platform-Tools

| 项 | 内容 |
|---|---|
| 组件 | `adb.exe`、`fastboot.exe`、`AdbWinApi.dll`、`AdbWinUsbApi.dll` |
| 许可证 | **Apache-2.0** + Android SDK 条款 |
| 用途 | 设备通信与分区刷写 |
| 来源 | https://developer.android.com/tools/releases/platform-tools |

随包提供 `platform-tools/NOTICE.txt`（Google 原始声明）。

### 4. Python 依赖（随 edl 一起分发）

| 包 | 版本 | 许可证 | 用途 |
|---|---|---|---|
| colorama | 0.4.6 | BSD-3-Clause | 终端颜色 |
| passlib | 1.9.6 | BSD | 密码哈希（edl 内部用） |
| pyserial | 3.x | BSD | 串口通信 |
| pyusb | 1.x | BSD-3-Clause | USB 设备访问 |
| pycryptodomex | 3.24.2 | Public Domain + BSD-2-Clause | 加解密（loader 校验） |
| docopt | 0.6.2 | MIT | edl 的命令行解析 |

以上均随 `edl/libs/` 与 `edl/libs_win/` 分发，各自的 `LICENSE` / `LICENSE.rst` / `METADATA` 保留在原位，未做修改。

---

## 二、仅作参考、未纳入分发的项目

下列项目**没有**打包进发行物，只在 `docs/OPEN-SOURCE.md` 里作为资料索引列出。使用它们需自行遵守各自许可。

| 项目 | 许可证 | 说明 |
|---|---|---|
| qualcomm/qdl | BSD-3-Clause | 高通官方 Firehose 工具 |
| bkerler/mtkclient | GPL-3.0 | MTK BROM 工具 |
| shomykohai/penumbra | MIT | Rust 版 MTK 工具 |
| ssut/payload-dumper-go | Apache-2.0 | OTA payload 提取 |
| vm03/payload_dumper | GPL-2.0 | OTA payload 提取（Python） |
| skylot/jadx | Apache-2.0 | DEX 反编译 |
| iBotPeaches/Apktool | Apache-2.0 | APK 反编译 |
| frida/frida | wxWindows Library Licence | 动态插桩 |
| sensepost/objection | GPL-3.0 | Frida 封装 |
| snake-4/Zygisk-Assistant | GPL-3.0 | root 隐藏模块 |
| twrpdtgen/twrpdtgen | GPL-3.0 | TWRP 设备树生成 |
| Genymobile/scrcpy | Apache-2.0 | 投屏控制 |

---

## 三、许可兼容性说明

```
PlayKit（GPL-3.0）
├── bkerler/edl             GPL-3.0        ✓ 兼容（同许可）
├── CPython 3.11            PSF-2.0        ✓ 兼容（PSF 允许并入 GPL 作品）
├── platform-tools          Apache-2.0     ✓ 兼容（Apache-2.0 → GPL-3.0 单向兼容）
├── colorama / passlib /
│   pyserial / pyusb        BSD            ✓ 兼容
├── pycryptodomex           PD + BSD-2     ✓ 兼容
└── docopt                  MIT            ✓ 兼容
```

结论：整体以 GPL-3.0 发布，所有组件许可均兼容。

---

## 四、再分发时的义务

若你分发本项目的二进制或修改版，需要：

1. 附上本项目 `LICENSE`（GPL-3.0 全文）
2. 附上本文件 `THIRD-PARTY.md`
3. 附上 `LICENSE.txt`（PSF）与 `platform-tools/NOTICE.txt`（Android）
4. 附上 `edl/` 目录内各依赖的原始许可文件
5. 若修改了 `bkerler/edl` 的源码，需一并提供修改后的源码

---

## 五、本项目自身

```
PlayKit · 玩机工具箱
Copyright (C) 2026 PlayKit contributors

本程序是自由软件：你可以依据自由软件基金会发布的
GNU 通用公共许可证第 3 版（或你选择的任何更新版本）的条款
重新发布和/或修改它。

本程序基于"有用"的目的分发，但不提供任何担保，
甚至不包含适销性或特定用途适用性的默示担保。
详见 GNU 通用公共许可证。

你应该已经收到一份 GNU 通用公共许可证的副本。
如果没有，见 <https://www.gnu.org/licenses/>。
```