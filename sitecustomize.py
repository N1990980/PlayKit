# -*- coding: utf-8 -*-
"""启动钩子：双击 PlayKit.exe 进控制台界面；带参数则按命令行跑。

入口分流规则（exe 版唯一分流点，直接跑 python 的源码版不受影响）：
  1. 第一个参数是已知子命令（matrix / device / env / ...）→ 交给 playkit.py 的 CLI
  2. 第一个参数是 .py 脚本 → 用 runpy 直接跑那个脚本
  3. 第一个参数是 TUI 自己的开关（--stats / --item / --groups ...）→ 交给 TUI
  4. 没有参数 → 进交互菜单；若标准输入不是终端（管道/重定向），
     不进菜单，直接给命令行提示后退出，避免 "EOF when reading a line" 崩栈
"""
import os
import sys

BASE = os.path.dirname(os.path.abspath(sys.executable))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

# edl 源码与随包纯 Python 依赖目录（若存在则加入导入路径）
for _sub in ("edl", os.path.join("edl", "wheels")):
    _p = os.path.join(BASE, _sub)
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.append(_p)

_done = False

# playkit.py 注册的子命令（与 argparse 保持一致）
_SUBCMDS = ("device", "matrix", "module", "selfcheck", "env",
            "backups", "report", "fw-check", "serve")

# 不带横线的命令别名 → TUI / slot_tool 的原开关。
# 为什么需要：PlayKit.exe 是 python.exe，CPython 在 site 阶段之前就把 --xxx 当成
# 自己的未知选项拒掉，所以 `PlayKit.exe --auto` 永远跑不起来；改叫 `PlayKit.exe auto`。
_ALIAS = {
    "auto": "--auto", "auto-a": "--auto-a", "auto-b": "--auto-b",
    "enter-edl": "--enter-edl", "slot-status": "--slot-status",
    "detect": "--detect", "scan": "--scan", "diag": "--diag", "deep": "--deep",
    "prepare": "--prepare", "test-loader": "--test-loader",
    "to": "--to", "via": "--via", "loader": "--loader",
    "rollback": "--rollback", "dry-run": "--dry-run",
    "no-reset": "--no-reset", "force": "--force",
    "list": "--list", "groups": "--groups", "grep": "--grep",
    "item": "--item", "hwid": "--hwid", "stats": "--stats",
    "search": "--search", "fw-list": "--fw-list", "export": "--export",
    "dump-gpt": "--dump-gpt", "backup-part": "--backup-part",
}


def _raw_argv():
    """取真正的命令行参数。

    PlayKit.exe 其实是改名后的 python.exe：敲 `PlayKit.exe matrix` 时 CPython 会把
    "matrix" 当成脚本名塞进 sys.argv[0]，于是 sys.argv[1:] 为空、分流失效。
    这里直接读 Windows 命令行原文再拆，拿到的才是用户真正敲的参数。
    注意：ctypes 必须显式声明 restype，否则返回的指针被截成 32 位，读取时越界崩溃。
    """
    if os.name == "nt":
        try:
            import ctypes
            k32 = ctypes.windll.kernel32
            k32.GetCommandLineW.restype = ctypes.c_wchar_p
            k32.GetCommandLineW.argtypes = []
            cmd = k32.GetCommandLineW()
            n = ctypes.c_int(0)
            sh = ctypes.windll.shell32
            sh.CommandLineToArgvW.argtypes = [ctypes.c_wchar_p,
                                              ctypes.POINTER(ctypes.c_int)]
            sh.CommandLineToArgvW.restype = ctypes.POINTER(ctypes.c_wchar_p)
            ptr = sh.CommandLineToArgvW(cmd, ctypes.byref(n))
            if ptr:
                vals = [ptr[i] for i in range(n.value)]
                k32.LocalFree(ctypes.cast(ptr, ctypes.c_void_p))
                if vals:
                    return vals[1:]          # 丢掉 exe 自身
        except Exception:
            pass
    return list(sys.argv[1:])


def _flush():
    for f in (sys.stdout, sys.stderr):
        try:
            f.flush()
        except Exception:
            pass


def boot():
    global _done
    if _done:
        return
    _done = True
    try:
        args = _raw_argv()
        first = args[0] if args else ""

        # 1 / 2. 命令行形态：已知子命令，或显式脚本名
        if first and (first.lower() in _SUBCMDS or first.lower().endswith(".py")):
            if first.lower().endswith(".py") and first.lower() not in _SUBCMDS:
                import runpy
                script = first if os.path.isabs(first) else os.path.join(BASE, first)
                if os.path.exists(script):
                    sys.argv = [script] + args[1:]
                    runpy.run_path(script, run_name="__main__")
                    _flush()
                    os._exit(0)
                print("  找不到脚本：%s" % script)
                _flush()
                os._exit(2)
            import playkit
            sys.argv = ["playkit.py"] + list(args)   # 固定 prog，避免 usage 里出现叠字
            rc = playkit.main(args)
            _flush()
            os._exit(rc if isinstance(rc, int) else 0)

        import playkit_tui

        # 4. 无参数且非终端 → 不进菜单（防止管道下 EOFError）
        if not args and not sys.stdin.isatty():
            print("  PlayKit 玩机工具箱（命令行模式）")
            print("  用法：PlayKit.exe <子命令>     例：PlayKit.exe matrix")
            print("  子命令：%s" % " / ".join(_SUBCMDS))
            print("  只查数据：PlayKit.exe playkit_tui.py --stats / --detect / --groups")
            print("  进菜单：直接双击 PlayKit.exe")
            _flush()
            os._exit(2)

        # 3. 别名命令（不带横线）→ 还原成 TUI 的开关
        if first and first.lower() in _ALIAS:
            args = [_ALIAS[first.lower()]] + list(args[1:])

        # 4. TUI 自己的开关，或没有参数 → 控制台界面
        rc = playkit_tui.main(args)
        _flush()
        os._exit(rc if isinstance(rc, int) else 0)
    except SystemExit as e:
        # argparse 校验失败、TUI 主动 sys.exit：都不能在 site 阶段抛出去，
        # 否则 CPython 会打出 "Fatal Python error: init_import_site"
        code = getattr(e, "code", 0)
        _flush()
        os._exit(code if isinstance(code, int) else (0 if code is None else 1))
    except BaseException as e:
        # 绝不落到 Python 交互提示符（>>>），那对双击启动的人等于卡死
        try:
            sys.stderr.flush()
        except Exception:
            pass
        print()
        print("  启动失败：%s" % e)
        print()
        if "unicodedata" in str(e):
            print("  原因：缺 unicodedata.pyd（Python 嵌入版少带了标准库扩展）")
            print("  处理：从 https://www.python.org/downloads/windows/ 下载")
            print("        Windows embeddable package (64-bit)，把 unicodedata.pyd")
            print("        放进程序目录即可。")
        else:
            import traceback as _tb
            _tb.print_exc()
        print()
        print("  按回车退出…")
        try:
            input()
        except Exception:
            pass
        _flush()
        os._exit(3)


if not os.environ.get("PLAYKIT_NOBOOT"):
    boot()
