# PlayKit · 玩机工具箱

一个跑在控制台里的安卓玩机知识库与工具集。**1265 条实战条目、63 个分组**，涵盖 EDL 9008、fastboot、root、模块、反作弊、各平台刷机、分区详解、故障速查与错误码。

不联网、不收集数据、不自动执行。你按哪一条，它才做哪一条。

```
  PlayKit  玩机工具箱 · 1265 项

  ┌──────────────────────────────────────────────────────────────┐
  │ ⚠ 风 险 · 用了之后会怎样                                     │
  ├──────────────────────────────────────────────────────────────┤
  │ 解 BL        → 数据当场清空，失保，TEE 降级，检测掉级        │
  │ 刷错机型包   → 变砖，只能 9008 线刷或拆机直读                │
  │ ARB 降级     → 熔丝熔断，永久砖，售后也可能拒修              │
  └──────────────────────────────────────────────────────────────┘

   1  小米14 国行      5    houji 专档
   2  参考表          10    速查
   3  场景流程        10    换件/救砖/root
   ...
  61  开源资源        48    GitHub 仓库与用法
  62  9008 与玩机全知  50
  63  玩机全知       180    问题与做法
```

## 特性

- **按条数升序的分组**，从 5 条到 180 条，翻到哪一组都有内容
- **每条都有编号**（`12.03`），可以直达、搜索、导出
- **三种入口**：控制台 TUI、命令行 CLI、纯 JSON 数据（`capabilities.json`）
- **零依赖**：纯标准库，Windows 版自带嵌入式 Python
- **不联网**：没有网络请求，没有遥测
- **风险提示前置**：14 条"用了之后会怎样"红框常驻主菜单

## 快速开始

### Windows（免安装）

1. 从本仓库页面的 **Releases** 下载 `PlayKit_<版本>_Windows.zip`（已发布最新版 1.1.2）
2. 解压到任意目录（路径可含空格与中文）
3. 双击 `Start_PlayKit.bat`

> 首次启动会生成 `capabilities.json.pkl` 缓存，之后启动 < 0.2 秒。

### 源码运行（任意平台）

```bash
git clone https://github.com/N1990980/PlayKit.git
cd PlayKit
python3 playkit_tui.py
```

要求 Python 3.8+，只用标准库。

## 使用

### 控制台

| 按键 | 作用 |
|---|---|
| `1`–`63` | 进入分组 |
| `d` | 全部条目列表 |
| `i` | 设备与平台信息 |
| `t` | 切槽工具菜单 |
| `m` | 模块信息 |
| `x` | 附加工具（环境自检 / 备份清单 / 固件校验 / 只读侦察 / 报告导出） |
| `s` | 环境自检 |
| `q` | 退出 |

组内：`n` 下一页、`p` 上一页、`b` 返回、`12.03` 或 `12 3` 直达条目。

条目页：`e` 执行、`c` 复制全文、`b` 返回。

> `e` 只对真实可执行命令出现（1265 条中有 106 条）。会改动设备数据的命令（`flash`/`erase`/`format`/`set-active`）需要先按 `y` 确认。

### 命令行

```bash
python3 playkit_tui.py --stats                 # 组数 / 条目 / 字数
python3 playkit_tui.py --groups                # 列分组
python3 playkit_tui.py --list                  # 列全部条目
python3 playkit_tui.py --item 52.03            # 看某条全文
python3 playkit_tui.py --search 熔断            # 全文搜索
python3 playkit_tui.py --grep loader           # 只搜标题
python3 playkit_tui.py --hwid 8650             # 查高通 HWID
python3 playkit_tui.py --fw-list 固件.zip       # 列固件包内容（体积升序）
python3 playkit_tui.py --export md             # 导出 Markdown
python3 playkit_tui.py --env-check             # 环境与工具链就位检查
python3 playkit_tui.py --backups              # 本地备份镜像清单
python3 playkit_tui.py --fw-check 固件.zip [md5]  # 固件包 sha256/md5 校验
python3 playkit_tui.py --adb-scan             # 只读设备侦察（不写入）
python3 playkit_tui.py --report                # 导出环境与设备 Markdown 报告
```

### 免安装 exe 怎么用（PlayKit.exe）

`PlayKit.exe` 本质是改名后的 `python.exe`，所以**参数不能带横线**：`PlayKit.exe --auto` 会被
CPython 当成自己的未知选项，在程序启动前就拒掉。用下面的免横线形式，二者等价：
`PlayKit.exe auto` ⇔ `python playkit_tui.py --auto`。

```bat
PlayKit.exe                     :: 双击或直接运行 = 进控制台菜单
PlayKit.exe matrix              :: 打印全部条目
PlayKit.exe stats               :: 组数 / 条目 / 字数
PlayKit.exe groups              :: 列分组
PlayKit.exe list                :: 条目总表
PlayKit.exe item 1.1            :: 看某一条全文
PlayKit.exe grep 9008           :: 只搜标题
PlayKit.exe search 9008         :: 全文搜索
PlayKit.exe hwid 8650           :: 查握手库
PlayKit.exe device              :: 设备与工具链检测（输出 JSON，没设备也能跑）
PlayKit.exe env                 :: 工具链就位检查
PlayKit.exe backups             :: 本地备份清单
PlayKit.exe report              :: 导出 Markdown 报告
PlayKit.exe selfcheck           :: 生成隐藏自检脚本
PlayKit.exe fw-check X.zip      :: 固件包哈希校验
PlayKit.exe serve               :: 起本地网页界面
```

