# -*- coding: utf-8 -*-
"""PlayKit 附加工具：环境自检、备份清单、固件校验、只读侦察、信息报告。

全部只使用 Python 标准库；只读操作，不改动设备数据。
被 playkit_tui / playkit 调用，函数返回结构化结果，展示由上层负责。
"""
import glob
import hashlib
import json
import os
import platform
import subprocess
import sys
import time

_NFLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0

APP_DIR = os.path.dirname(os.path.abspath(__file__))


def _tool(name):
    """内置 platform-tools 优先，其次 PATH。返回可执行路径或空串。"""
    base = os.path.join(APP_DIR, "platform-tools")
    exts = (".exe",) if os.name == "nt" else ("",)
    for ext in exts:
        cand = os.path.join(base, name + ext)
        if os.path.exists(cand):
            return cand
    return __import__("shutil").which(name) or __import__("shutil").which(name + ".exe") or ""


def _run(cmd, timeout=20):
    """跑外部命令，返回 {rc, out, err}；捕获所有异常。"""
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                            creationflags=_NFLAGS)
        return {"rc": p.returncode, "out": (p.stdout or "").strip(),
                "err": (p.stderr or "").strip()}
    except FileNotFoundError:
        return {"rc": 127, "out": "", "err": "找不到命令：%s" % (cmd[0] if cmd else "")}
    except subprocess.TimeoutExpired:
        return {"rc": 124, "out": "", "err": "超时 %ds" % timeout}
    except Exception as ex:
        return {"rc": 1, "out": "", "err": str(ex)}


# ---------------- 环境 / 依赖就位检查 ----------------

def env_check():
    """检查本机运行环境与工具链就位情况。"""
    edl = ""
    for cand in (os.path.join(APP_DIR, "edl", "edl_run.py"),
                 os.path.join(APP_DIR, "edl", "edl.py"),
                 os.path.join(os.getcwd(), "edl", "edl.py")):
        if os.path.exists(cand):
            edl = cand
            break
    tools = {
        "adb": _tool("adb"),
        "fastboot": _tool("fastboot"),
        "edl": edl,
    }
    missing = [n for n, p in tools.items() if not p]
    # loader 搜索目录（脚本目录、工作目录、PLAYKIT_LOADER_DIR）
    loader_dirs = [APP_DIR, os.getcwd(), os.environ.get("PLAYKIT_LOADER_DIR", "")]
    loaders = []
    for d in loader_dirs:
        if d and os.path.isdir(d):
            loaders += glob.glob(os.path.join(d, "**", "*.elf"), recursive=True)
            loaders += glob.glob(os.path.join(d, "**", "*.melf"), recursive=True)
            loaders += glob.glob(os.path.join(d, "**", "*.fhprg*.bin"), recursive=True)
    return {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "os": platform.system(),
        "tools": tools,
        "missing": missing,
        "loaders": sorted(set(loaders)),
        "loader_count": len(set(loaders)),
    }


# ---------------- 本地备份镜像清单 ----------------

_BACKUP_EXT = (".img", ".bin", ".elf", ".melf", ".elf.melf")


def list_backups(workdir=None):
    """扫描目录下的备份镜像，返回大小 / 时间 / 短哈希清单。"""
    workdir = workdir or APP_DIR
    rows = []
    for ext in _BACKUP_EXT:
        for f in glob.glob(os.path.join(workdir, "**", "*" + ext), recursive=True):
            if os.path.isfile(f):
                st = os.stat(f)
                rows.append({
                    "name": os.path.basename(f),
                    "path": f,
                    "size": st.st_size,
                    "mtime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(st.st_mtime)),
                })
    rows.sort(key=lambda r: r["mtime"], reverse=True)
    for r in rows:
        r["size_kb"] = round(r["size"] / 1024, 1)
    return rows


# ---------------- 固件包哈希校验 ----------------

def _hash_file(path, algo, block=1 << 20):
    h = hashlib.new(algo)
    with open(path, "rb") as f:
        while True:
            b = f.read(block)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def fw_check(path, expect_md5=None):
    """计算固件包 sha256 / md5，可选与给定 md5 比对。"""
    if not os.path.exists(path):
        return {"ok": False, "err": "文件不存在：%s" % path}
    sha = _hash_file(path, "sha256")
    md5 = _hash_file(path, "md5")
    res = {
        "ok": True,
        "name": os.path.basename(path),
        "size": os.path.getsize(path),
        "size_mb": round(os.path.getsize(path) / 1048576, 2),
        "sha256": sha,
        "md5": md5,
        "match": None,
    }
    if expect_md5:
        res["match"] = md5.lower() == expect_md5.lower()
    return res


