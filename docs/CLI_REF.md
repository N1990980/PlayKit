# CLI 参考

所有功能都能从命令行调用，不需要进入控制台。

## 〇、调用形式（先看这条）

| 入口 | 写法 | 例 |
|---|---|---|
| 免安装包 | 命令**不带横线** | `PlayKit.exe auto`、`PlayKit.exe matrix` |
| 源码版轻量 CLI | `python playkit.py <命令>` | `python playkit.py matrix` |
| 源码版 TUI / 切槽 | 带横线的开关 | `python playkit_tui.py --auto`、`python slot_tool.py --auto` |

> 下面各节表格里的 `--xxx` 都是**开关名**，不是 exe 的写法：`PlayKit.exe --auto` 一定失败（`PlayKit.exe` 本质是 python.exe，CPython 会先把 `--auto` 当成自己的选项拒掉，命令根本到不了程序里）。exe 下请写成 `PlayKit.exe auto`（与 `--auto` 等价）。

## 一、零交互全自动（最常用）

| 命令 | 作用 |
|---|---|
| `--auto` | 读当前槽，自动切到另一个，全程免填 |
| `--auto-a` | 全自动切回 A 槽 |
| `--auto-b` | 全自动切到 B 槽 |
| `--enter-edl` | 自动把设备推进 9008（adb / fastboot 两条路） |
| `--slot-status` | 只看当前在哪个槽 |
| `--detect` | 看设备型号、系统版本、槽位 |

## 二、只读侦察

| 命令 | 作用 |
|---|---|
| `--scan` | 看平台、分区名、槽位偏移（不写任何东西） |
| `--diag` | 逐项诊断为什么切不过去 |
| `--deep` | 诊断时 reset 并复读，查 bootloader 是否回退 |
| `--prepare` | 自动找 loader、生成 vbmeta、读分区表 |
| `--test-loader X` | 拿指定 loader 试能不能用 |

## 三、知识库查询

| 命令 | 作用 |
|---|---|
| `--stats` | 组数 / 条目 / 正文字数 / 平均每条 |
| `--groups` | 列分组（序号、名称、条数） |
| `--list` | 列全部条目（编号 + 标题） |
| `--item 52.03` | 看某条全文（编号格式 `组.条`） |
| `--search 熔断` | 全文搜索，输出组.条 + 组名 + 标题 + 命中位置 |
| `--grep loader` | 只搜标题 |
| `--export md` | 导出成 Markdown |
| `--export json` | 导出成 JSON |
| `--hwid 8650` | 查高通 HWID 对照 |
| `--fw-list 固件.zip` | 列固件包内文件，体积升序（小在上） |

## 四、分区表与单分区备份

| 命令 | 作用 |
|---|---|
| `--dump-gpt` | 读 GPT，落 `gpt_YYYYmmdd_HHMMSS.txt` |
| `--backup-part misc` | 单独备份一个分区（misc / boot_a / …） |
| `--rollback X.img` | 回滚指定分区的备份 |

> `--backup-part` 的参数只接受 `[A-Za-z0-9_.-]`，不含路径分隔符。

## 五、退出码

| 码 | 含义 |
|---|---|
| `0` | 成功 |
| `1` | 一般错误 |
| `2` | 参数错误 / 缺依赖 / 前置条件不满足 |
| `124` | 外部命令超时 |

## 六、环境变量

| 变量 | 作用 |
|---|---|
| `PLAYKIT_NO_CACHE` | 关掉 capabilities 与设备探测缓存 |
| `NO_COLOR` | 关闭颜色输出 |
| `PLAYKIT_LOADER_DIR` | 指定 loader 搜索目录 |
| `FAKE_9008=1` | 测试用：假装 9008 在线 |
| `FAKE_STORE=<dir>` | 测试用：用目录模拟设备分区 |
| `FAKE_FAIL_WRITE=1` | 测试用：模拟写失败 |

## 七、slot_tool.py 完整参数

```bash
python3 slot_tool.py --detect           # 看型号、系统版本、槽位
python3 slot_tool.py --slot-status      # 只看当前槽
python3 slot_tool.py --scan             # 只读体检
python3 slot_tool.py --diag             # 逐项诊断
python3 slot_tool.py --deep             # 诊断时 reset 并复读
python3 slot_tool.py --auto             # 智能：读当前槽，切到另一个
python3 slot_tool.py --auto-a           # 全自动切回 A
python3 slot_tool.py --auto-b           # 全自动切到 B
python3 slot_tool.py --to a --via edl   # 指定目标与通道（auto/fastboot/edl）
python3 slot_tool.py --prepare          # 找 loader、生成 vbmeta、读分区表
python3 slot_tool.py --enter-edl        # 自动推进 9008
python3 slot_tool.py --dump-gpt         # 读 GPT 落成文件
python3 slot_tool.py --backup-part misc # 备份单分区
python3 slot_tool.py --rollback boot_a_20261213.img
python3 slot_tool.py --test-loader prog_firehose_ddr.elf
```

通用参数：

| 参数 | 说明 |
|---|---|
| `--loader X.elf` | 指定 loader（默认按目录搜索） |
| `--memory ufs\|emmc` | 存储类型（默认 ufs） |
| `--edl PATH` | 指定 edl 可执行文件 |
| `--workdir DIR` | 镜像读写的工作目录 |
| `--dry-run` | 只打印要做什么，不动设备 |
| `--force` | 跳过部分前置检查 |
| `--no-reset` | 不自动 reset 复位设备 |

## 八、TUI 按键

| 按键 | 作用 |
|---|---|
| `1`–`63` | 进入分组 |
| `d` | 全部条目列表 |
| `i` | 设备与平台信息 |
| `t` | 切槽工具菜单（t→0 到 t→17） |
| `m` | 模块信息 |
| `s` | 环境自检 |
| `q` | 退出 |

组内：`n` 下一页、`p` 上一页、`b` 返回、`12.03` 或 `12 3` 直达。

条目页：`e` 执行、`c` 复制全文、`b` 返回、`q` 退出。

> 会改动设备数据的命令（`flash`/`erase`/`format`/`set-active`）需要先按 `y` 确认。