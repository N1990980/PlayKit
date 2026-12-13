#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PlayKit 全量自验收：所有界面入口 + 所有 CLI + 条目页抽样 + 渲染检查。"""
import json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
APP = ROOT                      # 源码根目录就是程序目录
PY = sys.executable
ENV = {**os.environ, "NO_COLOR": "1", "TERM": "dumb", "COLUMNS": "120"}
W = 68
results = []

# 第三方二进制/代码不在源码仓库里（见 vendor/README.md）。
# 缺 edl 时，与 edl 相关的用例标 SKIP，不算失败。
EDL_OK = os.path.exists(os.path.join(APP, "edl", "edl_run.py")) or \
         any(os.path.exists(os.path.join(APP, "edl", n))
             for n in ("edl.py", "edl.bat"))

FAKE = {
 "adb": '''#!/usr/bin/env python3
import sys
a=sys.argv[1:]
if not a or a[0]=="devices":
    print("List of devices attached"); print("HOUJI1234\tdevice product:houji model:23127PN0CC")
elif a[0]=="get-state": print("device")
elif a[0]=="shell":
    q=" ".join(a[1:]); m={"ro.boot.slot_suffix":"_a","ro.product.model":"23127PN0CC","ro.build.version.release":"16","ro.build.version.incremental":"OS3.0.307.0.WNCCNXM","ro.product.mod_device":"houji","ro.product.device":"houji"}
    print(next((v for k,v in m.items() if k in q), "OK"))
elif a[0]=="push": print("1 file pushed")
''',
 "fastboot": '''#!/usr/bin/env python3
import json,os,sys
ST=os.path.join(os.environ.get("TEMP") or os.environ.get("TMP") or "/tmp", "fb_live.json")
d=json.load(open(ST)) if os.path.exists(ST) else {"slot":"a","unlocked":"yes"}
a=sys.argv[1:]
if not a or a[0]=="devices": print("HOUJI1234\tfastboot")
elif a[0]=="getvar":
    k=a[1] if len(a)>1 else ""
    print({"current-slot":"current-slot: %s"%d["slot"],"unlocked":"unlocked: %s"%d["unlocked"]}.get(k,"%s: ok"%k),file=sys.stderr)
elif a[0].startswith("--set-active="):
    d["slot"]=a[0].split("=",1)[1]; json.dump(d,open(ST,"w")); print("Setting current slot to '%s' OKAY"%d["slot"])
elif a[0]=="reboot": print("rebooting...")
''',
}
PT_EXISTED = os.path.exists(os.path.join(APP, "platform-tools"))


def install_fake():
    pt = os.path.join(APP, "platform-tools")
    os.makedirs(pt, exist_ok=True)      # 源码仓库不带二进制，这里现造假 adb/fastboot
    for k, v in FAKE.items():
        p = os.path.join(pt, k)
        open(p, "w").write(v)
        os.chmod(p, 0o755)
def clean_fake():
    pt = os.path.join(APP, "platform-tools")
    for k in FAKE:
        p = os.path.join(pt, k)
        if os.path.exists(p):
            os.remove(p)
install_fake()
import atexit
atexit.register(clean_fake)

def wid(s):
    import unicodedata
    n = 0
    for c in s:
        n += 2 if unicodedata.east_asian_width(c) in ("W", "F") else 1
    return n

def tui(name, keys, must=(), timeout=180, need_edl=False):
    if need_edl and not EDL_OK:
        results.append((name, "SKIP:缺edl", 0, ""))
        return
    t0 = time.time()
    try:
        r = subprocess.run([PY, "playkit_tui.py"], cwd=APP, input=keys,
                           capture_output=True, text=True, env=ENV, timeout=timeout)
        out, err, rc = r.stdout, r.stderr, r.returncode
    except subprocess.TimeoutExpired:
        results.append((name, "TIMEOUT", 0, ""))
        return
    blob = out + err
    bad = []
    if "Traceback" in blob:
        bad.append("Traceback")
    if "\ufffd" in blob:
        bad.append("乱码")
    for m in must:
        if m not in out:
            bad.append("缺「%s」" % m)
    over = [l for l in out.splitlines() if wid(l) > W + 18]
    if over:
        bad.append("超宽 %d" % len(over))
    dt = time.time() - t0
    results.append((name, "PASS" if not bad else "FAIL:" + ",".join(bad), dt, rc))

