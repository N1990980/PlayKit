# 贡献指南

## 提 Issue

- **加条目**：说明想要的分组、条目名、正文。正文要写"怎么做"与"做错了会怎样"，一句话的不收。
- **报 Bug**：附 `python3 tests/verify.py` 的输出、Python 版本、系统。
- **改行为**：先说清为什么要改，别直接提 PR。

## 提 PR

### 1. 环境

```bash
python3 --version    # 3.8+
python3 -m py_compile playkit_tui.py slot_tool.py playkit.py
```

### 2. 必须跑通的检查

```bash
python3 tests/verify.py      # 121 项，全绿才算过
```

提交前确认：

```text
[ ] tests/verify.py 全绿
[ ] py_compile 无报错
[ ] 新增条目在 capabilities.json 里，id 全局唯一
[ ] 条目正文 >= 20 字，且写了后果或边界
[ ] 没有硬编码绝对路径
[ ] 没有引入第三方依赖（本项目只用标准库）
```

### 3. 加条目的格式

```json
{
  "id": "part-025",
  "name": "metadata",
  "cmd": "加密元数据（FBE 的 key 引用）。与 userdata 配对。\n清 metadata 不清 userdata → 开机解密失败、循环。"
}
```

要求：

- `id`：`<组id>-<三位序号>`，不能与现有重复
- `name`：不超过 12 个显示宽度（中文算 2）
- `cmd`：可用 `\n` 分行；单行不超过 96 显示宽度
- 不要把命令硬编码成"必定成功"，写清前提与失败表现

加完跑一次：

```bash
python3 playkit_tui.py --stats          # 条目数变了
python3 playkit_tui.py --item <组>.<条>  # 能打开
```

### 4. 代码风格

- 只用标准库
- 4 空格缩进，行宽 <= 96
- 函数写 docstring（一句话说清做什么）
- 异常不要裸 `except:`；已知可忽略的用 `except Exception:` 加一行注释说明为什么
- 不引入 `shell=True`，用参数列表

### 5. Commit 信息

```
feat(data): 加 12 条 分区逐个详解
fix(tui): 组页编号补零对齐
perf(load): capabilities 加 pickle 缓存
docs: 补 CLI_REF 统计与备份两节
```

前缀：`feat` / `fix` / `perf` / `refactor` / `docs` / `test` / `chore`。

## 不接受的改动

- 引入非标准库依赖
- 加联网、遥测、自动更新
- 把"命令"写成会自动执行的
- 正文只写一句话、不写后果
- 修改 `bkerler/edl` 源码却不提供修改说明（GPL 要求）

## 许可

提交即表示同意以 GPL-3.0 授权你的贡献。不要提交与 GPL-3.0 不兼容的代码。
