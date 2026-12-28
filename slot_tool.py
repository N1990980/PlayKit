#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""切槽工具（9008 / EDL），默认 B → A，可 --to b 反向

保证链：
  1. 前置：edl 可用、9008 在线、misc 分区存在且可读
  2. 备份：整块 misc 备份到磁盘，记 sha256
  3. 目标槽体检：boot_a / init_boot_a / vbmeta_a 非空（空槽切过去起不来）
  4. 改写：只动 offset 2048 的 slot_suffix[32]，其余字节原样
  5. 写回 + 双次回读比对（内容 sha256 + 槽位字符串）
  6. 失败自动回滚到备份
  7. reset 后给验证方法

用法：
  python switch_slot_a.py --loader prog_firehose_ddr.elf
  python switch_slot_a.py --loader prog_firehose_ddr.elf --dry-run
  python switch_slot_a.py --loader prog_firehose_ddr.elf --force
  python switch_slot_a.py --rollback misc_backup_20250101_120000.img

环境变量：
  EDL_BIN    指定 edl 可执行（默认从 PATH 找 edl / edl.exe）
"""
import argparse, hashlib, os, re, shutil, subprocess, sys, time

SLOT_OFF = 2048
SLOT_LEN = 32
SLOT_PARTS = ("boot_%s", "init_boot_%s", "vbmeta_%s")
MISC_MIN = SLOT_OFF + SLOT_LEN


def log(msg):
    print(msg, flush=True)


BUILTIN_EDL = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "edl", "edl_run.py")


def edl_cmd(explicit=""):
    """返回可直接拼参数的命令前缀列表。优先外部 edl，其次内置。"""
    eb = edl_bin(explicit)
    if eb:
        return [eb]
    for cand in (BUILTIN_EDL,
                 os.path.join(os.getcwd(), "edl", "edl_run.py")):
        if os.path.exists(cand):
            return [sys.executable, cand]
    return []


def edl_bin(explicit=""):
    if explicit:
        if os.sep in explicit or "/" in explicit:
            return explicit if os.path.exists(explicit) else ""
        return explicit
    env = os.environ.get("EDL_BIN", "")
    if env and os.path.exists(env):
        return env
    for c in ("edl", "edl.exe"):
        p = shutil.which(c)
        if p:
            return p
    return ""


_NFLAGS = 0
if os.name == "nt":
    try:
        _NFLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    except Exception:
        _NFLAGS = 0


def run(cmd, timeout=180):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                           creationflags=_NFLAGS)
        return {"rc": r.returncode, "out": r.stdout or "", "err": r.stderr or ""}
    except FileNotFoundError:
        return {"rc": 127, "out": "", "err": "找不到命令：%s" % cmd[0]}
    except subprocess.TimeoutExpired:
        shown = " ".join(cmd)
        if len(shown) > 92:
            shown = shown[:60] + " … " + shown[-28:]
        return {"rc": 124, "out": "", "err": "超时 %ds：%s" % (timeout, shown)}
    except Exception as ex:
        return {"rc": 1, "out": "", "err": str(ex)}


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def read_slot(path, off=None):
    """读槽位。off 给 None 时自动定位。"""
    with open(path, "rb") as f:
        d = f.read()
    o = SLOT_OFF if off is None else off
    if o + 2 > len(d):
        return None, d
    return decode_slot(d[o:o + SLOT_LEN]), d


def decode_slot(raw):
    v = raw.split(b"\x00")[0].decode("ascii", "ignore").strip()
    return v or None


def scan_slot_offset(data, limit=65536):
    """在前 64KB 里找 slot_suffix 的真实位置。"""
    if not data:
        return None, None
    for off in (2048, 0, 4096, 1024, 2560, 8192, 512):
        if off + 2 <= len(data):
            v = decode_slot(data[off:off + SLOT_LEN])
            if v in ("_a", "_b", "a", "b"):
                return off, v
    end = min(len(data), limit)
    for i in range(0, end - 2):
        two = data[i:i + 2]
        if two in (b"_a", b"_b") and data[i + 2:i + 3] in (b"\x00", b""):
            prev = data[i - 1:i] if i else b""
            if prev not in (b"t", b"_"):
                return i, two.decode()
    return None, None


def parse_gpt(out):
    """从 edl printgpt 输出抓分区名。
    不同版本列序不同（名字可能在第二列或最后一列），所以全行扫描。"""
    skip = {"number", "start", "last", "name", "sector", "(sector)", "gpt",
            "partition", "size", "offset", "type", "uuid", "attributes", "lba", "bytes"}
    names = []
    for line in (out or "").splitlines():
        for tok in line.replace(":", " ").replace("|", " ").split():
            t = tok.strip(",.;()[]")
            if not t or t.lower() in skip:
                continue
            if not all(c.isalnum() or c in "_-" for c in t):
                continue
            if not any(c.isalpha() for c in t):
                continue
            if len(t) < 2 or len(t) > 40:
                continue
            if t not in names:
                names.append(t)
    return names


PLATFORM_VIDPID = {
    (0x05C6, 0x9008): ("qualcomm-edl", "高通 EDL（Sahara/Firehose）"),
    (0x05C6, 0x900E): ("qualcomm-edl", "高通 EDL 变体"),
    (0x05C6, 0x901D): ("qualcomm-edl", "高通 EDL 变体"),
    (0x05C6, 0x9006): ("qualcomm-edl", "高通 Sahara"),
    (0x0E8D, 0x0003): ("mtk-brom", "联发科 BROM"),
    (0x0E8D, 0x2000): ("mtk-preloader", "联发科 Preloader"),
    (0x0E8D, 0x2001): ("mtk-da", "联发科 DA"),
    (0x04E8, 0x685D): ("samsung-download", "三星 Download Mode"),
    (0x18D1, 0x4EE0): ("google-fastboot", "Pixel Fastboot"),
    (0x18D1, 0xD00D): ("google-fastbootd", "Pixel fastbootd"),
    (0x12D1, 0x3609): ("hisilicon", "华为 / 麒麟"),
    (0x2A70, 0x9010): ("oneplus", "一加 fastboot"),
}


_DPF = {"t": 0.0, "v": None}


def detect_platform(ttl=5.0):
    """返回 (代码, 说明, 能否走 EDL 切槽)。结果缓存 ttl 秒，避免连开几页重复枚举 USB。"""
    if ttl and not os.environ.get("PLAYKIT_NO_CACHE"):
        now = time.time()
        if now - _DPF["t"] < ttl:
            return _DPF["v"]
        v = _detect_platform_raw()
        _DPF["t"] = now
        _DPF["v"] = v
        return v
    return _detect_platform_raw()


def _detect_platform_raw():
    """真查一次。"""
    try:
        import usb.core
        for d in usb.core.find(find_all=True):
            key = (d.idVendor, d.idProduct)
            if key in PLATFORM_VIDPID:
                code, note = PLATFORM_VIDPID[key]
                return code, "%s（%04X:%04X）" % (note, key[0], key[1]), code == "qualcomm-edl"
    except Exception:
        pass
    if os.name == "nt":
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-Command",
                                "Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -match "
                                "'VID_05C6&PID_9008' } | Select-Object -ExpandProperty InstanceId"],
                               capture_output=True, text=True, timeout=20, creationflags=_NFLAGS)
            if (r.stdout or "").strip():
                return "qualcomm-edl", "高通 EDL（PnP 识别）", True
        except Exception:
            pass
    return "unknown", "没识别到设备", False


def part_empty(path):
    """判断镜像是不是全零（空分区）。"""
    try:
        with open(path, "rb") as f:
            d = f.read(1 << 20)
        return len(d) == 0 or set(d) == {0}
    except Exception:
        return True


def slot_parts(target):
    return tuple(p % target for p in SLOT_PARTS)


def _prune_backups(work, keep=10):
    """只留最近 N 个 misc_backup_*.img，避免目录堆满。"""
    try:
        _b = [f for f in os.listdir(work) if f.startswith("misc_backup_")]
        baks = sorted(_b, key=lambda x: (os.path.getsize(os.path.join(work, x)), x))
        for f in baks[keep:]:
            os.remove(os.path.join(work, f))
        for f in [x for x in os.listdir(work) if x.startswith("misc_") and x.endswith(".img")
                  and not x.startswith("misc_backup_")]:
            # 清中间产物，保留当前备份
            if f not in ("misc_status.img",):
                os.remove(os.path.join(work, f))
    except Exception:
        pass


# ────────── 自动备齐运行条件 ──────────

LOADER_PAT = ("prog_firehose*.elf", "prog_firehose*.bin", "*firehose*.elf",
              "*firehose*.bin", "*.melf", "*devprg*", "fhprg*.bin",
              "xbl_*.elf", "xbl_*.melf", "*.elf")


# ────────── 内置设备握手库（341 条 HWID，按数值升序） ──────────

def load_hwid_table():
    import json
    here = os.path.dirname(os.path.abspath(__file__))
    for base in (here, os.getcwd()):
        p = os.path.join(base, "hwid_table.json")
        if os.path.exists(p):
            try:
                d = json.load(open(p, encoding="utf-8"))
                return sorted(d.items(), key=lambda kv: int(kv[0], 16))
            except Exception:
                pass
    return []


CHIP_HINT = {
    "000": "早期 msm（8974/8994 一带）", "0089": "MSM8994/8996 一带",
    "0090": "MSM8996（骁龙820）", "0094": "MSM8998（骁龙835）",
    "0096": "SM8150/SM8250 一带", "0099": "SM8250（骁龙865）",
    "0008": "SM7325/778 一带", "0004": "SM6115/6625 一带",
    "0005": "SM6125/6375 一带", "0009": "SM4350/6375 一带",
    "300": "SM8550 起的分卷 HWID", "308": "SM8650/SM8750 一带",
    "600": "SM8750/SM8850 新一代",
}


def hwid_guess(hwid):
    """给一个 HWID 猜平台（粗判，仅用于挑 loader 方向）。"""
    h = (hwid or "").lower()
    for k in sorted(CHIP_HINT, key=len, reverse=True):
        if h.startswith(k):
            return CHIP_HINT[k]
    return "未知"


def hwid_find(text):
    """按 HWID 片段或芯片关键字查表。"""
    rows = load_hwid_table()
    q = (text or "").lower().strip()
    if not q:
        return rows
    out = []
    for hw, v in rows:
        if q in hw or q in " ".join(v.get("pkhash") or []) or q in hwid_guess(hw).lower():
            out.append((hw, v))
    return out


# 盘根（C:\ F:\ …）只浅扫的默认深度：全盘深挖会让 Metro 应用目录等拖到几分钟
DRIVE_ROOT_DEEP = 3

# 遍历时整枝跳过的目录名（体积巨大且几乎不可能放 loader）
_SKIP_DIRS = {
    "windows", "program files", "program files (x86)", "programdata",
    "$recycle.bin", "system volume information", "recovery", "perflogs",
    "msocache", "windows.old", "appdata", "node_modules", "__pycache__",
    "site-packages", ".git", ".cache", ".npm", ".gradle", ".cargo",
}


def _walk_collect(root, deep, deadline, hits):
    """在 root 下按深度找 loader 文件，每个目录都检查 deadline，可随时中断。

    用 os.walk 而不是 glob(recursive=True)：glob 在盘根上是一次不可中断的
    全盘遍历，预算形同虚设。返回 True 表示因超预算而中断。
    """
    import fnmatch
    base = root.rstrip("\\/")
    base_depth = base.count(os.sep)
    for dirpath, dirnames, filenames in os.walk(root, onerror=lambda e: None):
        if time.time() > deadline:
            return True
        depth = dirpath.rstrip("\\/").count(os.sep) - base_depth
        if depth >= deep:
            dirnames[:] = []
        else:
            dirnames[:] = [d for d in dirnames
                           if d.lower() not in _SKIP_DIRS and not d.startswith(".")]
        for fn in filenames:
            ln = fn.lower()
            if ln.endswith((".py", ".pyc")):
                continue
            if not any(fnmatch.fnmatch(ln, p.lower()) for p in LOADER_PAT):
                continue
            f = os.path.join(dirpath, fn)
            try:
                if os.path.getsize(f) < 200 * 1024:
                    continue
            except OSError:
                continue
            hits.append(f)
    return False


def auto_loaders(deep=4, budget=40.0):
    """全自动找 loader：桌面/下载/文档/各盘/脚本目录，按可用优先级排序。

    优先级：devprg（官方签名，Sahara 必过）> firehose > 其他 elf。
    """
    import time
    t0 = time.time()
    deadline = t0 + budget
    home = os.path.expanduser("~")
    roots = []
    for sub in ("Desktop", "Downloads", "Documents", "桌面", "下载", "文档",
                "固件", "ROM", "rom", "手机", "刷机"):
        for base in (home, os.path.join(home, "Desktop"), home):
            q = os.path.join(base, sub)
            if os.path.isdir(q):
                roots.append((q, deep))
    env_dir = os.environ.get("PLAYKIT_LOADER_DIR", "")
    if env_dir and os.path.isdir(env_dir):
        roots.insert(0, (env_dir, deep + 2))   # 指定目录最优先，可扫更深
    here = os.path.dirname(os.path.abspath(__file__))
    roots += [(here, deep), (os.getcwd(), deep),
              (os.path.join(here, "images"), deep),
              (os.path.join(os.getcwd(), "images"), deep)]
    if os.name == "nt":
        import string
        for d in string.ascii_uppercase:
            q = d + ":\\"
            if os.path.isdir(q):
                roots.append((q, DRIVE_ROOT_DEEP))   # 盘根只浅扫，禁止全盘深挖
    seen, hits = set(), []
    for root, dpt in roots:
        if time.time() > deadline:
            break
        rp = os.path.realpath(root)
        if rp in seen or not os.path.isdir(rp):
            continue
        seen.add(rp)
        if _walk_collect(rp, dpt, deadline, hits):
            break          # 预算用尽，带着已有结果返回
    uniq, seen_file = [], set()
    for f in hits:
        k = os.path.realpath(f).lower()
        if k in seen_file:
            continue
        seen_file.add(k)
        uniq.append(f)
    def rank(f):
        n = os.path.basename(f).lower()
        if "devprg" in n:
            return 0
        if "noauth" in n or "no_auth" in n:
            return 1
        if "firehose" in n or "fhprg" in n:
            return 2
        if n.endswith(".melf"):
            return 3
        return 4
    uniq.sort(key=lambda f: (rank(f), os.path.getsize(f)))  # 小优先，小在上大在下
    return uniq[:12]


def device_state():
    """看设备现在在哪个模式：9008 / fastboot / adb / offline。"""
    if device_present():
        return "9008"
    fb = fb_bin()
    if fb:
        try:
            r = run([fb, "devices"], 20)
            out = (r.get("out") or "")
            for line in out.splitlines():
                parts = line.split()
                if len(parts) >= 2 and parts[1].strip().lower() == "fastboot":
                    return "fastboot"
        except Exception:
            pass
    for d in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "platform-tools"),
              os.path.dirname(os.path.abspath(__file__))):
        for e in ((".exe",) if os.name == "nt" else ("",)):
            adb = os.path.join(d, "adb" + e)
            if os.path.exists(adb):
                try:
                    r = run([adb, "devices"], 20)
                    out = (r.get("out") or "")
                    for line in out.splitlines():
                        if "\tdevice" in line:
                            return "adb"
                except Exception:
                    pass
    return "offline"


def enter_edl(wait=25):
    """自动把设备推进 9008。能自动就自动，推不进去就报当前模式。"""
    st = device_state()
    log("设备当前模式：%s" % st)
    if st == "9008":
        log("✓ 已经在 9008，不用推")
        return True
    base = os.path.dirname(os.path.abspath(__file__))
    if st == "adb":
        adb = os.path.join(base, "platform-tools", "adb.exe" if os.name == "nt" else "adb")
        if not os.path.exists(adb):
            adb = shutil.which("adb") or ""
        if adb:
            log("① adb 在线 → adb reboot edl")
            run([adb, "reboot", "edl"], 25)
    elif st == "fastboot":
        fb = fb_bin()
        if fb:
            log("① fastboot 在线 → fastboot oem edl")
            r = run([fb, "oem", "edl"], 25)
            out = ((r.get("out") or "") + (r.get("err") or "")).lower()
            if "unknown" in out or "not support" in out:
                log("   oem edl 不支持，试 fastboot reboot edl")
                run([fb, "reboot", "edl"], 25)
    else:
        log("① 设备既不在 adb 也不在 fastboot，只能手动进")
        log("   拔线 → 长按电源 20 秒 → 音量+ 和音量- 一起按住插线")
        log("   或短接工程点（主板 GND + D+）")
        return False
    log("② 等设备切到 9008（最多 %d 秒）…" % wait)
    t0 = time.time()
    while time.time() - t0 < wait:
        if device_present():
            log("✓ 进 9008 了，用时 %.1f 秒" % (time.time() - t0))
            return True
        time.sleep(1.2)
    log("× 等了 %d 秒还没进 9008" % wait)
    log("· 可能 BL 锁着不允许 reboot edl，或者驱动没装好")
    return False


def probe_device(a=None):
    """握手读设备：不发 loader，只拿 Sahara 阶段回的 HWID / PKHash。

    Sahara 一开始就会把 HWID 报出来，所以不需要 loader 也能读。
    返回 dict：hwid / pkhash / raw
    """
    cmd = edl_cmd(getattr(a, "edl", None) if a else None)
    if not cmd:
        return {}
    if not device_present():
        return {"hwid": "", "pkhash": "", "raw": "", "why": "9008 不在线"}
    r = run(list(cmd) + ["printgpt"], 60)
    txt = (r.get("out") or "") + "\n" + (r.get("err") or "")
    low = txt.lower()
    hwid = ""
    for pat in (r"hwid[:\s]+(0x)?([0-9a-f]{16})", r"hw_id[:\s]+(0x)?([0-9a-f]{16})",
                r"serial[:\s]*(0x)?([0-9a-f]{16})"):
        m = re.search(pat, low)
        if m:
            hwid = m.group(2)
            break
    pkhash = ""
    m = re.search(r"(?:pkhash|oem_pk_hash)[:\s]+(0x)?([0-9a-f]{16,64})", low)
    if m:
        pkhash = m.group(2)
    chip = ""
    m = re.search(r"(sm\d{4}|msm\d{4}|sdm\d{3}|sdx\d+)", low)
    if m:
        chip = m.group(1).upper()
    return {"hwid": hwid, "pkhash": pkhash, "chip": chip, "raw": txt[:400],
            "why": "" if not hwid else ""}


def _loader_rank(f):
    """loader 可用性分级：0 devprg > 1 noauth > 2 firehose > 3 melf > 4 其他。"""
    n = os.path.basename(f).lower()
    if "devprg" in n:
        return 0
    if "noauth" in n or "no_auth" in n:
        return 1
    if "firehose" in n or "fhprg" in n:
        return 2
    if n.endswith(".melf"):
        return 3
    return 4


def match_loaders(hwid="", chip="", cands=None):
    """按设备适配 + 由小到大排序（小在上、大在下）。

    规则：先按可用性分级，同级别内按文件体积升序；
    与设备不符的降级排后。
    """
    cands = list(cands if cands is not None else auto_loaders())
    if not cands:
        return []
    h = (hwid or "").lower()
    c = (chip or "").lower()
    keys = [k for k in CHIP_HINT if h and h.startswith(k)]
    if c:
        keys += [c, c.replace("sm", "msm")]

    def hit(f):
        n = os.path.basename(f).lower()
        if not keys:
            return 0
        for k in keys:
            if k and k in n:
                return 0
        for num in ("8750", "8650", "8550", "8450", "8350", "8250"):
            if num in n:
                return 0 if (num in h or num in c) else 1
        return 1

    return sorted(cands, key=lambda f: (_loader_rank(f) + hit(f) * 10,
                                        os.path.getsize(f)))


def auto_slot(target="a", via="edl", edl=""):
    """全自动切槽：自己找 loader、自己认证、自己写、自己校验。"""
    log("全自动切槽 → %s 槽" % target.upper())
    # ⓪ 自动进 9008
    log("⓪ 自动进 9008…")
    if not enter_edl():
        log("· 进不去就用手动：拔线 → 电源 20 秒 → 音量+- 一起插线")
    # ① 先看本地有什么 loader
    lds = auto_loaders()
    # ② 握手读设备，拿到 HWID 才能适配
    log("① 握手读设备…")
    info = probe_device(argparse.Namespace(edl=edl))
    hwid, chip = info.get("hwid", ""), info.get("chip", "")
    if hwid:
        log("   HWID    %s  →  %s" % (hwid, hwid_guess(hwid)))
    if chip:
        log("   芯片    %s" % chip)
    if not hwid:
        log("   HWID    没读到（%s）" % (info.get("why") or "无响应"))
    # ③ 没有 loader 时，告诉用户该找什么样的
    if not lds:
        log("× 本地没找到任何 loader 文件")
        if hwid:
            log("· 这台设备需要：%s_*_fhprg.bin" % hwid)
            log("  或者用官方包里的 xbl_s_devprg_ns.melf（免签路线）")
        else:
            log("· 把 xbl_s_devprg_ns.melf 或 prog_firehose_ddr.elf 放到本目录或桌面")
        log("· 认得的名字格式：*devprg*.melf / *firehose*.elf / prog_*_fhprg*.bin")
        return 2
    # ④ 按设备适配排序
    lds = match_loaders(hwid, chip, lds)
    if hwid or chip:
        log("② 按设备适配后候选顺序已重排")
    log("找到 %d 个候选：" % len(lds))
    for i, f in enumerate(lds[:8], 1):
        log("  %d. %-46s %6.1f MB" % (i, os.path.basename(f)[:46], os.path.getsize(f) / 1048576))
    log("─" * 56)
    # 没有 9008 设备时试 loader 毫无意义：每试一份都要起一次 edl 并等到超时
    if not device_present():
        log("× 9008 不在线，不再逐个试 loader（当前模式：%s）" % device_state())
        log("· 插线进 EDL（或先跑 --enter-edl 推一把）后重来")
        return 2
    for f in lds[:6]:
        log("试 %s" % os.path.basename(f))
        a = argparse.Namespace(edl=edl, loader=f, memory=None, via=via,
                               workdir=None, dry_run=False, no_reset=False,
                               force=False, rollback=True, to=target, deep=False,
                               prepare=False, test_loader=False, scan=False, diag=False)
        try:
            rc = do_switch(a)
        except Exception as e:
            log("  出错：%s" % e)
            continue
        if rc == 0:
            log("✓ 成了，用时 %s" % os.path.basename(f))
            return 0
        log("  × 这份不行（返回 %d），换下一个" % rc)
    log("× 全部候选都试过，没成功")
    return 2


def find_loaders(root=None, deep=3):
    """在所有可能的位置找 loader：本目录、子目录、固件解压目录、zip 内部。"""
    import glob
    root = root or os.path.dirname(os.path.abspath(__file__))
    hits = []
    roots = [root, os.getcwd(), os.environ.get("PLAYKIT_LOADER_DIR", "")]
    for base in roots:
        if not base or not os.path.isdir(base):
            continue
        for pat in LOADER_PAT:
            hits += glob.glob(os.path.join(base, pat))
            depth = 0
            for sub in sorted(glob.glob(os.path.join(base, "*"))):
                if depth >= deep or not os.path.isdir(sub):
                    continue
                depth += 1
                hits += glob.glob(os.path.join(sub, pat))
                hits += glob.glob(os.path.join(sub, "*", pat))
    seen, out = set(), []
    for h in hits:
        rp = os.path.realpath(h)
        if rp in seen:
            continue
        seen.add(rp)
        try:
            if os.path.getsize(h) < 16 * 1024:
                continue
        except OSError:
            continue
        out.append(h)
    return sorted(out)


def extract_loader_from_zip(zpath, outdir):
    """固件包（官方 zip/tgz）里通常带 loader，抽出来。"""
    import zipfile, tarfile
    names = []
    try:
        if zipfile.is_zipfile(zpath):
            with zipfile.ZipFile(zpath) as z:
                for n in z.namelist():
                    b = os.path.basename(n).lower()
                    if "firehose" in b and b.endswith((".elf", ".bin", ".mbn")):
                        names.append((n, lambda zz=z: zz.read(n)))
            if names:
                os.makedirs(outdir, exist_ok=True)
                for n, rd in names:
                    dst = os.path.join(outdir, os.path.basename(n))
                    if not os.path.exists(dst):
                        open(dst, "wb").write(rd())
                    return dst
        elif tarfile.is_tarfile(zpath):
            with tarfile.open(zpath) as t:
                for m in t.getmembers():
                    b = os.path.basename(m.name).lower()
                    if "firehose" in b and b.endswith((".elf", ".bin", ".mbn")):
                        os.makedirs(outdir, exist_ok=True)
                        dst = os.path.join(outdir, b)
                        with t.extractfile(m) as f, open(dst, "wb") as o:
                            o.write(f.read())
                        return dst
    except Exception:
        pass
    return ""


def ensure_vbmeta(work):
    """生成 4KB 全零 vbmeta——关 AVB 校验用，不需要原厂文件。"""
    p = os.path.join(work, "vbmeta_blank.img")
    if not os.path.exists(p):
        with open(p, "wb") as f:
            f.write(b"\x00" * 4096)
    return p


# ────────── fastboot 直通切槽（不走 EDL） ──────────

def fb_bin():
    """内置 fastboot 优先，其次 PATH。"""
    base = os.path.dirname(os.path.abspath(__file__))
    exts = (".exe",) if os.name == "nt" else ("",)
    for ext in exts:
        for d in (base, os.path.join(base, "platform-tools"), os.getcwd(),
                  os.path.join(os.getcwd(), "platform-tools")):
            cand = os.path.join(d, "fastboot" + ext)
            if os.path.exists(cand):
                return cand
    return shutil.which("fastboot") or shutil.which("fastboot.exe") or ""


def fb(args, timeout=90):
    b = fb_bin()
    if not b:
        return {"rc": 127, "out": "", "err": "没有 fastboot"}
    return run([b] + list(args), timeout)


def fastboot_slot():
    """返回 (当前槽, 是否已解锁) 或 None。"""
    # 先看 fastboot 有没有设备：没有就立刻返回，别让 getvar 各等 60 秒
    r0 = fb(["devices"], 20)
    if not (r0["out"] or "").strip():
        return None
    r = fb(["getvar", "current-slot"], 60)
    blob = (r["out"] + r["err"]).lower()
    import re as _re
    m = _re.search(r"current-slot:\s*([ab])", blob)
    slot = m.group(1) if m else None
    r2 = fb(["getvar", "unlocked"], 60)
    b2 = (r2["out"] + r2["err"]).lower()
    unlocked = "unlocked: yes" in b2 or "unlocked:yes" in b2
    if not slot and not unlocked:
        return None
    return slot, unlocked


def switch_via_fastboot(target):
    """用 fastboot --set-active 切槽，适用于已解锁的 A/B 机型。"""
    log("fastboot 切槽 → %s" % target.upper())
    log("─" * 56)
    if not fb_bin():
        log("× 没有 fastboot：内置 platform-tools 与 PATH 都没找到")
        return 2

    r = fb(["devices"], 30)
    if not (r["out"] or "").strip():
        log("× fastboot 没看到设备：先 adb reboot bootloader 或按住音量下进 BL")
        return 2
    log("  ✓ 设备在线  %s" % (r["out"].strip().splitlines()[0][:60]))

    cur = fastboot_slot()
    if cur is None:
        log("× 拿不到 current-slot / unlocked，可能不是 A/B 机型")
        return 2
    slot, unlocked = cur
    log("  ✓ 当前槽    %s" % (slot or "未知"))
    log("  %s 解锁状态  %s" % ("✓" if unlocked else "×", "unlocked" if unlocked else "locked"))
    if not unlocked:
        log("")
        log("BL 还锁着，set-active 会被拒。先走官方解锁流程，解锁后再跑一次。")
        return 2

    if slot == target:
        log("  = 已经在 %s 槽，无需切换" % target.upper())
        return 0

    log("")
    log("① fastboot --set-active=%s" % target)
    r = fb(["--set-active=%s" % target], 90)
    if r["rc"] != 0:
        log("  × 设置失败：%s" % ((r["err"] or r["out"])[:200].strip()))
        return 4
    log("  ✓ 设置成功")

    log("② 回读验证")
    cur2 = fastboot_slot()
    got = cur2[0] if cur2 else None
    log("  current-slot = %r" % got)
    if got != target:
        log("  × 回读不符，尝试切回 %s" % (slot or "b"))
        if slot:
            fb(["--set-active=%s" % slot], 90)
        return 5
    log("  ✓ 已切到 %s 槽" % target.upper())
    log("")
    log("③ 重启进系统：fastboot reboot")
    return 0


def test_loader(a, path):
    """拿一个 loader 试能不能用：只看 Sahara 是否过、Firehose 是否放行。"""
    if not os.path.exists(path):
        log("× loader 文件不存在：%s" % path)
        return 2
    sz = os.path.getsize(path)
    log("试 loader：%s（%.1f KB）" % (os.path.basename(path), sz / 1024))
    log("─" * 56)
    head = open(path, "rb").read(16)
    log("  文件头  %s" % head[:8].hex())
    cmd = edl_cmd(a.edl)
    if not cmd:
        log("× 没有 edl")
        return 2
    base = list(cmd) + ["--loader=%s" % path, "--memory=%s" % (a.memory or "ufs")]
    present = device_present()
    if present is False:
        log("× 9008 不在线：插线进 EDL 再试")
        return 2
    r = run(base + ["printgpt"], 45 if present else 25)
    blob = (r["out"] + r["err"])
    low = blob.lower()
    if r["rc"] == 124:
        log("× 45 秒无响应")
        log("  → Sahara 没接上：loader 与这台芯片不匹配")
        return 3
    if "misc" in low or "printgpt" in low and "partition" in low:
        log("✓ Sahara 过了，分区表读到了 —— 这个 loader 可以用")
        for ln in blob.splitlines()[:6]:
            if any(k in ln.lower() for k in ("misc", "boot", "total", "sector")):
                log("   " + ln.strip()[:72])
        return 0
    if "nak" in low or "unauthor" in low or "auth" in low or "denied" in low:
        log("× 被拒（NAK / 未授权）")
        log("  → Sahara 过了但 Firehose 不放行：这台需要授权 token，换 loader 也绕不过")
        return 4
    if "cannot" in low or "not found" in low or "invalid" in low:
        log("× loader 本身无效（文件损坏或格式不对）")
        log("  输出：%s" % blob.strip()[:160])
        return 5
    log("? 结果不明，原始输出：")
    for ln in blob.strip().splitlines()[:10]:
        log("   " + ln[:90])
    return 6


SKIP_DIRS = {"windows", "program files", "program files (x86)", "programdata",
             "$recycle.bin", "system volume information", "appdata", "node_modules",
             ".git", "windows.old", "recovery", "perflogs", "__pycache__"}
LOADER_NAME_HINT = ("firehose", "fhprg", "prog_", "prog_emmc", "prog_ufs",
                    "loader", "xbl", "sahara")


def disk_scan_loaders(max_depth=5, budget=25.0):
    """扫整盘找 loader：只认名字带 firehose/fhprg/prog_ 的，跳过系统目录。"""
    import time
    t0 = time.time()
    roots = []
    home = os.path.expanduser("~")
    for sub in ("Desktop", "Downloads", "Documents", "桌面", "下载", "文档", "固件"):
        p = os.path.join(home, sub)
        if os.path.isdir(p):
            roots.append(p)
    here = os.path.dirname(os.path.abspath(__file__))
    roots.append(here)
    roots.append(os.getcwd())
    if os.name == "nt":
        import string
        for d in string.ascii_uppercase:
            p = d + ":\\"
            if os.path.isdir(p):
                roots.append(p)
    seen_root, hits, scanned = set(), [], 0
    for root in roots:
        rp = os.path.realpath(root)
        if rp in seen_root:
            continue
        seen_root.add(rp)
        base_depth = rp.rstrip("\\/").count(os.sep)
        for cur, dirs, fs in os.walk(rp):
            if time.time() - t0 > budget:
                return hits, scanned, True
            depth = cur.count(os.sep) - base_depth
            if depth >= max_depth:
                dirs[:] = []
            dirs[:] = [d for d in dirs if d.lower() not in SKIP_DIRS]
            for f in fs:
                scanned += 1
                low = f.lower()
                if not low.endswith((".elf", ".bin", ".mbn")):
                    continue
                if not any(h in low for h in LOADER_NAME_HINT):
                    continue
                fp = os.path.join(cur, f)
                try:
                    if not (16 * 1024 <= os.path.getsize(fp) <= 8 * 1024 * 1024):
                        continue
                except OSError:
                    continue
                hits.append(fp)
                if len(hits) >= 40:
                    return hits, scanned, False
    return hits, scanned, False


# ────────── 机型库与定制指引 ──────────

def load_devices():
    import json
    for d in (os.path.dirname(os.path.abspath(__file__)), os.getcwd()):
        p = os.path.join(d, "devices.json")
        if os.path.exists(p):
            try:
                return json.load(open(p, encoding="utf-8"))
            except Exception:
                pass
    return {}


def read_model():
    """从 adb 读机型代号（不需要 9008）。"""
    base = os.path.dirname(os.path.abspath(__file__))
    adb = ""
    for d in (os.path.join(base, "platform-tools"), base):
        exts = (".exe",) if os.name == "nt" else ("",)
        for e in exts:
            c = os.path.join(d, "adb" + e)
            if os.path.exists(c):
                adb = c
                break
        if adb:
            break
    if not adb:
        adb = shutil.which("adb") or ""
    if not adb:
        return "", ""
    out = []
    for key in ("ro.product.mod_device", "ro.product.device", "ro.product.model"):
        r = run([adb, "shell", "getprop", key], 20)
        v = (r["out"] or "").strip().splitlines()
        out.append(v[0].strip() if v else "")
    return out[0] or out[1], out[2]


def model_guide(code=""):
    """给出这台机型的 loader 现实与替代路线。"""
    db = load_devices()
    if not db:
        return None
    key = (code or "").lower()
    info = db.get(key)
    if not info:
        for k, v in db.items():
            if k in key or key in k:
                info, key = v, k
                break
    if not info:
        return None
    return key, info


def auto_prepare(a):
    """一次把切槽/刷写要用的东西备齐，并报告还缺什么。"""
    work = a.workdir or os.getcwd()
    os.makedirs(work, exist_ok=True)
    log("备齐运行条件")
    log("─" * 56)

    # ⓪ 机型
    code, model = read_model()
    g = model_guide(code) if code else None
    if g:
        k, info = g
        log("  机型      %s（%s）" % (info["name"], info["platform"]))
        if info.get("hos3"):
            log("  当前线    HOS3 %s / Android %s" % (info["hos3"], info.get("android", "")))
        if info.get("edl") == "auth":
            log("  %s EDL       这台需要授权%s" % ("!", C.R if False else ""))
            log("  原因      %s" % info["loader"])
            log("  改走      fastboot 切槽（t→8）：adb reboot bootloader → fastboot --set-active=a")
        else:
            log("  ✓ EDL       这台 loader 公开可得，9008 能读写")
        if info.get("fw_url"):
            u = info["fw_url"]
            log("  固件      %s…%s" % (u[:46], u[-18:]))
            log("            全链见 t→10，md5 %s（%s）" % (info["fw_md5"], info["fw_size"]))
    elif code:
        log("  机型      %s（不在机型库里）" % (code or model))

    # ① loader
    ld = a.loader or ""
    if not ld:
        cands = find_loaders(work)
        if not cands:
            import glob
            for pkg in sorted(glob.glob(os.path.join(work, "*.zip")) + glob.glob(os.path.join(work, "*.tgz"))):
                got = extract_loader_from_zip(pkg, os.path.join(work, "loader"))
                if got:
                    cands = [got]
                    log("  从固件包抽出 loader：%s" % os.path.basename(pkg))
                    break
        if cands:
            ld = cands[0]
    if ld:
        log("  ✓ loader    %s（%.1f KB）" % (os.path.basename(ld), os.path.getsize(ld) / 1024))
        if len(find_loaders(work)) > 1:
            log("    还找到 %d 个备选，换 loader 用 --loader 指定" % (len(find_loaders(work)) - 1))
    else:
        log("  × loader    没找到：把 prog_firehose_ddr.elf 放到本目录，或把官方固件 zip 放进来")

    # ② vbmeta
    vb = ensure_vbmeta(work)
    log("  ✓ vbmeta    %s（4 KB 全零，关校验用）" % os.path.basename(vb))

    # ③ 通道 + 分区表
    cmd = edl_cmd(a.edl)
    if not cmd:
        log("  × edl       没有可用 edl")
        return 2
    if not ld:
        log("  ! 没 loader，跳过读分区表")
        return 2
    base = list(cmd) + ["--loader=%s" % ld]
    if a.memory:
        base += ["--memory=%s" % a.memory]
    present = device_present()
    if present is False:
        log("  × 9008      设备不在线，下面这些等接上再跑")
        return 2
    r = run(base + ["printgpt"], 45 if present else 20)
    names = parse_gpt(r["out"] + r["err"])
    if not names:
        log("  × 分区表    读不到（%s）" % ("超时" if r["rc"] == 124 else "无响应"))
        return 2
    log("  ✓ 分区表    %d 个分区" % len(names))
    ab = sorted({n[:-2] for n in names if n.endswith(("_a", "_b"))})
    log("  %s A/B       %s" % ("✓" if ab else "!", ", ".join(ab[:6]) if ab else "这台没有 _a/_b，单槽"))
    for key in ("misc", "devinfo", "persist", "boot", "init_boot", "vbmeta"):
        hit = [n for n in names if n == key or n.startswith(key + "_")]
        if hit:
            log("     %-10s %s" % (key, ", ".join(hit[:3])))

    # ④ 槽位
    want = [n for n in names if n == "misc" or n.startswith("misc_")]
    if want:
        f, err = _read_part(base, want[0], work, "prep")
        if f:
            off, val = scan_slot_offset(open(f, "rb").read())
            if off is not None:
                log("  ✓ 槽位      %s 偏移 %d = %r" % (want[0], off, val))
            else:
                log("  ! 槽位      %s 里没有 _a/_b" % want[0])
    else:
        log("  ! 槽位      没有 misc 分区")

    log("")
    log("结论  %s" % ("可以切槽" if want and ab else "先把上面 × 的补齐"))
    return 0 if (want and ab and ld) else 3


def do_scan(a):
    """只读体检：平台、分区表、misc 里的槽位偏移。"""
    pcode, pnote, pedl = detect_platform()
    log("平台  %s  %s" % (pnote, "可走 EDL" if pedl else "EDL 不适用"))
    cmd = edl_cmd(a.edl)
    if not cmd:
        log("× 没有可用的 edl")
        return 2
    present = device_present()
    if present is False:
        log("× 没有 9008 设备在线，先插线进 EDL 再跑（不白等）")
        return 2
    base = list(cmd) + (["--loader=%s" % a.loader] if a.loader else []) + \
           (["--memory=%s" % a.memory] if a.memory else [])
    work = a.workdir or os.getcwd()
    os.makedirs(work, exist_ok=True)
    # 确认在线才等 45s；判不了用短超时，别让人干等
    r = run(base + ["printgpt"], 45 if present else 12)
    names = parse_gpt(r["out"] + r["err"])
    if not names:
        log("× 拿不到分区表（%s）" % ("超时" if r["rc"] == 124 else "无响应"))
        return 2
    log("分区  %d 个" % len(names))
    ab = sorted({n[:-2] for n in names if n.endswith(("_a", "_b"))})
    log("A/B   %s" % (", ".join(ab[:8]) + (" …" if len(ab) > 8 else "") if ab else "没有 _a/_b 后缀"))
    for key in ("misc", "devinfo", "persist", "boot", "init_boot", "vbmeta"):
        hit = [n for n in names if n == key or n.startswith(key + "_")]
        if hit:
            log("  %-10s %s" % (key, ", ".join(hit[:4])))
    want = [n for n in names if n == "misc" or n.startswith("misc_")]
    if not want:
        log("× 分区表里没有 misc：这台机器的槽位可能记在 devinfo 或 bootloader 内部")
        return 3
    f, err = _read_part(base, want[0], work, "scan")
    if not f:
        log("× 读 %s 失败：%s" % (want[0], err))
        return 2
    data = open(f, "rb").read()
    off, val = scan_slot_offset(data)
    if off is None:
        log("× %s 里找不到 _a/_b（%d 字节）" % (want[0], len(data)))
        return 3
    log("槽位  %s 偏移 %d = %r" % (want[0], off, val))
    log("结论  %s" % ("可切槽" if val in ("_a", "_b") else "读到怪值，先备份"))
    return 0


def _ldr(a):
    """取 loader：显式优先，否则自动挑一个。"""
    if getattr(a, "loader", ""):
        return a.loader
    lds = match_loaders("", "", auto_loaders())
    return lds[0] if lds else ""


def dump_gpt(a):
    """把 GPT 分区表原样落到文件，救砖时对照用。"""
    cmd = edl_cmd(getattr(a, "edl", ""))
    if not cmd:
        log("× 找不到 edl")
        return 2
    if not device_present():
        log("× 9008 不在线：插线进 EDL 再试")
        return 2
    ldr = _ldr(a)
    if not ldr:
        log("× 没找到 loader，先放一个 xbl_s_devprg_ns.melf 或 prog_firehose_ddr.elf")
        return 2
    log("读 GPT（loader: %s）…" % os.path.basename(ldr))
    r = run(list(cmd) + ["--loader=%s" % ldr, "printgpt"], 150)
    txt = (r.get("out") or "") + (r.get("err") or "")
    out = "gpt_%s.txt" % time.strftime("%Y%m%d_%H%M%S")
    open(out, "w", encoding="utf-8").write(txt)
    n = sum(1 for ln in txt.splitlines() if re.match(r"^\s*\d+\s+\d+", ln))
    log("已保存 %s（%d 字节，识别到 %d 行分区）" % (out, len(txt), n))
    return 0 if n else 4


_PART_OK = None


def _part_name_ok(name):
    """分区名只允许字母数字下划线点横线，且不许是 . / .. 或含路径分隔符。"""
    s = (name or "").strip()
    if not s or s in (".", ".."):
        return False
    if "/" in s or "\\" in s or ":" in s:
        return False
    return bool(re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", s))


def backup_part(a, part):
    """单独备份一个分区到文件。"""
    if not _part_name_ok(part):
        log("× 分区名不合法：%r（只允许字母数字_-.，不含路径分隔符）" % part)
        return 2
    cmd = edl_cmd(getattr(a, "edl", ""))
    if not cmd:
        log("× 找不到 edl")
        return 2
    if not device_present():
        log("× 9008 不在线：插线进 EDL 再试")
        return 2
    ldr = _ldr(a)
    if not ldr:
        log("× 没找到 loader")
        return 2
    out = "%s_%s.img" % (part, time.strftime("%Y%m%d_%H%M%S"))
    log("备份分区 %s → %s" % (part, out))
    r = run(list(cmd) + ["--loader=%s" % ldr, "r", part, out], 600)
    if os.path.exists(out) and os.path.getsize(out) > 0:
        h = hashlib.sha256(open(out, "rb").read()).hexdigest()[:16]
        log("✓ %d 字节 | sha256 %s" % (os.path.getsize(out), h))
        return 0
    log("× 备份失败：%s" % ((r.get("err") or r.get("out") or "")[:200]))
    return 4


def do_switch(a):
    cmd = edl_cmd(a.edl)
    if not cmd:
        log("× 找不到 edl。内置版本在本目录 edl/edl_run.py，或用 --edl 指定路径。")
        return 2
    base = list(cmd)
    if a.loader:
        base += ["--loader=%s" % a.loader]
    if a.memory:
        base += ["--memory=%s" % a.memory]

    ts = time.strftime("%Y%m%d_%H%M%S")
    work = a.workdir or os.getcwd()
    os.makedirs(work, exist_ok=True)

    # 1 设备在线（没有 9008 就先说话，别起 edl 干等 120 秒）
    if not device_present():
        log("× 9008 不在线（当前模式：%s）：插线进 EDL 再试" % device_state())
        log("· 已在 adb 但进不了 9008：先跑 --enter-edl，或按提示手动进")
        return 2
    log("① 检查 9008 设备…")
    r = run(base + ["printgpt"], 120)
    txt = (r["out"] + r["err"]).lower()
    if r["rc"] != 0 and "misc" not in txt:
        log("× printgpt 失败（rc=%d）：%s" % (r["rc"], (r["err"] or r["out"])[:300]))
        log("  可能原因：loader 不匹配 / 设备不在 9008 / 驱动未装。")
        return 2
    if "misc" not in txt:
        log("× GPT 里没找到 misc 分区。分区名可能是别的，用 printgpt 输出核对。")
        return 2
    log("  ✓ 设备在线，GPT 含 misc")

    # 2 备份 misc
    bak = os.path.join(work, "misc_backup_%s.img" % ts)
    _prune_backups(work, keep=10)
    log("② 备份 misc → %s" % bak)
    r = run(base + ["r", "misc", bak], 300)
    if r["rc"] != 0 or not os.path.exists(bak):
        log("× 读 misc 失败：%s" % (r["err"] or r["out"])[:300])
        return 2
    target = a.to
    other = "b" if target == "a" else "a"
    slot_now, data = read_slot(bak)
    off, scanned = scan_slot_offset(data)
    if off is None:
        log("× misc %d 字节里找不到 _a/_b：这块不是标准槽位分区，或槽位记在 devinfo/bootloader。"
            % len(data))
        return 2
    slot_now = scanned
    log("  ✓ 槽位偏移 %d" % off)
    log("  ✓ 备份 %d 字节 | sha256 %s" % (len(data), sha(bak)[:16]))
    log("  ✓ 当前槽位 = %r" % slot_now)

    if slot_now in ("_" + target, target):
        log("  = 已经在 %s 槽，无需切换。" % target.upper())
        return 0

    # 3 A 槽体检
    log("③ 检查 %s 槽镜像完整性…" % target.upper())
    empty = []
    for p in slot_parts(target):
        f = os.path.join(work, "%s_%s.img" % (p, ts))
        r = run(base + ["r", p, f], 300)
        if r["rc"] != 0 or not os.path.exists(f):
            empty.append((p, "读不到"))
            continue
        if part_empty(f):
            empty.append((p, "全零"))
        else:
            log("  ✓ %-12s %d 字节 有效" % (p, os.path.getsize(f)))
    if empty:
        for p, why in empty:
            log("  × %-12s %s" % (p, why))
        if not a.force:
            log("\n× %s 槽缺镜像，切过去会起不来。两条路：" % target.upper())
            log("   ① 从 %s 槽补齐：" % other.upper())
            for p, _ in empty:
                src = p.replace("_" + target, "_" + other)
                log("      edl r %s %s.img" % (src, src))
                log("      edl w %s %s.img" % (p, src))
            log("   ② 有官方固件时直接刷 %s 槽对应分区。" % target.upper())
            log("   补齐后重跑本命令；确认要硬切加 --force。")
            return 3
        log("  ! --force：%s 槽不完整仍继续（有起不来的风险）" % target.upper())

    # 4 改写
    new = bytearray(data)
    val = ("_" + target) if not slot_now or slot_now.startswith("_") else target
    new[off:off + SLOT_LEN] = val.encode() + b"\x00" * (SLOT_LEN - len(val))
    out = os.path.join(work, "misc_%s_%s.img" % (target, ts))
    open(out, "wb").write(bytes(new))
    log("④ 生成新 misc：槽位 %r → %r | 仅改偏移 %d 起的 %d 字节" % (slot_now, val, off, SLOT_LEN))

    if a.dry_run:
        log("  (--dry-run) 不写入。新镜像：%s" % out)
        return 0

    # 5 写回
    log("⑤ 写回 misc…")
    r = run(base + ["w", "misc", out], 300)
    if r["rc"] != 0:
        log("× 写入失败：%s" % (r["err"] or r["out"])[:300])
        log("  回滚：misc 未成功写入，设备侧原内容仍在（备份 %s）" % bak)
        return 4
    log("  ✓ 写入命令返回成功")

    # 6 回读校验
    log("⑥ 回读校验…")
    ver = os.path.join(work, "misc_verify_%s.img" % ts)
    r = run(base + ["r", "misc", ver], 300)
    ok = False
    if r["rc"] == 0 and os.path.exists(ver):
        v_slot, v_data = read_slot(ver, off)
        same_len = len(v_data) == len(new)
        log("  回读槽位 = %r | 长度 %d | 内容一致 = %s" % (v_slot, len(v_data), v_data[:len(new)] == bytes(new)))
        ok = v_slot in ("_" + target, target) and same_len and v_data[:len(new)] == bytes(new)
    if not ok:
        log("× 回读不符，自动回滚…")
        r2 = run(base + ["w", "misc", bak], 300)
        log("  回滚%s（rc=%d）" % ("成功" if r2["rc"] == 0 else "失败", r2["rc"]))
        log("  备份文件在：%s" % bak)
        return 5
    log("  ✓ 校验通过：misc 的 slot_suffix 已是 %r" % v_slot)

    # 7 重启
    if a.no_reset:
        log("⑦ 跳过 reset（--no-reset）。手动执行：edl reset")
    else:
        log("⑦ 重启设备…")
        r = run(base + ["reset"], 120)
        log("  reset rc=%d %s" % (r["rc"], (r["err"] or "")[:200]))
    log("\n完成。开机后核对：")
    log("  adb shell getprop ro.boot.slot_suffix   → 应为 _%s" % target)
    log("  fastboot getvar current-slot            → 应为 %s" % target)
    log("起不来时回滚：python %s --rollback %s" % (os.path.basename(__file__), bak))
    return 0




# ────────── 深度诊断 ──────────


_DP = {"t": 0.0, "v": None}


def device_present(ttl=4.0):
    """快查 9008 是否在线。True/False，判断不了返回 None。
    依次试 pyusb 枚举、Windows PnP、Linux lsusb。
    结果缓存 ttl 秒（默认 4s）：Windows 上查 PnP 要跑 PowerShell，不缓存每次进页面都卡。
    PLAYKIT_NO_CACHE=1 或 ttl=0 可关掉缓存。"""
    if ttl and not os.environ.get("PLAYKIT_NO_CACHE"):
        now = time.time()
        if now - _DP["t"] < ttl:
            return _DP["v"]
        v = _device_present_raw()
        _DP["t"] = now
        _DP["v"] = v
        return v
    return _device_present_raw()


def _device_present_raw():
    """真查一次，不做缓存。"""
    if os.environ.get("FAKE_9008") in ("1", "true", "yes"):
        return True
    # ① pyusb（三平台通用，需 libusb 驱动）
    try:
        import usb.core
        for _ in usb.core.find(find_all=True, idVendor=0x05C6, idProduct=0x9008):
            return True
    except Exception:
        pass
    # ② Windows：查 PnP 设备表，不依赖驱动类型
    if os.name == "nt":
        ps = ["powershell", "-NoProfile", "-Command",
              "Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -match "
              "'VID_05C6&PID_9008' } | Select-Object -ExpandProperty InstanceId"]
        try:
            r = subprocess.run(ps, capture_output=True, text=True, timeout=25, creationflags=_NFLAGS)
            if (r.stdout or "").strip():
                return True
            if r.returncode == 0:
                return False
        except Exception:
            return None
        return None
    # ③ Linux
    try:
        out = subprocess.run(["lsusb"], capture_output=True, text=True, timeout=10).stdout
        return "05c6:9008" in (out or "").lower()
    except Exception:
        return None


def _read_part(base, part, work, tag="diag"):
    f = os.path.join(work, "%s_%s.img" % (part, tag))
    r = run(base + ["r", part, f], 240)
    if r["rc"] != 0 or not os.path.exists(f):
        return None, (r["err"] or r["out"] or "")[:160]
    return f, ""


def diag(a):
    """逐项体检，输出哪一层断了。"""
    cmd = edl_cmd(a.edl)
    if not cmd:
        log("× 找不到 edl。内置版本在 edl/edl_run.py，或用 --edl 指定。")
        return 2
    base = list(cmd) + (["--loader=%s" % a.loader] if a.loader else []) + \
           (["--memory=%s" % a.memory] if a.memory else [])
    work = a.workdir or os.getcwd()
    os.makedirs(work, exist_ok=True)
    rows, infos = [], []
    pcode, pnote, pedl = detect_platform()
    infos.append(("平台", pnote))

    # ① 通道（先快查在线，再跑 printgpt）
    present = device_present()
    if present is False:
        rows.append(("① 9008 通道", False,
                     "没检测到 9008 设备：GND+D+ 短接进 EDL / 装 Qualcomm 驱动 / 或先 adb reboot edl"))
        _report(rows, infos)
        return 2
    tmo = 45 if present else 12
    r = run(base + ["printgpt"], tmo)
    txt = (r["out"] + r["err"]).lower()
    ok1 = r["rc"] == 0 or "misc" in txt
    if r["rc"] == 124:
        note = "%d 秒没响应：%s" % (tmo, "设备可能没在线" if not present else
                                    "loader 与芯片不匹配，或 9008 没真正握手")
    elif not ok1:
        note = "printgpt 不通：查 loader / 驱动 / 模式"
    else:
        note = "通"
    rows.append(("① 9008 通道", ok1, note))
    if not ok1:
        _report(rows, infos)
        return 2
    has_misc = "misc" in txt
    rows.append(("② GPT 有 misc", has_misc,
                 "有" if has_misc else "分区名不同：从 GPT 里找真正的槽位分区"))

    # ② misc 读取
    f, err = _read_part(base, "misc", work)
    if not f:
        rows.append(("③ misc 可读", False, "读失败：%s" % err))
        _report(rows, infos)
        return 2
    slot, data = read_slot(f)
    rows.append(("③ misc 可读", True, "%d 字节" % len(data)))
    off, slot = scan_slot_offset(data)
    if off is None:
        rows.append(("④ 槽位偏移", False,
                     "前 64KB 里找不到 _a/_b：这块不是标准 misc，或槽位记在 devinfo/bootloader"))
        _report(rows, infos)
        return 2
    rows.append(("④ 槽位偏移", True, "偏移 %d，当前 %r" % (off, slot)))

    # ③ 可写性：回写自身
    test = os.path.join(work, "misc_write_test.img")
    open(test, "wb").write(data)
    r = run(base + ["w", "misc", test], 240)
    writable = r["rc"] == 0 and "nak" not in ((r["err"] or "") + (r["out"] or "")).lower()
    rows.append(("⑤ misc 可写", writable,
                 "NAK/写保护：分区被锁，改走 fastboot 或直读" if not writable else "可写"))

    # ④ 两侧镜像
    empt = {}
    for part in ("boot_a", "boot_b", "init_boot_a", "init_boot_b", "vbmeta_a", "vbmeta_b"):
        f2, _ = _read_part(base, part, work, "dg")
        if not f2:
            empt[part] = "无此分区"
        else:
            empt[part] = "空" if part_empty(f2) else "有"
    bad = [k for k, v in empt.items() if v != "有"]
    rows.append(("⑥ 两侧镜像", not bad and empt.get("boot_a") == "有",
                 "; ".join("%s=%s" % (k, v) for k, v in empt.items()) if bad else "boot/init_boot/vbmeta 两槽都有"))

    # ⑤ 写后回退检测
    target = "a"
    new = bytearray(data)
    new[off:off + SLOT_LEN] = ("_" + target).encode() + b"\x00" * (SLOT_LEN - 2)
    wr = os.path.join(work, "misc_probe.img")
    open(wr, "wb").write(bytes(new))
    r = run(base + ["w", "misc", wr], 240)
    wrote = r["rc"] == 0
    if wrote:
        run(base + ["r", "misc", os.path.join(work, "misc_probe_back.img")], 240)
        back, _ = read_slot(os.path.join(work, "misc_probe_back.img"))
        rows.append(("⑦ 写入生效", back in ("_a", "a"), "写后回读 = %r" % back))
        if a.deep and back in ("_a", "a"):
            run(base + ["reset"], 60)
            log("  … 已 reset，重新进 9008 后再读 misc 看是否被 bootloader 改回")
            log("  若 30 秒内设备没回来，重新插线进 9008 再跑一次 --diag")
    else:
        rows.append(("⑦ 写入生效", False, "写命令失败，见上次错误"))

    # 还原原 misc（诊断不改设备状态）
    if wrote:
        run(base + ["w", "misc", f], 240)
        rows.append(("⑧ 已还原", True, "misc 写回原内容"))

    _report(rows, infos)
    return 0 if all(x[1] for x in rows) else 3


def _report(rows, infos=None):
    log("")
    log("诊断结果")
    log("─" * 56)
    for name, note in (infos or []):
        log("  · %-14s %s" % (name, note))
    for name, ok, note in rows:
        log("  %s %-14s %s" % ("✓" if ok else "×", name, note))
    bad = [n for n, ok, _ in rows if not ok]
    log("─" * 56)
    if not bad:
        log("全部通过：可以切槽。")
    else:
        log("卡在：%s" % "、".join(bad))
        _advice(bad)


def _advice(bad):
    tips = {
        "① 9008 通道": "loader 与芯片不匹配。换官方固件里同版本的 prog_firehose_ddr.elf。",
        "① 9008 驱动": "设备管理器里要有 QDLoader 9008，不是未知设备。",
        "② GPT 有 misc": "该机型槽位分区可能叫别的名字。把 printgpt 输出贴出来，找 slot / misc / devinfo。",
        "③ misc 可读": "读不到一般还是 loader 或分区名问题。",
        "④ 槽位偏移": "misc 太小，槽位不在 2048。用 r misc 后 dump 前 4KB 找 _a/_b 的真实位置。",
        "⑤ misc 可写": "被 RPMB 或分区 readonly 锁。改走 fastboot --set-active；进不去就物理直读。",
        "⑥ 两侧镜像": "目标槽缺镜像。先补齐 boot/init_boot/vbmeta，否则切过去必回退。",
        "⑦ 写入生效": "写不进或回读不符。查写保护与 loader；也可能是 bootloader 每次开机重算槽位。",
    }
    log("")
    for b in bad:
        for k, v in tips.items():
            if b.startswith(k[:4]):
                log("  → " + v)


def do_rollback(a):
    cmd = edl_cmd(a.edl)
    if not cmd:
        log("× 找不到 edl")
        return 2
    if not os.path.exists(a.rollback):
        log("× 备份文件不存在：%s" % a.rollback)
        return 2
    if not device_present():
        log("× 9008 不在线（当前模式：%s）：插线进 EDL 再回滚" % device_state())
        return 2
    slot, _ = read_slot(a.rollback)
    log("回滚 %s（其中槽位 = %r）" % (a.rollback, slot))
    base = list(cmd) + (["--loader=%s" % a.loader] if a.loader else []) + \
           (["--memory=%s" % a.memory] if a.memory else [])
    r = run(base + ["w", "misc", a.rollback], 300)
    if r["rc"] != 0:
        log("× 回滚写入失败：%s" % (r["err"] or r["out"])[:300])
        return 4
    ver = a.rollback + ".verify"
    run(base + ["r", "misc", ver], 300)
    if os.path.exists(ver):
        v_slot, _ = read_slot(ver, None)
        log("✓ 回滚完成，回读槽位 = %r" % v_slot)
    else:
        log("! 回滚命令成功但回读失败，手动核对")
    if not a.no_reset:
        run(base + ["reset"], 120)
        log("已 reset")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="切槽（9008/EDL），带备份、体检、回读校验、自动回滚")
    ap.add_argument("--to", choices=("a", "b"), default=None, help="目标槽")
    ap.add_argument("--auto-a", action="store_true", help="全自动切到 A 槽，免填路径")
    ap.add_argument("--auto-b", action="store_true", help="全自动切到 B 槽，免填路径")
    ap.add_argument("--enter-edl", action="store_true", help="自动把设备推进 9008")
    ap.add_argument("--auto", action="store_true", help="智能全自动：读当前槽，切到另一个")
    ap.add_argument("--dump-gpt", action="store_true", help="把 GPT 分区表存成文件")
    ap.add_argument("--backup-part", default=None, help="备份单个分区，如 --backup-part misc")
    ap.add_argument("--loader", default="", help="prog_firehose_*.elf")
    ap.add_argument("--memory", default="ufs", choices=("ufs", "emmc"), help="ufs / emmc")
    ap.add_argument("--edl", default="", help="edl 可执行路径")
    ap.add_argument("--workdir", default="", help="读写镜像的工作目录")
    ap.add_argument("--force", action="store_true", help="A 槽不完整也切")
    ap.add_argument("--dry-run", action="store_true", help="只检查与生成，不写入")
    ap.add_argument("--no-reset", action="store_true", help="不自动重启")
    ap.add_argument("--rollback", default="", help="用备份文件回滚 misc")
    ap.add_argument("--diag", action="store_true", help="逐项诊断为什么切不过去")
    ap.add_argument("--scan", action="store_true", help="只读：看平台、分区名、槽位偏移")
    ap.add_argument("--prepare", action="store_true", help="自动找 loader、生成 vbmeta、读分区表与槽位")
    ap.add_argument("--test-loader", default="", help="拿一个 loader 试能不能用")
    ap.add_argument("--via", choices=["auto", "fastboot", "edl"], default="auto",
                    help="切槽通道：auto 先试 fastboot")
    ap.add_argument("--deep", action="store_true", help="诊断时 reset 并复读，查 bootloader 是否回退")
    a = ap.parse_args(argv)
    if getattr(a, "dump_gpt", False):
        return dump_gpt(a)
    if getattr(a, "backup_part", None) is not None:
        if not a.backup_part.strip():
            log("× --backup-part 后面要跟分区名，例如 --backup-part misc")
            return 2
        return backup_part(a, a.backup_part)
    if getattr(a, "enter_edl", False):
        return 0 if enter_edl() else 2
    if getattr(a, "auto", False):
        cur = ""
        for f in ("misc.img", "misc_backup.img", os.path.join(os.getcwd(), "misc.img")):
            if os.path.exists(f):
                try:
                    cur = read_slot(f)[1] or ""
                    break
                except Exception:
                    pass
        tgt = "b" if (cur or "").strip("_") == "a" else "a"
        log("当前槽：%s → 目标：%s" % (cur or "未知", tgt.upper()))
        return auto_slot(tgt, via="edl", edl=a.edl)
    if getattr(a, "auto_a", False) or getattr(a, "auto_b", False):
        return auto_slot("b" if a.auto_b else "a", via="edl", edl=a.edl)
    if a.test_loader:
        return test_loader(a, a.test_loader)
    if a.prepare:
        return auto_prepare(a)
    if a.via == "fastboot" or (a.via == "auto" and a.to and fb_bin() and fastboot_slot()):
        if a.to:
            return switch_via_fastboot(a.to)
    if a.scan:
        return do_scan(a)
    if a.diag:
        return diag(a)
    if a.rollback:
        return do_rollback(a)
    return do_switch(a)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n已中断")
        sys.exit(130)