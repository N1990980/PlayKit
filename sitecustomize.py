# -*- coding: utf-8 -*-
"""启动钩子：双击 PlayKit.exe 直接进入控制台界面（不打开浏览器）。"""
import os, sys, traceback

BASE = os.path.dirname(os.path.abspath(sys.executable))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

# edl 源码与随包纯 Python 依赖目录（若存在则加入导入路径）
for _sub in ("edl", os.path.join("edl", "wheels")):
    _p = os.path.join(BASE, _sub)
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.append(_p)

_done = False


def boot():
    global _done
    if _done:
        return
    _done = True
    try:
        import playkit_tui
        args = sys.argv[1:]
        if args:
            # 带参数时按 CLI 跑，跑完直接退（PlayKit.exe --item 9.2 这样用）
            # 注意：不能用 raise SystemExit，site 阶段抛出会被 CPython 当成
            # site 初始化失败，打出 Fatal Python error。用 os._exit 干净退出。
            rc = playkit_tui.main(args)
            try:
                sys.stdout.flush()
                sys.stderr.flush()
            except Exception:
                pass
            os._exit(rc if isinstance(rc, int) else 0)
        playkit_tui.main([])
    except SystemExit:
        raise
    except Exception:
        traceback.print_exc()
        try:
            input("\n启动失败，按回车退出…")
        except Exception:
            pass


if not os.environ.get("PLAYKIT_NOBOOT"):
    boot()
