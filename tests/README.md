# 测试

## 跑

```bash
python3 tests/verify.py
```

不需要真机、不需要联网、不需要 edl。

## 覆盖范围

121 项：

| 类别 | 数量 | 内容 |
|---|---|---|
| 主界面 | 3 | 主菜单、全列表、设备页 |
| 分组 | 63 | 每组都能进、首条能打开 |
| t 菜单 | 15 | t→0 到 t→17 各子功能 |
| 条目页 | 12 | 可执行条目抽样 + 编号/复制/执行键 |
| CLI | 20 | 全部参数含边界（越界、缺参、非法格式） |
| 端到端 | 3 | 假设备切槽 / 写保护拦截 / 假成功回滚 |
| 渲染 | 3 | 行宽、乱码、Traceback |
| 其他 | 2 | 模块页、自检页 |

## 跳过项

缺 `edl/` 时，14 项与 EDL 相关的用例会标 `SKIP:缺edl`（不算失败）。

把 [bkerler/edl](https://github.com/bkerler/edl) 放到 `edl/` 后重跑，这 14 项就会执行：

```bash
git clone --depth 1 https://github.com/bkerler/edl.git edl
python3 tests/verify.py
```

## 假设备原理

`tests/fixtures/` 里有两套东西：

```
fake_edl.py            用目录模拟 edl 的 read/write/printgpt
device_store/*.img     模拟设备分区（misc、boot_a/b、init_boot_a/b、vbmeta_a/b）
```

配合环境变量：

```bash
FAKE_STORE=tests/fixtures/device_store \
FAKE_9008=1 \
PLAYKIT_LOADER_DIR=tests/_work \
python3 slot_tool.py --auto-a --edl tests/fixtures/fake_edl.py
```

`device_store/misc.img` 的 offset 2048 起 32 字节是槽位标记，测试会改写它来模拟不同初始状态。

## 加用例

```python
cli("--item 越界", ["--item", "99.9"], ("没有第",), want=2)
tui("组 5", "5\n1\nb\nb\nq\n", ("5.01",))
```

与 edl 有关的加 `need_edl=True`：

```python
cli("--dump-gpt", ["--dump-gpt"], ("没找到 loader",), need_edl=True)
```