设备相关（同样是免横线）：

```bat
PlayKit.exe detect              :: 看型号 / 系统 / 当前槽
PlayKit.exe slot-status         :: 只看当前槽
PlayKit.exe scan                :: 只读侦察
PlayKit.exe diag                :: 诊断为什么切不过去
PlayKit.exe auto / auto-a / auto-b
PlayKit.exe enter-edl
PlayKit.exe to a                :: 或 PlayKit.exe to b via edl
PlayKit.exe dry-run             :: 只检查不写入
PlayKit.exe dump-gpt            :: 读 GPT
PlayKit.exe backup-part misc    :: 单分区备份
```

完整清单见包内 `CLI_REF.txt`。退出码：0 成功、1 参数/运行错误、2 无设备或文件不存在、3 设备不在 9008、4 写保护、5 回读不符已回滚。

切槽相关（`slot_tool.py`）：

```bash
python3 slot_tool.py --detect        # 看设备型号、系统版本、槽位
python3 slot_tool.py --slot-status   # 只看当前槽
python3 slot_tool.py --scan          # 只读体检：平台、分区表、槽位偏移
python3 slot_tool.py --diag          # 逐项诊断为什么切不过去
python3 slot_tool.py --auto-a        # 全自动切回 A 槽
python3 slot_tool.py --dump-gpt      # 读 GPT 落成文件
python3 slot_tool.py --backup-part misc   # 备份单个分区
```

完整参数见 [docs/CLI_REF.md](docs/CLI_REF.md)。

## 目录结构

```
PlayKit/
├── playkit_tui.py        # 控制台界面 + CLI 入口（约 1600 行）
├── slot_tool.py          # 切槽 / EDL / 备份（约 1550 行）
├── playkit.py            # 轻量 CLI + 本地 Web 界面
├── tools_extra.py        # 附加工具：环境自检 / 备份清单 / 固件校验 / 只读侦察 / 报告
├── version.py            # 版本号单一来源
├── sitecustomize.py      # Windows 双击启动钩子
├── capabilities.json     # 1265 条能力数据（唯一数据源）
├── hwid_table.json       # 高通 HWID 对照
├── devices.json          # 机型档案
├── Start_PlayKit.bat     # Windows 启动脚本
├── selfcheck.sh          # 设备端隐藏性自检
├── scripts/build_release.py  # 免安装发布包构建脚本
├── tests/                # 回归测试（121 项）
├── docs/                 # CLI 参考与风险说明
└── vendor/               # 第三方二进制的获取说明（不入库）
```

`capabilities.json` 是唯一数据源。想加条目，改这个文件即可，界面自动跟随。

## 数据格式

```json
{
  "id": "part",
  "name": "分区逐个详解",
  "items": [
    {
      "id": "part-001",
      "name": "boot",
      "cmd": "内核 +（Android 12 及以下的）ramdisk。刷错 → 黑屏或循环。"
    }
  ]
}
```

字段说明：

| 字段 | 必填 | 说明 |
|---|---|---|
| `id` | 是 | 全局唯一，格式 `<组id>-<三位序号>` |
| `name` | 是 | 条目名，显示在列表里 |
| `cmd` | 是 | 正文；若以真实命令开头，条目页会出现 `e` 键 |

组件型条目额外支持 `desc` / `need` / `risk` / `keys`，会被列表与详情页读取。

## 兼容性

| 项目 | 范围 |
|---|---|
| 操作系统 | Windows 10/11、Linux、macOS（TUI 与 CLI 跨平台） |
| Python | 3.8+（仅标准库） |
| 设备 | 高通 EDL 9008、MTK BROM、fastboot、adb |
| 终端 | 需要 UTF-8 与 ANSI；Windows 启动时自动 `chcp 65001` 并开启 VT |

Windows 上若终端不支持 VT，清屏会自动回落到 `cls`，功能不受影响。

## 开发

```bash
# 语法检查
python3 -m py_compile playkit_tui.py slot_tool.py playkit.py

# 回归测试（121 项，不需要真机）
python3 tests/verify.py

# 单条冒烟
python3 playkit_tui.py --item 1.1
```

测试用 `FAKE_STORE` + `FAKE_9008=1` 模拟设备，切槽与 EDL 流程在无设备环境也能跑通。

提交前请跑一遍 `tests/verify.py`，全绿再提 PR。

## 许可

**GPL-3.0**。完整文本见 [LICENSE](LICENSE)。

选 GPL 而不是 MIT，因为本项目打包了 [bkerler/edl](https://github.com/bkerler/edl)（GPL-3.0）。衍生分发需保持同一许可。

第三方组件与各自许可见 [THIRD-PARTY.md](THIRD-PARTY.md)。

## 致谢

- [bkerler/edl](https://github.com/bkerler/edl) — 高通 EDL 的实现基础
- [bkerler/mtkclient](https://github.com/bkerler/mtkclient) — MTK 侧参考
- [qualcomm/qdl](https://github.com/qualcomm/qdl) — Firehose 协议参考
- Android platform-tools（adb / fastboot）
- 以及 [开源资源](docs/OPEN-SOURCE.md) 里列出的所有项目

## 声明

本工具只做**读取、备份、刷写**这类操作，不包含任何绕过授权或破解付费内容的功能。

刷机会清空数据、失去保修、可能变砖。主菜单里那 14 条红字不是装饰，是这些操作真实的后果。动手前先备份 `persist` / `modemst` / `fsg`。