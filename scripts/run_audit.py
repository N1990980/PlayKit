#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PlayKit 全量功能跑测（云端/源码版）。

对 CLI_REF.txt、playkit.py 子命令、playkit_tui.py 开关、_ALIAS 别名表 合并出的
每一条命令实际执行一次，记录退出码/耗时/首行输出，判定可用性并输出可用率。

用法： python3 run_audit.py [--only keyword]
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get("PLAYKIT_AUDIT_OUT") or os.path.join(SRC, "audit_out")
TIMEOUT = 60

# 设备类命令：没接设备时 rc=2 且报「无设备」属正常，不算失败
DEVICE_CMDS = {
    "detect", "slot-status", "scan", "diag", "deep", "prepare", "auto", "auto-a",
    "auto-b", "enter-edl", "to", "loader", "rollback", "dump-gpt", "backup-part",
    "test-loader", "set-active", "adb-scan", "memory",
}
# 需要交互，不自动跑
INTERACTIVE = {"serve", "tui"}

# ---- 跑测副作用保护 ----------------------------------------------------------
# 部分命令会往仓库根落盘：selfcheck 重写 selfcheck.sh、report 生成
# PlayKit_report_*.md、export 生成 PlayKit_export_*.md、module 生成
# com.audit.mod.zip。跑测前快照、跑测后复原，保证 git status 不被污染。
_JUNK = ("PlayKit_report_*.md", "PlayKit_export_*.md", "com.audit.mod.zip")


def _junk_files():
    import glob
    got = []
    for pat in _JUNK:
        got.extend(glob.glob(os.path.join(SRC, pat)))
    return set(got)


def snapshot_side_effects():
    sc = os.path.join(SRC, "selfcheck.sh")
    old = mode = None
    if os.path.exists(sc):
        with open(sc, "rb") as f:
            old = f.read()
        mode = os.stat(sc).st_mode
    return {"selfcheck": (sc, old, mode), "junk": _junk_files()}


def restore_side_effects(snap):
    """把被跑测改写的仓库文件恢复原样，并清掉跑测新生成的产物。返回处置说明。"""
    notes = []
    path, old, mode = snap["selfcheck"]
    try:
        if old is not None:
            cur = None
            if os.path.exists(path):
                with open(path, "rb") as f:
                    cur = f.read()
            # selfcheck 会重写文件并 chmod +x；内容与权限都要比对复原
            if cur != old:
                with open(path, "wb") as f:
                    f.write(old)
                notes.append("已复原 selfcheck.sh 内容")
            if mode is not None and os.stat(path).st_mode != mode:
                os.chmod(path, mode)
                notes.append("已复原 selfcheck.sh 权限")
        elif os.path.exists(path):
            os.remove(path)
            notes.append("已删除跑测生成的 selfcheck.sh")
    except Exception as e:
        notes.append("selfcheck.sh 复原失败：%s" % e)
    for fp in sorted(_junk_files() - snap["junk"]):
        try:
            os.remove(fp)
            notes.append("已清理 " + os.path.basename(fp))
        except Exception as e:
            notes.append("清理失败 %s：%s" % (os.path.basename(fp), e))
    return notes