def cli(name, args, must=(), timeout=200, need_edl=False):
    if need_edl and not EDL_OK:
        results.append((name, "SKIP:缺edl", 0, ""))
        return
    t0 = time.time()
    try:
        r = subprocess.run([PY, "playkit_tui.py"] + args, cwd=APP,
                           capture_output=True, text=True, env=ENV, timeout=timeout)
        out, err, rc = r.stdout, r.stderr, r.returncode
    except subprocess.TimeoutExpired:
        results.append((name, "TIMEOUT", 0, ""))
        return
    blob = out + err
    bad = []
    if "Traceback" in blob:
        bad.append("Traceback")
    if "\ufffd" in blob:
        bad.append("乱码")
    for m in must:
        if m not in out:
            bad.append("缺「%s」" % m)
    results.append((name, "PASS" if not bad else "FAIL:" + ",".join(bad), time.time() - t0, rc))

caps = json.load(open(os.path.join(APP, "capabilities.json"), encoding="utf-8"))
groups = caps["groups"]


def gidx(gid):
    """按组 id 查当前序号（组顺序会按条数重排，不能写死组号）。"""
    for i, g in enumerate(groups, 1):
        if g.get("id") == gid:
            return i
    raise SystemExit("找不到组 id：%s" % gid)

# ── 主界面
tui("主菜单", "q\n", ("明面", "适配", "切槽"))
for g in range(1, len(json.load(open(os.path.join(APP, "capabilities.json"), encoding="utf-8"))["groups"]) + 1):
    tui("组 %d" % g, "%d\nb\nq\n" % g, ("条",))
tui("d 全列表", "d\n\nq\n", ("全部",))
tui("i 设备", "i\n\nq\n", ("adb", "fastboot", "edl"))
tui("t 菜单", "t\n5\nq\n", ("切槽", "备齐条件", "fastboot 直通", "试一个 loader"))
# ── t 子项
tui("t→0 诊断", "t\n0\n\n5\nq\n", ("诊断结果",), timeout=300, need_edl=True)
tui("t→1 查槽", "t\n1\n\n5\nq\n", ("槽", "偏移"))
tui("t→2 切A", "t\n2\n\n5\nq\n", ("全自动切槽", "A 槽"))
tui("t→3 切B", "t\n3\n\n5\nq\n", ("全自动切槽", "B 槽"))
tui("t→4 回滚", "t\n4\n\n5\nq\n", ("回滚",))
tui("t→6 扫描", "t\n6\n\n5\nq\n", ("平台",), timeout=300, need_edl=True)
tui("t→7 备齐", "t\n7\n\n5\nq\n", ("备齐",), timeout=300, need_edl=True)
tui("t→8 fastboot", "t\n8\n\n5\nq\n", ("fastboot",))
tui("t→9 试loader", "t\n9\ns\n\n\n5\nq\n", ("试 loader",), timeout=300, need_edl=True)
tui("t→10 机型指引", "t\n10\nhouji\n\n5\nq\n", ("小米 14 国行", "SM8650", "OS3.0.307"))
tui("t→11 免授权", "t\n11\n\n5\nq\n", ("免授权 EDL", "sig", "断电重进 9008"))
tui("t→12 全自动", "t\n12\n\n5\nq\n", ("全自动切槽", "不用填任何路径"))
tui("t→14 握手表", "t\n14\n\n5\nq\n", ("设备握手表", "0000000000000000", "小在上"))
cli("--auto-a 无loader", ["--auto-a"], ("全自动切槽", "没找到"), need_edl=True)
cli("CLI --groups", ["--groups"], ("明面能力", "隐藏能力"))
cli("CLI --grep", ["--grep", "edl"], ("命中",))
cli("CLI --hwid 8650", ["--hwid", "8650"], ("308910e100000000", "SM8650"))
cli("CLI --hwid 308a", ["--hwid", "308a"], ("308a20e100000000",))
cli("CLI --list", ["--list"], ("1.1", "2."))
cli("CLI --item", ["--item", "%d.19" % gidx("edl9008")], ("【", "edl"))
cli("CLI --stats", ["--stats"], ("组数", "条目"))
cli("CLI --search", ["--search", "9008"], ("全文命中",))
cli("CLI --fw-list", ["--fw-list", os.path.join(ROOT, "tests", "fixtures", "sample_fw.zip")],
    ("小在上", "boot.img"))
