#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""假 edl：用 device_store/ 目录模拟设备分区，供切槽脚本离线实测。"""
import os, sys, shutil

STORE = os.environ.get("FAKE_STORE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "device_store")
PARTS = ("misc", "boot_a", "boot_b", "init_boot_a", "init_boot_b", "vbmeta_a", "vbmeta_b")

args = [a for a in sys.argv[1:] if not a.startswith("--")] or ["help"]
if args and args[0] in ("--loader",):
    args = args[1:]
cmd = args[0] if args else "help"


def p(x):
    return os.path.join(STORE, x + ".img")


if cmd == "printgpt":
    print("Number  Start (sector)  Last (sector)   Name")
    for i, n in enumerate(("boot_a", "boot_b", "misc", "init_boot_a", "vbmeta_a")):
        print("  %d       %8d        %8d     %s" % (i + 1, 100 + i * 10, 109 + i * 10, n))
    sys.exit(0)

if cmd == "r" and len(args) >= 3:
    src, dst = p(args[1]), args[2]
    if not os.path.exists(src):
        print("ERROR: no partition %s" % args[1], file=sys.stderr)
        sys.exit(1)
    shutil.copy(src, dst)
    sys.exit(0)

if cmd == "w" and len(args) >= 3:
    src, dst = args[2], p(args[1])
    if os.environ.get("FAKE_FAIL_WRITE"):
        print("NAK: write protected", file=sys.stderr)
        sys.exit(1)
    if os.environ.get("FAKE_NOOP_WRITE"):
        sys.exit(0)   # 假装成功但不写入，用于测回读校验
    shutil.copy(src, dst)
    sys.exit(0)

if cmd == "reset":
    print("reset ok")
    sys.exit(0)

print("fake edl: 未知命令 %r" % cmd, file=sys.stderr)
sys.exit(2)