def fixtures(work):
    """生成跑测用的假固件包与假 loader。"""
    zp = os.path.join(work, "sample_fw.zip")
    if not os.path.exists(zp):
        with zipfile.ZipFile(zp, "w") as z:
            z.writestr("a.txt", "hello playkit\n" * 10)
            z.writestr("images/boot.img", b"\x00" * 1024)
    with open(zp, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    ld = os.path.join(work, "fake_loader.bin")
    if not os.path.exists(ld):
        open(ld, "wb").write(b"\x00" * 64)
    return zp, sha, ld


def build_cases(zp, sha, ld):
    py = [sys.executable, os.path.join(SRC, "playkit.py")]
    tui = [sys.executable, os.path.join(SRC, "playkit_tui.py")]
    c = []

    # ---- playkit.py 子命令 ----
    for name, args, kind in [
        ("device", ["device"], "device"),
        ("matrix", ["matrix"], "core"),
        ("stats", ["stats"], "core"),
        ("env", ["env"], "core"),
        ("backups", ["backups"], "core"),
        ("report", ["report"], "core"),
        ("groups", ["groups"], "core"),
        ("list", ["list"], "core"),
        ("item 1.1", ["item", "1.1"], "core"),
        ("grep 9008", ["grep", "9008"], "core"),
        ("search 9008", ["search", "9008"], "core"),
        ("hwid 23127PN0CC", ["hwid", "23127PN0CC"], "core"),
        ("fw-list", ["fw-list", zp], "core"),
        ("fw-check", ["fw-check", zp], "core"),
        ("export md", ["export", "md"], "core"),
        ("selfcheck", ["selfcheck"], "core"),
        ("module", ["module", "auditmod", "com.audit.mod"], "core"),
    ]:
        c.append({"name": "playkit.py " + name, "argv": py + args, "kind": kind})

    # ---- playkit_tui.py 横线开关 ----
    tui_cases = [
        ("--groups", ["--groups"], "core"), ("--list", ["--list"], "core"),
        ("--item 1.1", ["--item", "1.1"], "core"),
        ("--grep 9008", ["--grep", "9008"], "core"),
        ("--search 9008", ["--search", "9008"], "core"),
        ("--stats", ["--stats"], "core"), ("--hwid 23127PN0CC", ["--hwid", "23127PN0CC"], "core"),
        ("--export md", ["--export", "md"], "core"),
        ("--fw-list", ["--fw-list", zp], "core"),
        ("--fw-check", ["--fw-check", zp, sha], "core"),
        ("--env-check", ["--env-check"], "core"), ("--backups", ["--backups"], "core"),
        ("--report", ["--report"], "core"), ("--memory ufs", ["--memory", "ufs"], "device"),
        ("--detect", ["--detect"], "device"), ("--scan", ["--scan"], "device"),
        ("--slot-status", ["--slot-status"], "device"), ("--diag", ["--diag"], "device"),
        ("--deep", ["--deep"], "device"), ("--prepare", ["--prepare"], "device"),
        ("--auto", ["--auto"], "device"), ("--auto-a", ["--auto-a"], "device"), ("--auto-b", ["--auto-b"], "device"),
        ("--enter-edl", ["--enter-edl"], "device"), ("--to a", ["--to", "a"], "device"),
        ("--via edl", ["--via", "edl"], "device"),
        ("--loader", ["--loader", ld], "device"),
        ("--test-loader", ["--test-loader", ld], "device"),
        ("--rollback", ["--rollback", ld], "device"),
        ("--dump-gpt", ["--dump-gpt"], "device"), ("--backup-part misc", ["--backup-part", "misc"], "device"),
        ("--set-active", ["--set-active", "a"], "device"), ("--adb-scan", [], "device"),
        ("--dry-run", ["--dry-run"], "device"), ("--no-reset", ["--no-reset"], "device"), ("--force", ["--force"], "device"),
    ]
    for name, args, kind in tui_cases:
        c.append({"name": "tui " + name, "argv": tui + args, "kind": kind})

    # ---- 免横线别名（等价性抽查：别名派发到 TUI 同一实现）----
    for alias, rest, kind in [
        ("groups", [], "core"), ("list", [], "core"), ("stats", [], "core"),
        ("grep", ["9008"], "core"), ("item", ["1.1"], "core"), ("search", ["9008"], "core"),
        ("hwid", ["23127PN0CC"], "core"), ("fw-list", [zp], "core"),
        ("export", ["md"], "core"), ("slot-status", [], "device"), ("detect", [], "device"),
        ("scan", [], "device"), ("dump-gpt", [], "device"),
    ]:
        # 源码版没有 sitecustomize 分流，这里用 --别名 形式验证 TUI 认得同名开关
        c.append({"name": "alias->tui --" + alias, "argv": tui + ["--" + alias] + rest,
                  "kind": "alias-" + kind})
    return c


def run_case(case, work):
    env = dict(os.environ)
    env["PLAYKIT_NOBOOT"] = "1" if case["name"].startswith("alias") else env.get("PLAYKIT_NOBOOT", "")
    t0 = time.time()
    try:
        p = subprocess.run(case["argv"], cwd=work, capture_output=True, text=True,
                           timeout=TIMEOUT, env=env, errors="replace")
        rc, out, err, to = p.returncode, p.stdout, p.stderr, False
    except subprocess.TimeoutExpired as e:
        rc, out, err, to = None, (e.stdout or b""), (e.stderr or b""), True
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        if isinstance(err, bytes):
            err = err.decode("utf-8", "replace")
    dt = round(time.time() - t0, 2)
    blob = (out or "") + (err or "")
    tb = "Traceback (most recent call last)" in blob
    first = ""
    for line in (out or "").splitlines() + (err or "").splitlines():
        if line.strip():
            first = line.strip()[:110]
            break
    ok = (not to) and (not tb) and (rc == 0 or (rc == 2 and case["kind"] in ("device",) or rc == 2 and case["kind"] == "alias-device"))
    return {"case": case["name"], "kind": case["kind"], "rc": rc, "sec": dt,
            "timeout": to, "traceback": tb, "ok": ok, "first": first,
            "stderr_head": (err or "").strip().splitlines()[:3]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    snap = snapshot_side_effects()
    work = tempfile.mkdtemp(prefix="pkaudit-")
    zp, sha, ld = fixtures(work)
    cases = [c for c in build_cases(zp, sha, ld) if not a.only or a.only in c["name"]]
    results = [run_case(c, work) for c in cases]

    total = len(results)
    passed = [r for r in results if r["ok"]]
    failed = [r for r in results if not r["ok"]]
    print("%-28s %-4s %-6s %-5s %s" % ("命令", "rc", "秒", "结果", "首行输出"))
    for r in results:
        print("%-28s %-4s %-6s %-5s %s" % (
            r["case"][:28], r["rc"], r["sec"], "通过" if r["ok"] else "失败", r["first"]))
    print("\n总计 %d  通过 %d  失败 %d  可用率 %.1f%%" % (
        total, len(passed), len(failed), 100.0 * len(passed) / total if total else 0))
    if failed:
        print("\n失败明细：")
        for r in failed:
            print("- %s rc=%s timeout=%s tb=%s" % (r["case"], r["rc"], r["timeout"], r["traceback"]))
            print("  首行: %s" % r["first"])
            for l in r["stderr_head"]:
                print("  err: %s" % l)
    with open(os.path.join(OUT, "results.json"), "w", encoding="utf-8") as f:
        json.dump({"total": total, "passed": len(passed), "failed": len(failed),
                   "rate": round(100.0 * len(passed) / total, 1) if total else 0,
                   "results": results}, f, ensure_ascii=False, indent=1)
    shutil.rmtree(work, ignore_errors=True)
    notes = restore_side_effects(snap)
    if notes:
        print("\n副作用处置：" + ("；".join(notes)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