cli("CLI --dump-gpt 无loader", ["--dump-gpt"], ("没找到 loader",), need_edl=True)
cli("CLI --backup-part 无loader", ["--backup-part", "boot_a"], ("没找到 loader",), need_edl=True)
tui("t→16 存GPT", "t\n16\n\nq\n", ("GPT", "loader"), need_edl=True)
tui("t→17 备份分区", "t\n17\n\nq\n", ("分区", "loader"), need_edl=True)
# ── 模块 / 自检
tui("m 模块", "m\nhouji\n\nq\n", ("模块",))
tui("s 自检", "s\n\nq\n", ("自检",))
# ── 条目页抽样
caps = json.load(open(os.path.join(APP, "capabilities.json"), encoding="utf-8"))
groups = caps["groups"]

sys.path.insert(0, APP)
os.chdir(APP)
import playkit_tui as T
picks = []
for gi, g in enumerate(groups, 1):
    for ii, it in enumerate(g["items"], 1):
        if T.exec_lines(it.get("cmd", "")):
            picks.append((gi, ii, it["name"]))
picks = picks[:8] + [(gidx("surface"), 1, ""), (gidx("hidden"), 5, ""),
                     (gidx("edl9008"), 2, ""), (gidx("adapt"), 1, "")]
for gi, ii, nm in picks:
    tui("条目 %d.%d" % (gi, ii), "%d\n%d\nb\nb\nq\n" % (gi, ii), (("%d.%d" % (gi, ii)),))
# ── CLI
cli("--list", ["--list"], ("明面",))
cli("--item %d.1" % gidx("surface"), ["--item", "%d.1" % gidx("surface")], ("设备列表",))
cli("--item %d.10" % gidx("adapt"), ["--item", "%d.10" % gidx("adapt")], ("边界",))
cli("--detect", ["--detect"], ("adb",))
cli("--slot-status", ["--slot-status"], ("槽位",), need_edl=True)
cli("--scan", ["--scan"], ("平台",), timeout=300, need_edl=True)
cli("--diag", ["--diag"], ("诊断",), timeout=300, need_edl=True)
cli("--prepare", ["--prepare"], ("备齐",), timeout=300, need_edl=True)
cli("--test-loader 不存在", ["--test-loader", "/nope.elf"], ("loader",), need_edl=True)
cli("--item %d.1" % gidx("xiaomi14"), ["--item", "%d.1" % gidx("xiaomi14")], ("小米14",))

# ────────── 全自动端到端（假设备，不需要人工）──────────

TEST_DIR = os.path.join(HERE, "fixtures")
STORE = TEST_DIR + "/device_store"
FAKE_EDL = TEST_DIR + "/fake_edl.py"
SLOT = os.path.join(ROOT, "slot_tool.py")
WORK = os.path.join(HERE, "_work")


