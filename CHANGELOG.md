# 更新日志

格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [1.1.3] - 2026-12-26

### 修复

- **`to a` / `to b` 在无 fastboot 设备时白等 100 秒以上**：`fastboot_slot()` 直接连发两条 `fastboot getvar`（各 60 秒超时），设备不在 BL 时代价是 120 秒，
  CLI 看起来就是「卡住」。现在先跑 `fastboot devices`（20 秒），没有设备立即返回 `None`，按原逻辑落到 EDL 分支并给出「× 9008 不在线」提示（真机实测 3.01 秒、rc=2）
- **真机上 13 条 loader / EDL 命令集体「点了没反应」**：`slot_tool.auto_loaders()` 把每个盘根（`C:\`、`F:\`…）当成搜索根，对每个根执行 `glob.glob(rp, "**", recursive=True)`，
  而 40 秒预算只在每换一个根时检查一次——进了 C 盘那一轮就变成不可中断的全盘遍历（实测 `auto_loaders()` 超过 100 秒不返回）。
  所有要 loader 的命令都先走 `_ldr()` → `auto_loaders()`，于是 `deep` / `auto` / `to` / `via` / `rollback` / `dump-gpt` / `backup-part` / `enter-edl` / `dry-run` / `no-reset` / `force` 全部假死。
  改为 `os.walk` 逐目录检查预算（可随时中断）、盘根只浅扫 3 层（`DRIVE_ROOT_DEEP`）、跳过 `Windows` / `Program Files` / `AppData` / `node_modules` 等大目录
- 无设备时不再白跑一遍 loader 搜索：`dump-gpt` / `backup-part` 先判 `device_present()` 再找 loader，并统一以退出码 2 + 「× 9008 不在线：插线进 EDL 再试」返回
- **`auto` / `auto-a` / `auto-b` / `to` / `rollback` 推不进 9008 后还起 edl 空等**：手机在 adb 但 BL 拒绝 `reboot edl` 时，流程不看 9008 是否在线就起 edl 跑 `printgpt`（120 秒超时），试 loader 最多 6 份 × 120 秒、回滚写分区 300 秒。
  现在 `do_switch` 第①步、试 loader 循环前、`do_rollback` 都先判 `device_present()`，不在线即返回 2 并说明「当前模式：adb，先跑 --enter-edl」（真机实测 `deep`/`rollback`/`dry-run` 从 30 秒超时降到 2.7 秒，`auto` 保留合法的 25 秒等待后 rc=2 退出）
- **界面页脚 `foot()` 非交互调用无限等待**：`input("回车返回")` 未做终端判断，脚本 / 重定向 / `stdin=NUL` 调用时一直阻塞，`matrix` / `list` 等页面因此超时。
  非 TTY 时直接返回，EOF / Ctrl-C 也不再抛栈
- **`--grep` / `--hwid` 漏敲关键词时裸取参抛 `IndexError`**：`argv[index + 1]` 未判越界，缺参时被启动钩子包成「启动失败：list index out of range」rc=3。
  与 `--search` / `--item` / `--fw-list` 既有口径对齐，补缺参守卫：rc=2 并打印用法提示（云端边界抽查发现，66 条用例均带关键词故未暴露）
- **`detect` 在无终端时退出码 3**：`foot()` 的 `input()` 读到 EOF 抛 `EOFError`，被启动钩子的 `except BaseException` 兜住并 `os._exit(3)`，表现为「看一眼就报错」。随 `foot()` 修复，现在返回 0

### 新增

- `playkit.py` 补齐 9 个纯查询子命令：`stats` / `groups` / `list` / `item` / `grep` / `search` / `hwid` / `fw-list` / `export`。此前这些只存在于界面（`playkit_tui.py --stats` 等），
  源码版按 `CLI_REF.txt` 写的 `python playkit.py stats` 会直接 `invalid choice` 退出；现在两个入口共用同一份实现，输出逐字一致
- 新增自动化跑测脚本 `scripts/run_audit.py`：从 `CLI_REF.txt` + argparse 子命令 + TUI 开关 + 免横线别名表合并出全部命令，逐条执行并统计可用率，产出 `results.json`

### 变更

- `docs/CLI_REF.md` 开头补「调用形式」小节：免安装包用不带横线的 `PlayKit.exe auto`，带横线的 `--xxx` 只属于 `playkit_tui.py` / `slot_tool.py`。此前该文档各节只写 `--auto` 这类开关名，README 又把它当「完整参数」链过去，exe 用户照抄 `PlayKit.exe --auto` 必被 CPython 拒掉
- `README.md` 修正「可执行条目」条数：旧写 106 条，按 TUI 运行时口径（`exec_lines(cmd)` 抽出 ≥1 条合法 adb/fastboot/edl 命令）实测为 216 条
- 全量跑测口径：66 条命令，可用率从 84.8%（56/66）提升到 100%（66/66）；`--memory ufs` 等 EDL 类命令在源码目录（不带 `edl/`）下以 rc=2「找不到 edl」退出，按设备类口径计为通过，exe 包内自带 `edl/`

## [1.1.2] - 2026-12-25

### 修复

- **`playkit.py device` 永久卡死**：`run_cmd` 用 `shell=True`，超时只杀 cmd 外壳，真正的 `fastboot.exe` 变成孤儿进程继续占着管道；且无设备时仍执行 `fastboot getvar current-slot`，无限打印 `< waiting for any device >`。改为列表参数直接调用、带 `CREATE_NO_WINDOW`、超时整组结束，且只在 `fastboot devices` 有输出时才查槽位
- `playkit_tui.py`、`slot_tool.py` 同类 `shell=True` 调 PowerShell 的写法一并改为列表调用，避免`shel​l`下路径带空格或中文被拆断
- **exe 版 `PlayKit.exe <子命令>` 不能跑**：启动钩子把任何参数都丢给控制台界面，`PlayKit.exe matrix` 会进菜单并抛 `EOFError`。现改为按参数分流：已知子命令交给 CLI、`.py` 脚本用 runpy 跑、`--xx` 开关交给界面
- 无参数且标准输入不是终端（管道 / 重定向）时，不再进菜单，改为打印命令行用法后退出
- 补齐 exe 包内缺失的 `version.py`、`BUILD_INFO.json`、`tools_extra.py` 与 `env/backups/report/fw-check` 四个子命令，使 exe 与源码版能力一致
- 移除包内两个空 `__pycache__` 目录
- 新增**不带横线的命令别名**：`PlayKit.exe auto / slot-status / detect / list / item 8.19 / grep 9008 / stats / hwid 8650` 等，共 30 个（`PlayKit.exe --auto` 这种写法被 CPython 在启动前拒掉，从来跑不通，现在有等价写法）
- `CLI_REF.txt` 按实际可用形式重写：原文档通篇是 `PlayKit.exe --xxx`，逐条都跑不起来
- exe 包内的 `capabilities.json` 是旧数据（64 组 / 1258 条），与 zip、仓库（63 组 / 1265 条）不一致，已同步
- `--detect` 面板把随包的 `edl/edl_run.py` 误报成「缺」，已修

## [1.1.1] - 2026-12-25

### 修复

- `playkit.py matrix` 崩溃：知识库有 53 组没有 `note` 字段、条目普遍没有 `need`/`cmd`，原代码硬取键触发 `KeyError`，改为防御式取值（`g.get("note", "")` 等），修复后 64 组 / 1258 条完整打印
- 打包脚本 `scripts/build_release.py` 增加 edl 兼容修补：把 `seriallib.py` 的 `from types import ModuleType` 提到首次使用之前（上游 master 现成缺陷，导入即 `NameError`），并把被扁平化的 `edlclient/edl.py` 符号链接还原为真实副本

## [1.1.0] - 2026-12-13

### 新增

- **知识库扩充至 1265 条**（63 组），补充备份迁移、安全红线、工具链就位、只读侦察、固件校验、分区用途、故障排查等条目
- **附加工具模块**（`tools_extra.py`）：环境自检、本地备份清单、固件包 sha256/md5 校验、只读设备侦察、环境与设备 Markdown 报告导出
- TUI 主菜单新增 `x` 附加工具入口；CLI 新增 `--env-check` `--backups` `--fw-check` `--adb-scan` `--report`
- `playkit.py` Web 界面同步附加工具卡片与 `/api/extra` 接口
- 版本号统一由 `version.py` 单一来源导出；补充 `requirements.txt`（本体零依赖）与 `requirements-edl.txt`（edl 依赖清单）
- 免安装发布包构建脚本 `scripts/build_release.py`：组装嵌入式 CPython、platform-tools、bkerler/edl 与纯 Python 依赖并压 zip

### 已知限制

- 免安装包内置纯 Python 依赖；C 扩展重依赖（lxml / capstone / keystone-engine / paramiko / Exscript / pycryptodomex）未随包分发，需在有 CPython 编译能力的环境 `pip install -r requirements-edl.txt`
- 切槽与 EDL 流程仍以 `FAKE_STORE` + `FAKE_9008=1` 模拟测试，未接真机
- 高通免授权补丁只对部分早期芯片有效，8 Gen 1 之后基本失效

## [1.0.0] - 2026-12-13

首个公开版本。

### 新增

- **63 个分组、1249 条玩机条目**，按条数升序排列（5 → 180）
- 控制台 TUI：分组浏览、组内分页（27 条/页）、条目页 `e` 执行 / `c` 复制
- CLI：`--stats` `--groups` `--list` `--item` `--search` `--grep` `--hwid` `--fw-list` `--export`
- 切槽工具（`slot_tool.py`）：`--detect` `--slot-status` `--scan` `--diag` `--auto-a/b` `--dump-gpt` `--backup-part`
- 主菜单**鲜红风险框**：14 条"操作 → 后果"
- 高通 HWID 对照表（`hwid_table.json`）
- 机型档案（`devices.json`）
- 121 项回归测试（`tests/verify.py`），不需要真机

### 性能

- 清屏改 ANSI 序列，不再 fork `cmd.exe`（Windows 每次省 150–400 ms）
- 设备检测加 4 秒 TTL 缓存（Windows 上 PowerShell 查询从 300 ms–3 s 降到 0.02 ms）
- 平台识别加 5 秒 TTL 缓存
- `capabilities.json` 首次解析后落 pickle（mtime+size 校验），二次加载约 2 ms
- `--scan` / `--diag` 在无法确认设备时用 12 秒超时，不再白等 45 秒
- 启动时后台预热缓存，切页无感

### 修复

- `--item` 越界 / 非数字格式 → 由 Traceback 改为友好提示并返回 2
- `--search` 缺关键词 → 同上
- `--rollback ""` 空路径 → 原来会落回 TUI 卡住，改为用法提示
- `--export` 未知格式 → 原来静默导出 json，改为拒绝
- `--backup-part` **路径穿越**：`../../etc/passwd` 会写到上层目录 → 加分区名白名单
- `--backup-part ""` 空值 → 原来继续走流程，改为拦截
- `--memory` 非法值 → 加 `choices` 限制
- `PlayKit.exe --item 9.2` 参数被吞 → `sitecustomize.py` 改为支持 argv
- 从 site 阶段 `raise SystemExit` 触发 `Fatal Python error` → 改 `os._exit()`
- 组页详情是另一份内联实现（缺编号/复制/执行）→ 改为统一调用 `item()`
- `wid()` 把框线（`─│┌┐`）当双宽 → 改按 `unicodedata.east_asian_width`
- 两条 `shell=True` 收敛为参数列表

### 已知限制

- Windows 未在真机验证（ANSI 清屏 / `CREATE_NO_WINDOW` / `chcp` 按 API 实现）
- 切槽与 EDL 流程用 `FAKE_STORE` + `FAKE_9008=1` 模拟，未接真机
- 高通免授权补丁只对部分早期芯片有效，8 Gen 1 之后基本失效