# ---------------- 只读 ADB 侦察（不改动设备） ----------------

def adb_scan():
    """通过 adb 只读读取设备基本信息；不执行任何写操作。"""
    adb = _tool("adb")
    if not adb:
        return {"ok": False, "err": "没有 adb，无法侦察：把 platform-tools 放好后再试"}

    def prop(key):
        r = _run([adb, "shell", "getprop", key], 15)
        return r["out"].strip()

    dev = _run([adb, "devices"], 15)
    lines = [l for l in dev["out"].splitlines()[1:] if l.strip()]
    if not lines:
        return {"ok": False, "err": "设备未连接（adb devices 为空）：开 USB 调试并授权"}

    model = prop("ro.product.model")
    device = prop("ro.product.device")
    release = prop("ro.build.version.release")
    increment = prop("ro.build.version.incremental")
    mod = prop("ro.product.mod_device")
    slot = prop("ro.boot.slot_suffix")

    pkgs = _run([adb, "shell", "pm", "list", "packages", "-3"], 20)
    third = [p.replace("package:", "") for p in pkgs["out"].splitlines() if p.strip()]

    fg = ""
    w = _run([adb, "shell", "dumpsys", "window", "windows"], 15)
    for ln in w["out"].splitlines():
        if "mCurrentFocus" in ln or "mFocusedApp" in ln:
            fg = ln.strip()
            break

    return {
        "ok": True,
        "device": device,
        "model": model,
        "mod_device": mod,
        "android": release,
        "incremental": increment,
        "slot": slot or "未知",
        "third_packages": sorted(third),
        "third_count": len(third),
        "foreground": fg,
    }


# ---------------- 机型档案 ----------------

def load_devices():
    p = os.path.join(APP_DIR, "devices.json")
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def match_device(scan):
    """按侦察结果匹配 devices.json 机型档案。"""
    db = load_devices()
    if not isinstance(scan, dict) or not scan.get("ok"):
        return None
    dev = (scan.get("device") or "").lower()
    mod = (scan.get("mod_device") or "").lower()
    for key, info in db.items():
        if key in dev or key in mod:
            return {"key": key, **info}
    return None


# ---------------- 信息报告导出 ----------------

def export_report(outdir=None):
    """汇总环境 / 设备 / 机型 / 备份，落一份 Markdown 报告。返回路径。"""
    outdir = outdir or APP_DIR
    env = env_check()
    scan = adb_scan()
    dev = match_device(scan)
    backups = list_backups(APP_DIR)

    lines = []
    lines.append("# PlayKit 环境与设备报告\n")
    lines.append("- 导出时间：%s" % time.strftime("%Y-%m-%d %H:%M:%S"))
    lines.append("- Python：%s｜系统：%s" % (env["python"], env["platform"]))
    lines.append("")

    lines.append("## 工具链就位")
    for n, p in env["tools"].items():
        lines.append("- %s：%s" % (n, p or "缺失"))
    if env["missing"]:
        lines.append("- 缺项：%s" % "、".join(env["missing"]))
    lines.append("- 本地 loader：%d 个" % env["loader_count"])
    lines.append("")

    if scan.get("ok"):
        lines.append("## 设备")
        for k, label in (("model", "型号"), ("device", "设备代号"),
                         ("mod_device", "定制代号"), ("android", "安卓版本"),
                         ("increment", "版本号"), ("slot", "槽位")):
            lines.append("- %s：%s" % (label, scan.get(k, "—")))
        lines.append("- 第三方应用：%d 个" % scan["third_count"])
        if dev:
            lines.append("")
            lines.append("## 机型档案")
            lines.append("- %s（%s）" % (dev.get("name", ""), dev.get("platform", "")))
            lines.append("- EDL：%s｜通道：%s" % (dev.get("edl", "—"), dev.get("via", "—")))
            lines.append("- 备注：%s" % dev.get("why", dev.get("loader", "—")))
    else:
        lines.append("## 设备")
        lines.append("- %s" % scan.get("err", "未连接"))

    lines.append("")
    lines.append("## 本地备份（%d）" % len(backups))
    for b in backups[:50]:
        lines.append("- %s（%.1f KB，%s）" % (b["name"], b["size_kb"], b["mtime"]))

    ts = time.strftime("%Y%m%d_%H%M%S")
    out = os.path.join(outdir, "PlayKit_report_%s.md" % ts)
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return out