def _prep_store(slot="_b"):
    d = bytearray(open(STORE + "/misc.img", "rb").read())
    d[2048:2048 + 32] = slot.encode() + b"\x00" * 30
    open(STORE + "/misc.img", "wb").write(bytes(d))


def _run_auto(env_extra=""):
    os.makedirs(WORK, exist_ok=True)
    if not os.path.exists(WORK + "/xbl_s_devprg_ns.melf"):
        open(WORK + "/xbl_s_devprg_ns.melf", "wb").write(b"x" * 1700000)
    env = dict(os.environ, FAKE_STORE=STORE, FAKE_9008="1",
               PLAYKIT_LOADER_DIR=WORK)
    if env_extra:
        for kv in env_extra.split(";"):
            k, v = kv.split("=", 1)
            env[k] = v
    r = subprocess.run([sys.executable, SLOT, "--auto-a", "--edl", FAKE_EDL,
                        "--workdir", WORK],
                       capture_output=True, text=True, timeout=180, env=env, cwd=WORK)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def e2e_ok():
    _prep_store("_b")
    rc, out = _run_auto()
    good = rc == 0 and "'_a'" in out and "成了" in out
    if not good:
        print("\n[e2e 输出]\n" + out[-700:])
    return good, "rc=%d 回读=%s" % (rc, "✓" if "'_a'" in out else "×")


def e2e_write_fail():
    _prep_store("_b")
    rc, out = _run_auto("FAKE_FAIL_WRITE=1")
    good = rc != 0 and ("写入失败" in out or "NAK" in out)
    return good, "rc=%d 拦住=%s" % (rc, "✓" if "NAK" in out else "×")


def e2e_verify_fail():
    _prep_store("_b")
    rc, out = _run_auto("FAKE_NOOP_WRITE=1")
    good = rc != 0 and "回读不符" in out and "回滚成功" in out
    return good, "rc=%d 回滚=%s" % (rc, "✓" if "回滚成功" in out else "×")


for _n, _f in (("端到端 正常切槽", e2e_ok),
               ("端到端 写保护拦住", e2e_write_fail),
               ("端到端 假成功回滚", e2e_verify_fail)):
    _t0 = time.time()
    try:
        _ok, _msg = _f()
        results.append((_n, "PASS" if _ok else "FAIL:" + _msg, time.time() - _t0, 0))
    except Exception as _e:
        import traceback as _tb
        results.append((_n, "FAIL:%s" % _e, time.time() - _t0, 0))


# ── 汇总
print("%-22s %-34s %8s %6s" % ("入口", "结果", "耗时", "rc"))
print("─" * 76)
fails = skips = 0
for name, st, dt, rc in results:
    if st.startswith("SKIP"):
        skips += 1
    elif st != "PASS":
        fails += 1
    print("%-22s %-34s %7.1fs %6s" % (name, st, dt, rc))
print("─" * 76)
print("共 %d 项：通过 %d，跳过 %d（缺 edl），失败 %d"
      % (len(results), len(results) - fails - skips, skips, fails))
if skips and not EDL_OK:
    print("\n提示：把 bkerler/edl 放到 edl/ 目录后重跑，跳过的 %d 项也会执行。" % skips)
    print("      获取方式见 vendor/README.md")
# 清理测试产物，保持仓库干净
import shutil as _sh
_sh.rmtree(WORK, ignore_errors=True)
_sh.rmtree(os.path.join(HERE, "__pycache__"), ignore_errors=True)
_sh.rmtree(os.path.join(ROOT, "__pycache__"), ignore_errors=True)
for _f in ("capabilities.json.pkl", "playkit_mod.zip"):
    try:
        os.remove(os.path.join(ROOT, _f))
    except OSError:
        pass
# 只删测试自己建的假工具目录，不碰用户真实放入的二进制
if not PT_EXISTED:
    _sh.rmtree(os.path.join(APP, "platform-tools"), ignore_errors=True)

sys.exit(0 if fails == 0 else 1)

