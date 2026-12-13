# vendor/ —— 第三方二进制与代码

**这些不放进 git 仓库。** 原因是体积（约 43 MB）与许可管理（各自独立授权）。

需要完整可运行版本时，按下面的说明放到对应位置。

---

## 1. 高通 EDL（必需，`edl/` 目录）

**来源**：https://github.com/bkerler/edl
**许可**：GPL-3.0

```bash
git clone --depth 1 https://github.com/bkerler/edl.git edl
```

或者下载 release zip 解到 `edl/`。

需要额外装（edl 依赖）：

```bash
pip install pyusb pyserial pycryptodomex colorama passlib docopt
```

**放好后验证**：

```bash
python3 slot_tool.py --diag     # 应该出现"诊断结果"，而不是"× 找不到 edl"
```

Windows 免安装版已经内置了 `edl/` 与全部依赖（在 `edl/libs_win/`）。

---

## 2. Android Platform-Tools（必需，`platform-tools/` 目录）

**来源**：https://developer.android.com/tools/releases/platform-tools
**许可**：Apache-2.0 + Android SDK 条款

解压后把 `adb`、`adb.exe`、`fastboot`、`fastboot.exe`、`AdbWinApi.dll`、`AdbWinUsbApi.dll`、`NOTICE.txt` 放进 `platform-tools/`。

**放好后验证**：

```bash
python3 playkit_tui.py --detect
```

> 不想下载也能开发：`tests/verify.py` 会自动生成假的 `adb`/`fastboot` 用于测试。

---

## 3. CPython 嵌入式版（仅 Windows 打包需要）

**来源**：https://www.python.org/downloads/windows/ → "Windows embeddable package (64-bit)"
**许可**：PSF-2.0

解压到打包目录根，把 `python.exe` 改名为 `PlayKit.exe`。

需要的文件：

```
PlayKit.exe  python311.dll  python3.dll  python311.zip  python311._pth
_ctypes.pyd  _hashlib.pyd  _socket.pyd  _ssl.pyd  select.pyd
libcrypto-3.dll  libssl-3.dll  libffi-8.dll
sitecustomize.py
```

> `python311._pth` 里要有 `.` 与 `python311.zip`，且 `import site` 那行保留（否则
> `sitecustomize.py` 不会被加载，双击不会进界面）。

---

## 4. 打包命令

```bash
# 1. 把本仓库源码拷进打包目录
# 2. 放入 edl/、platform-tools/、python 嵌入式版
# 3. 压缩
zip -r -9 PlayKit_工具箱_Windows.zip PlayKit/
```

生成单文件自解压 bat 的做法见 `scripts/make_bat.py`（可选，非必需）。

---

## 目录约定

```
PlayKit/
├── edl/                 ← 从 bkerler/edl 获取（GPL-3.0）
├── platform-tools/      ← 从 Google 获取（Apache-2.0）
├── python311*.dll 等    ← 从 python.org 获取（仅 Windows，PSF-2.0）
└── （本项目自身文件）
```

放入后 `PlayKit/` 目录约 43 MB。全部组件许可兼容 GPL-3.0，可以一起分发，
但必须附带 [THIRD-PARTY.md](../THIRD-PARTY.md) 里列出的所有许可文件。