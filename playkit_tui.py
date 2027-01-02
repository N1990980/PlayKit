#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PlayKit · 玩机工具箱（控制台）

按键
  1-32 分组      d 全部      i 设备      t 切槽      m 模块      s 自检
  q 退出       3.12 直达    组内 27 条一页（n 下页 p 上页）
  条目页  e 执行  c 复制  b 返回  q 退出
"""
import json, os, re, shutil, subprocess, sys, textwrap, time

# Windows 下跑外部命令时不弹黑窗（Linux/macOS 为 0）
_NFLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0

from version import APP, SUB, VERSION as VER

W = 68


class C:
    R = ""
    D = ""
    H = ""
    G = ""
    W_ = ""
    BAD = ""
    RK = ""
    RK2 = ""


def _color_on():
    C.R = "\033[0m"
    C.D = "\033[2m"
    C.H = "\033[38;5;180m"
    C.G = "\033[38;5;108m"
    C.W_ = "\033[38;5;246m"
    C.BAD = "\033[38;5;174m"
    C.RK = "\033[1;38;2;255;0;0m"      # 纯红 #FF0000，加粗
    C.RK2 = "\033[1;97;48;2;190;0;0m"  # 白字红底，标后果


def _vt():
    if os.name != "nt":
        return True
    try:
        import ctypes
        k = ctypes.windll.kernel32
        h = k.GetStdHandle(-11)
        m = ctypes.c_uint32()
        if k.GetConsoleMode(h, ctypes.byref(m)):
            k.SetConsoleMode(h, m.value | 4)
        return True
    except Exception:
        return False


def _fix_io():
    """Windows 控制台默认 cp936，中文输出会 UnicodeEncodeError。"""
    for st in (sys.stdout, sys.stderr):
        try:
            if hasattr(st, "reconfigure"):
                st.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    try:
        os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    except Exception:
        pass


def init():
    _fix_io()
    if os.name == "nt":
        os.system("chcp 65001 >nul 2>nul")
        os.system("title %s %s" % (APP, SUB))
        ok = _vt()
    else:
        ok = True
    if ok and not os.environ.get("NO_COLOR"):
        _color_on()


def app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


BASE = app_dir()


_ST = [None]


def _st_ref():
    """slot_tool 只 import 一次，避免每次进页面重复走模块初始化。"""
    if _ST[0] is None:
        import slot_tool as m
        _ST[0] = m
    return _ST[0]


_VT = [None]


def _vt_on():
    """Windows 控制台开 VT 处理；成功返回 True。"""
    if os.name != "nt":
        return True
    try:
        import ctypes
        k = ctypes.windll.kernel32
        h = k.GetStdHandle(-11)
        m = ctypes.c_uint32()
        if not k.GetConsoleMode(h, ctypes.byref(m)):
            return False
        return bool(k.SetConsoleMode(h, m.value | 0x0004))
    except Exception:
        return False


def clear():
    if _VT[0] is None:
        _VT[0] = _vt_on()
    if _VT[0]:
        try:
            sys.stdout.write("\n\033[H\033[2J\033[3J")
            sys.stdout.flush()
            return
        except Exception:
            _VT[0] = False
    os.system("cls" if os.name == "nt" else "clear")


def wid(s):
    """显示宽度：东亚宽/全角算 2，框线等 ambiguous 算 1，ASCII 算 1。"""
    import unicodedata as _u
    n = 0
    for c in s:
        if c < "\x80":
            n += 1
            continue
        n += 2 if _u.east_asian_width(c) in ("W", "F") else 1
    return n


def pad(s, n):
    d = n - wid(s)
    return s + " " * d if d > 0 else s


def rpad(s, n):
    d = n - wid(s)
    return " " * d + s if d > 0 else s


def cut(s, n):
    o, cur = "", 0
    for ch in s:
        cw = 2 if ord(ch) > 127 else 1
        if cur + cw > n:
            return o + "…"
        o += ch
        cur += cw
    return o


def hr(ch="─"):
    return C.W_ + ch * W + C.R


def wrap_body(text, n):
    out = []
    for para in text.split("\n"):
        if not para.strip():
            out.append("")
            continue
        out.extend(textwrap.wrap(para, n) or [""])
    return out


SHORT = {
    "surface": ("明面", "官方能做的"),
    "hidden": ("隐藏", "入口之外"),
    "playful": ("基础", "adb / fastboot / 9008"),
    "root": ("root", "Magisk / KSU / APatch"),
    "root_hide": ("藏root", "反检测"),
    "anticheat": ("反作弊", "被扫的点"),
    "cheat": ("外挂", "原理与识别"),
    "edl9008": ("9008", "Sahara / Firehose / loader"),
    "force_unlock": ("强解", "改标志 / 绕校验 / 硬改"),
    "adapt": ("适配", "覆盖到哪 / 边界在哪"),
    "xiaomi14": ("米14", "houji 专档"),
    "playgod": ("玩机全知", "问题与做法"),
    "chain": ("引导链", "PBL→ABL→boot"),
    "qcom": ("高通", "9008 / Firehose"),
    "mtk": ("MTK", "BROM / SPFT"),
    "other": ("其他平台", "麒麟/Exynos/展锐"),
    "romtool": ("ROM 工具", "官方包与刷机工具"),
    "mod": ("模块", "Magisk/LSPosed/KSU"),
    "spoof": ("改机", "属性/指纹/设备码"),
    "diag": ("诊断", "logcat/pstore"),
    "hard": ("硬件", "短接/测试点"),
    "perf": ("性能", "调频/温控/显示"),
    "net": ("抓包", "证书/tcpdump"),
    "backup": ("备份", "全盘/单分区"),
    "auto": ("自动化", "adb/scrcpy"),
    "safe": ("安全", "解锁后果与红线"),
    "brand": ("机型专档", "各品牌刷机差异"),
    "toolk": ("工具链", "adb/fastboot/edl"),
    "fix": ("故障速查", "对症状找原因"),
    "flow": ("场景流程", "换件/救砖/root"),
    "adv": ("进阶", "解包/注入/编译"),
    "read": ("读懂检测", "四层检测点"),
    "cmd": ("命令速查", "能直接抄"),
    "faq": ("常见问答", "为什么"),
    "edge": ("边界与风险", "什么时候停手"),
    "term": ("术语表", "PBL/AVB/ARB"),
    "part": ("分区详解", "每个分区干什么"),
    "fwfmt": ("固件格式", "payload/tar/ofp"),
    "proto": ("刷机协议", "fastboot/EDL/Odin"),
    "soc": ("芯片平台", "8Gen3/天玑9300"),
    "model": ("机型细化", "逐机型代号"),
    "code": ("错误码", "0x0B/ARB/FAILED"),
    "sdk": ("检测 SDK", "ACE/易盾/EAC"),
    "kernel": ("内核驱动", "编译/ftrace"),
    "svc": ("系统服务", "SF/相机/音频"),
    "tool1": ("工具详解", "magiskboot/avbtool"),
    "cmd2": ("命令扩展", "查分区查日志"),
    "root2": ("root 深水", "Magisk/KSU/APatch"),
    "anti2": ("反作弊深水", "内核态/服务端"),
    "unlock2": ("解锁深水", "各厂政策"),
    "edl2": ("9008 深水", "loader/Sahara 八步"),
    "msm": ("小米专档", "HyperOS/ARB"),
    "data": ("数据救援", "FBE/误删恢复"),
    "perf2": ("性能深调", "调频/温控/IO"),
    "misc2": ("冷知识", "为什么"),
    "cheat2": ("外挂深水", "内存/il2cpp/DMA"),
    "cert": ("证书签名", "AVB/APK/证书"),
    "first": ("新手路径", "第一天做什么"),
    "repa": ("维修硬件", "换屏/换电池/BGA"),
    "net2": ("网络射频", "基带/频段/APN"),
    "decide": ("决策判断", "要不要做"),
    "ref": ("参考表", "速查"),
    "oss": ("开源资源", "GitHub 仓库与用法"),
}


def load_caps():
    """读 capabilities.json；首次解析后落 pickle 缓存，二次起近零耗时。
    用 mtime+size 校验，源文件一改缓存自动失效。"""
    import pickle
    for d in (BASE, getattr(sys, "_MEIPASS", "")):
        if not d:
            continue
        p = os.path.join(d, "capabilities.json")
        if not os.path.exists(p):
            continue
        try:
            st = os.stat(p)
            key = (int(st.st_mtime), st.st_size)
        except OSError:
            key = None
        pk = p + ".pkl"
        if key and not os.environ.get("PLAYKIT_NO_CACHE"):
            try:
                with open(pk, "rb") as f:
                    k2, data = pickle.load(f)
                if k2 == key:
                    return data
            except Exception:
                pass
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
        if key and not os.environ.get("PLAYKIT_NO_CACHE"):
            try:
                tmp = pk + ".tmp"
                with open(tmp, "wb") as f:
                    pickle.dump((key, data), f, protocol=4)
                os.replace(tmp, pk)
            except Exception:
                pass
        return data
    raise SystemExit("capabilities.json 不在程序目录")


RISKS = [
    ("解 BL",          "数据当场清空，失保，TEE 降级，检测掉级"),
    ("上锁回官方",     "部分机型仍留解锁痕，STRONG 等级回不去"),
    ("刷错机型包",     "变砖，只能 9008 线刷或拆机直读"),
    ("ARB 降级",       "熔丝熔断，永久砖，售后也可能拒修"),
    ("写分区断电",     "分区表损坏，数据全丢，救回也是残的"),
    ("误擦 persist",   "指纹失效、自动亮度乱跳、WiFi 连不上"),
    ("误擦 modemst",   "无信号、IMEI 空、只剩 2G，要重写 NV"),
    ("三星解锁",       "Knox 熔断，支付/健康/安全文件夹永久废"),
    ("装不明模块",     "等于给全权限，后门能读你全盘"),
    ("公网开 adb",     "任何人可 pull 你的照片、账号、聊天记录"),
    ("短接点接错",     "烧供电、主板报废，修不如换"),
    ("关校验后 OTA",   "升级必失败，以后只能手工线刷"),
    ("改设备码",       "运营商侧识别异常，账号连坐，且属违法"),
    ("GSI 不匹配",    "花屏、触摸失灵、甚至开不了机"),
]


def risk_box(tight=False):
    """极鲜艳红色的风险提示框：每条写清「用了之后会怎样」。"""
    if tight:
        print("  %s⚠ 用了之后会怎样：解 BL 清数据失保、刷错包变砖、ARB 熔断不可逆%s"
              % (C.RK, C.R))
        return
    inner = W - 4
    bar = "─" * (inner + 2)
    print("  %s┌%s┐%s" % (C.RK, bar, C.R))
    print("  %s│%s %s │%s" % (C.RK, C.RK, pad("⚠ 风 险 · 用了之后会怎样", inner), C.R))
    print("  %s├%s┤%s" % (C.RK, bar, C.R))
    for act, bad in RISKS:
        left = pad(cut(act, 12), 12)
        right = pad(cut(bad, inner - 15), inner - 15)
        print("  %s│%s %s%s%s %s→%s %s%s%s %s│%s" % (
            C.RK, C.R,
            C.RK, left, C.R,
            C.RK, C.R,
            C.RK2, right, C.R,
            C.RK, C.R))
    print("  %s└%s┘%s" % (C.RK, bar, C.R))


def menu(caps):
    clear()
    total = sum(len(g["items"]) for g in caps["groups"])
    print()
    print("  %s%s%s  %s%s · %d 项%s" % (C.H, APP, C.R, C.W_, SUB, total, C.R))
    print()
    risk_box()
    print()
    print("  " + hr())
    print()
    gs = caps["groups"]
    # 一律单列，自上而下严格按条数升序（小在上，大在下）
    for i, g in enumerate(gs, 1):
        short, note = SHORT.get(g["id"], (g["name"], ""))
        hot = C.H if g["id"] == "edl9008" else C.R
        print("  %s%2d%s  %s%s%s  %s%3d%s  %s%s%s" % (
            C.W_, i, C.R,
            hot, pad(cut(short, 12), 12), C.R,
            C.W_, len(g["items"]), C.R,
            C.D, cut(note, 22), C.R))
    print()
    print("  " + hr())
    keys = ("d", "全部"), ("i", "设备"), ("t", "切槽"), ("m", "模块"), ("x", "附加"), ("s", "自检"), ("q", "退出")
    line = "   "
    for k, name in keys:
        line += "%s%s%s %s%s%s   " % (C.H, k, C.R, C.D, name, C.R)
    print(line)
    print()


def group(g, idx):
    while True:
        clear()
        risk_box(tight=True)
        print()
        try:
            _st = _st_ref()
            if _st.device_present():
                print("  %s● 检测到 9008 设备在线%s  %s按 t → 2 一把全自动切回 A%s"
                      % (C.G, C.R, C.D, C.R))
                print()
        except Exception:
            pass
        short, note = SHORT.get(g["id"], (g["name"], ""))
        print()
        print("  %s%s%s  %s%s  ·  %d 条%s" % (
            C.H, short, C.R, C.W_, note, len(g["items"]), C.R))
        print("  " + hr())
        print()
        items = g["items"]
        per = 27
        pg = 0
        while True:
            clear()
            print()
            tot = max(1, (len(items) + per - 1) // per)
            pg = min(pg, tot - 1)
            print("  %s%s%s  %s%d 条 · 第 %d/%d 页%s"
                  % (C.H, g["name"], C.R, C.D, len(items), pg + 1, tot, C.R))
            print("  " + hr())
            print()
            st = pg * per
            for i, it in enumerate(items[st:st + per], st + 1):
                print("  %s%3d.%02d%s  %s" % (C.W_, idx, i, C.R, cut(it["name"], W - 18)))
            print()
            print("  " + hr())
            print("   %s编号看全文 · n 下页 · p 上页 · b 返回 · q 退出%s" % (C.D, C.R))
            c2 = input("\n   %s›%s " % (C.H, C.R)).strip().lower()
            if c2 in ("b", ""):
                return
            if c2 == "q":
                raise SystemExit(0)
            if c2 == "n":
                pg = min(pg + 1, tot - 1); continue
            if c2 == "p":
                pg = max(pg - 1, 0); continue
            if c2.isdigit():
                k2 = int(c2)
                if 1 <= k2 <= len(items):
                    item(items[k2 - 1], note, "%d.%d" % (idx, k2))
                    continue


def item(it, short="", label=""):
    clear()
    print()
    print("  %s%s%s%s%s" % (C.H, label + "  " if label else "",
                             it["name"], C.R,
                             (C.D + "   " + short + C.R) if short else ""))
    print("  " + hr())
    extra = False
    if it.get("need") and it["need"] not in ("见正文",):
        print("  %s依赖%s  %s" % (C.W_, C.R, it["need"]))
        extra = True
    if it.get("risk"):
        print("  %s注意%s  %s%s%s" % (C.BAD, C.R, C.BAD, it["risk"], C.R))
        extra = True
    if extra:
        print()
    for ln in wrap_body(it.get("cmd", ""), W - 6):
        print("  " + ln)
    print()
    cmd = it.get("cmd", "")
    lines = exec_lines(cmd)
    print("  " + hr())
    keys = "c 复制"
    if lines:
        keys = "e 执行(%d 条)   %s" % (len(lines), keys)
    print("   %s%s   b 返回   q 退出%s" % (C.D, keys, C.R))
    c = input("\n   %s›%s " % (C.H, C.R)).strip().lower()
    if c == "c":
        clip(cmd)
    elif c == "e" and lines:
        entry_run(lines)
    if c == "q":
        raise SystemExit(0)


def fix_args(line):
    """执行前把能自动补的补上：loader 占位、空 vbmeta。"""
    try:
        import slot_tool
    except Exception:
        return line, []
    notes = []
    need_loader = ("--loader" in line) or re.search(r"\bL\.elf\b", line)
    if need_loader:
        lds = slot_tool.find_loaders(BASE)
        if lds:
            if "--loader" in line:
                line = re.sub(r"--loader[= ]\S+", "--loader=%s" % lds[0], line)
            else:
                line = re.sub(r"\bL\.elf\b", lds[0], line)
            notes.append("loader 用 %s" % os.path.basename(lds[0]))
        else:
            notes.append("没找到 loader：把 prog_firehose_ddr.elf 放进来，或放官方固件 zip")
    if re.search(r"\bvbmeta\.img\b", line):
        cand = os.path.join(BASE, "vbmeta.img")
        if not os.path.exists(cand):
            blank = slot_tool.ensure_vbmeta(BASE)
            line = re.sub(r"\bvbmeta\.img\b", os.path.basename(blank), line)
            notes.append("vbmeta.img 换成 4KB 全零空包")
    return line, notes


def entry_run(lines):
    """逐条真跑，输出贴回界面。"""
    import re
    for i, line in enumerate(lines, 1):
        line, notes = fix_args(line)
        print()
        print("  %s[%d/%d] $ %s%s" % (C.W_, i, len(lines), line, C.R))
        for nt in notes:
            print("  %s· %s%s" % (C.D, nt, C.R))
        miss = []
        for m in re.findall(r"[\w./\\-]+\.(?:img|elf|bin|zip|apk)", line):
            if not (os.path.isabs(m) or os.path.exists(os.path.join(BASE, m))):
                miss.append(m)
        if miss:
            print("  %s参数文件不在本目录：%s%s" % (C.H, ", ".join(miss[:3]), C.R))
            print("  %s可以先从设备读出来再跑，例如：edl r boot_a %s%s"
                  % (C.D, miss[0], C.R))
        low = " " + line.lower() + " "
        if any(d in low for d in DANGER):
            print("  %s这条会动设备数据%s" % (C.BAD, C.R))
            k = input("   输入 y 继续，其他跳过： ").strip().lower()
            if k != "y":
                print("   跳过")
                continue
        rc, out, err = run_line(line)
        body = (out or "").strip()
        if body:
            for ln in body.splitlines()[:30]:
                print("  " + ln)
        tail = (err or "").strip()
        if tail:
            for ln in tail.splitlines()[:12]:
                print("  " + C.BAD + ln + C.R)
        col = C.G if rc == 0 else C.BAD
        print("  %s退出码 %d%s" % (col, rc, C.R))
    input("   %s回车继续%s " % (C.D, C.R))


def clip(text):
    try:
        if os.name == "nt":
            try:
                p = subprocess.Popen(["clip"], stdin=subprocess.PIPE,
                                     creationflags=_NFLAGS)
                p.communicate(text.encode("utf-16le"))
                if p.returncode not in (0, None):
                    raise OSError("clip rc=%s" % p.returncode)
            except Exception:
                subprocess.run(["powershell", "-NoProfile", "-Command",
                                "$input | Set-Clipboard"], input=text.encode("utf-8"),
                               check=False)
        else:
            subprocess.run(["xclip", "-selection", "clipboard"], input=text.encode(), check=False)
        print("   %s已复制 %d 字%s" % (C.G, len(text), C.R))
    except Exception as ex:
        print("   %s复制失败：%s%s" % (C.BAD, ex, C.R))
    time.sleep(0.6)


def page(title, note=""):
    clear()
    print()
    print("  %s%s%s%s" % (C.H, title, C.R, (C.D + "   " + note + C.R) if note else ""))
    print("  " + hr())
    print()


def foot(prompt="回车返回"):
    print()
    print("  " + hr())
    # 非交互（管道 / 重定向 / 脚本调用 / stdin=NUL）：不等回车，避免无限等待
    try:
        if not sys.stdin.isatty():
            return
    except Exception:
        return
    try:
        input("   %s%s%s " % (C.D, prompt, C.R))
    except (EOFError, KeyboardInterrupt):
        pass


def detect():
    page("设备", "GND+D+ 短接可救黑砖")
    for n in ("adb", "fastboot", "edl"):
        p = tool_path(n)
        mark = "%s在%s" % (C.G, C.R) if p else "%s缺%s" % (C.D, C.R)
        if p:
            tail = p
        else:
            exe = os.path.join(BASE, "platform-tools", n + ".exe")
            tail = ("内置 %s.exe（Windows 下生效）" % n) if os.path.exists(exe) else (
                "内置版见 edl/edl_run.py" if n == "edl" else "内置和 PATH 都没有")
        print("   %s%-9s%s %s  %s%s%s" % (C.W_, n, C.R, mark, C.D, tail, C.R))
    print()
    if os.name == "nt":
        try:
            ps = ("Get-PnpDevice -PresentOnly | "
                  "Where-Object { $_.InstanceId -match 'VID_05C6&PID_9008' } | "
                  "Select-Object -ExpandProperty FriendlyName")
            r = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                               capture_output=True, text=True, timeout=20,
                               creationflags=_NFLAGS)
            v = (r.stdout or "").strip()
            s = ("%s在线%s  %s%s%s" % (C.G, C.R, C.D, v, C.R)) if v else (C.D + "没有" + C.R)
            print("   %s9008%s     %s" % (C.W_, C.R, s))
        except Exception:
            print("   %s9008%s     %s需 PowerShell%s" % (C.W_, C.R, C.D, C.R))
    else:
        try:
            out = subprocess.run(["lsusb"], capture_output=True, text=True, timeout=8).stdout
            s = ("%s在线%s" % (C.G, C.R)) if "05c6:9008" in out.lower() else (C.D + "没有" + C.R)
            print("   %s9008%s     %s" % (C.W_, C.R, s))
        except Exception:
            print("   %s9008%s     %s无 lsusb%s" % (C.W_, C.R, C.D, C.R))
    foot()


def module():
    clear()
    print()
    print("  %s模块%s  %s生成 Magisk 模块 zip%s" % (C.H, C.R, C.D, C.R))
    print("  " + hr())
    print()
    name = input("   名字 ﹥ ").strip() or "未命名模块"
    mid = input("   id   ﹥ ").strip() or "playkit_mod"
    page("模块", os.path.basename(name))
    try:
        import playkit
        r = playkit.build_module(name, mid, outdir=BASE)
        print("   %s写好了%s  %s  %.1f KB" % (C.G, C.R, os.path.basename(r["path"]), r["size"] / 1024))
        print("   %s%s%s" % (C.D, ", ".join(r["files"]), C.R))
    except Exception as ex:
        print("   %s失败%s  %s" % (C.BAD, C.R, ex))
    foot()


def selfcheck():
    page("自检", "在设备上跑，电脑上跑没意义")
    try:
        import playkit
        r = playkit.run_selfcheck_on_device(BASE)
        body = (r.get("out") or "").strip()
        if body:
            for ln in body.splitlines()[:60]:
                col = C.G if "PASS" in ln else (C.BAD if "FAIL" in ln else C.R)
                print("   " + col + ln + C.R)
        else:
            print("   %s%s%s" % (C.BAD, r.get("err") or "没输出", C.R))
        if r.get("hint"):
            print()
            print("   %s%s%s" % (C.D, r["hint"], C.R))
    except Exception as ex:
        print("   %s失败%s  %s" % (C.BAD, C.R, ex))
    foot()


def tool_path(name):
    """内置 platform-tools 优先（仅 Windows），edl 走随包脚本，否则回落 PATH。"""
    if name == "edl":
        for rel in (("edl", "edl_run.py"), ("edl", "edl.py"), ("edl", "edl")):
            cand = os.path.join(BASE, *rel)
            if os.path.exists(cand):
                return cand
    base = os.path.join(BASE, "platform-tools")
    exts = (".exe",) if os.name == "nt" else ("",)
    for ext in exts:
        cand = os.path.join(base, name + ext)
        if os.path.exists(cand):
            return cand
    return shutil.which(name) or shutil.which(name + ".exe") or ""


def exec_lines(cmd):
    """从条目正文抽出可执行命令。
    兼容：行首编号、【标签】、中文注释、分号串联、--loader=L.elf 占位。"""
    import re
    out = []
    for line in (cmd or "").splitlines():
        t = line.strip()
        if not t or t.startswith("#"):
            continue
        t = re.sub(r"^[\s\d.、)\-•·①-⑳]+", "", t)
        t = re.sub(r"^【[^】]*】\s*", "", t)
        m = re.search(r"(?<![A-Za-z0-9_])(adb|fastboot|edl)\s", t)
        if not m:
            continue
        seg = t[m.start():]
        seg = re.split(r"[\u4e00-\u9fff]", seg)[0].strip()
        seg = seg.split("#")[0].strip().rstrip("；;,、。")
        for part in seg.split(";"):
            part = part.strip()
            if not part:
                continue
            head = part.split()[0]
            if head in ("adb", "fastboot", "edl") and cmd_ok(part):
                out.append(part)
    return out[:6]


EDL_SUB = {"printgpt", "gpt", "r", "w", "e", "p", "peek", "poke", "reset", "power",
           "setactiveslot", "dump", "write", "erase", "info", "modules", "dmesg",
           "lfuse", "rfuse", "raw", "rawdump", "rawread", "rawwrite", "nand", "branch"}
ADB_SUB = {"devices", "shell", "push", "pull", "install", "uninstall", "logcat",
           "exec-out", "sideload", "reboot", "root", "unroot", "forward", "reverse",
           "wait-for-device", "get-state", "bugreport", "tcpip", "connect",
           "disconnect", "keygen", "emu", "remount", "disable-verity", "enable-verity"}
FB_SUB = {"devices", "getvar", "flash", "flashing", "reboot", "oem", "erase", "format",
          "set_active", "update", "fetch", "stage", "continue", "help", "boot",
          "getvar-all", "flash-all", "unlock", "lock", "reboot-bootloader"}


def cmd_ok(line):
    """校验命令是否符合工具真实语法：任一位是已知子命令即算成立。"""
    toks = line.split()
    if not toks:
        return False
    tool, rest = toks[0], toks[1:]
    if not rest:
        return tool in ("adb", "fastboot")
    if tool == "edl":
        return any(t.lstrip("-").split("=")[0] in EDL_SUB for t in rest)
    if tool == "adb":
        return any(t in ADB_SUB for t in rest)
    if tool == "fastboot":
        return any(t in FB_SUB for t in rest) or any(
            t.startswith("--") for t in rest)
    return False


DANGER = ("erase", "format", " flash ", "flash ", " wipe", " -w", "--set-active",
          "w ", " write", " delete", "destroy", "oem lock")


def run_line(cmd):
    """跑一条命令。edl 走内置启动器，其余用 shell 以支持重定向。"""
    import re
    head = cmd.split()[0]
    if head == "edl":
        try:
            import slot_tool
            pre = slot_tool.edl_cmd("")
        except Exception:
            pre = []
        if not pre:
            return 127, "", "没有 edl（内置和 PATH 都没找到）"
        argv = list(pre) + cmd.split()[1:]
        try:
            r = subprocess.run(argv, capture_output=True, text=True, timeout=180, cwd=BASE)
            return r.returncode, r.stdout or "", r.stderr or ""
        except subprocess.TimeoutExpired:
            return 124, "", "180 秒超时（可能没等到 9008）"
        except Exception as ex:
            return 1, "", str(ex)
    real = tool_path(head.lower().replace(".exe", ""))
    if not real:
        return 127, "", "没有 %s（内置和 PATH 都没找到）" % head
    if real != head:
        cmd = '"%s"' % real + cmd[len(head):]
    env = dict(os.environ)
    pt = os.path.join(BASE, "platform-tools")
    if os.path.isdir(pt):
        env["PATH"] = pt + os.pathsep + env.get("PATH", "")
        env["ANDROID_HOME"] = BASE
    argv = shlex.split(cmd, posix=(os.name != "nt"))
    if os.name == "nt":
        argv = [a.strip('"') for a in argv]
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=180, cwd=BASE, env=env,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return r.returncode, r.stdout or "", r.stderr or ""
    except subprocess.TimeoutExpired:
        return 124, "", "180 秒超时"
    except Exception as ex:
        return 1, "", str(ex)


def find_loader():
    import glob
    for d in (BASE, os.getcwd(), getattr(sys, "_MEIPASS", "")):
        if not d:
            continue
        for pat in ("prog_firehose*.elf", "*firehose*.elf", "*.elf"):
            h = sorted(glob.glob(os.path.join(d, pat)),
                       key=lambda x: (os.path.getsize(x), os.path.basename(x)))
            if h:
                return h[0]
    return ""


def slot_args(t, extra=()):
    a = ["--to", t]
    ld = find_loader()
    if ld:
        a += ["--loader", ld]
    return a + ["--workdir", BASE] + list(extra)


def slot_status():
    page("槽位", "只读 misc")
    import slot_tool
    present = slot_tool.device_present()
    if present is False:
        print("   %s9008 不在线%s   %s插线进 EDL 再查%s" % (C.BAD, C.R, C.D, C.R))
        foot()
        return
    ld = find_loader()
    if not ld:
        print("   %s没找到 loader%s   %sprog_firehose_ddr.elf 放同目录%s" % (C.BAD, C.R, C.D, C.R))
        foot()
        return
    cmd = slot_tool.edl_cmd("")
    if not cmd:
        print("   %s没有 edl%s   %s内置版应在 edl/edl_run.py%s" % (C.BAD, C.R, C.D, C.R))
        foot()
        return
    base = list(cmd) + ["--loader=%s" % ld, "--memory=ufs"]
    tmp = os.path.join(BASE, "misc_status.img")
    r = slot_tool.run(base + ["r", "misc", tmp], 60)
    if r["rc"] != 0 or not os.path.exists(tmp):
        print("   %s读不到 misc%s" % (C.BAD, C.R))
        for ln in (r["err"] or r["out"] or "")[:120].splitlines()[:3]:
            print("   " + C.D + ln + C.R)
        print("   %s先确认 9008 在线、loader 匹配%s" % (C.D, C.R))
    else:
        val, data = slot_tool.read_slot(tmp)
        print("   misc   %s%d 字节%s" % (C.W_, len(data), C.R))
        print("   槽     %s%s%s" % (C.H, val, C.R))
        print("")
        print("   %s对一下：adb shell getprop ro.boot.slot_suffix%s" % (C.D, C.R))
    foot()


def slot_dumpgpt():
    import slot_tool
    clear()
    print()
    print("  %s存 GPT 分区表%s  %s救砖时对照用%s" % (C.H, C.R, C.D, C.R))
    print("  " + hr())
    print()
    print("   %s全自动：自己找 loader、自己认证、自己写文件%s" % (C.D, C.R))
    print()
    rc = slot_tool.dump_gpt(slot_tool.argparse.Namespace(edl="", loader=""))
    print()
    if rc == 0:
        print("  %s✓ 已保存 gpt_*.txt，用记事本打开就是分区表%s" % (C.G, C.R))
    else:
        print("  %s× 返回 %d，看上面那行原因%s" % (C.BAD, rc, C.R))
    foot()


def slot_bakpart():
    import slot_tool
    clear()
    print()
    print("  %s备份单个分区%s" % (C.H, C.R))
    print("  " + hr())
    print()
    print("   常用：misc  boot_a  boot_b  vbmeta_a  persist  modemst1")
    print()
    part = input("   分区名（回车默认 misc）› ").strip() or "misc"
    print()
    rc = slot_tool.backup_part(slot_tool.argparse.Namespace(edl="", loader=""), part)
    print()
    if rc == 0:
        print("  %s✓ 备份好了，文件名 %s_*.img%s" % (C.G, part, C.R))
    else:
        print("  %s× 返回 %d%s" % (C.BAD, rc, C.R))
    foot()


def slot_edl():
    """自动把设备推进 9008。"""
    import slot_tool
    clear()
    print()
    print("  %s自动进 9008%s  %s推一把%s" % (C.H, C.R, C.D, C.R))
    print("  " + hr())
    print()
    print("  %s它会自己判断设备在哪个模式：%s" % (C.D, C.R))
    print("     adb 在线      →  adb reboot edl")
    print("     fastboot 在线  →  fastboot oem edl，不支持再试 reboot edl")
    print("     已 9008        →  直接通过")
    print("     都不在          →  给手动按键步骤")
    print()
    print("  %s现在开始…%s" % (C.G, C.R))
    print()
    ok = slot_tool.enter_edl()
    print()
    if ok:
        print("  %s✓ 设备在 9008 了，接着按 t→2 切槽%s" % (C.G, C.R))
        print("  %s  注意：进 9008 后别停太久，认证要趁挑战串还空着%s" % (C.D, C.R))
    else:
        print("  %s× 没推进去%s" % (C.BAD, C.R))
        print("     手动：拔线 → 长按电源 20 秒 → 音量+ 和音量- 一起按住插线")
        print("     或者短接工程点（主板 GND + D+）")
    foot()


def slot_hwid():
    """内置设备握手表：341 条 HWID，按数值升序（小在上、大在下）。"""
    import slot_tool
    rows = slot_tool.load_hwid_table()
    per = 18
    page = 0
    q = ""
    while True:
        clear()
        risk_box(tight=True)
        print()
        try:
            _st = _st_ref()
            if _st.device_present():
                print("  %s● 检测到 9008 设备在线%s  %s按 t → 2 一把全自动切回 A%s"
                      % (C.G, C.R, C.D, C.R))
                print()
        except Exception:
            pass
        shown = slot_tool.hwid_find(q) if q else rows
        total = max(1, (len(shown) + per - 1) // per)
        page = min(page, total - 1)
        print()
        print("  %s设备握手表%s  %s%d 条 HWID · 按数值升序（小在上、大在下）%s"
              % (C.H, C.R, C.D, len(shown), C.R))
        print("  " + hr())
        if q:
            print("  %s筛选「%s」%s" % (C.G, q, C.R))
        print()
        print("   %s%-4s %-18s %-4s %-18s %s%s" % (C.D, "#", "HWID", "份", "PKHash", "平台猜测", C.R))
        print("   " + "─" * 72)
        start = page * per
        for i, (hw, v) in enumerate(shown[start:start + per], start + 1):
            print("   %-4d %-18s %-4d %-18s %s"
                  % (i, hw, v.get("count", 0),
                     (v.get("pkhash") or [""])[0][:16],
                     slot_tool.hwid_guess(hw)[:22]))
        print()
        print("  %s第 %d/%d 页%s   %s输入：数字跳页 · /词 搜索 · 空回车返回%s"
              % (C.D, page + 1, total, C.R, C.D, C.R))
        raw = input("   %s›%s " % (C.H, C.R)).strip()
        if raw == "":
            return
        if raw == "n":
            page = min(page + 1, total - 1)
            continue
        if raw == "p":
            page = max(page - 1, 0)
            continue
        if raw.startswith("/"):
            q = raw[1:]
            page = 0
            continue
        if raw.isdigit():
            page = int(raw) - 1
            continue
        q = raw
        page = 0


def slot_auto(target):
    """全自动：自己找 loader、自己认证、自己切、自己校验。"""
    import slot_tool
    clear()
    print()
    print("  %s全自动切槽 → %s 槽%s" % (C.H, target.upper(), C.R))
    print("  " + hr())
    print()
    print("  %s不用填任何路径。它自己会去这些地方找 loader：%s" % (C.D, C.R))
    print("     桌面 / 下载 / 文档 / 固件 / 各盘根目录 / 本目录 / images")
    print()
    print("  %s先决条件%s  手机必须刚刚断电重进 9008（挑战串是空的）" % (C.BAD, C.R))
    print()
    print("  %s现在开始，别关窗口…%s" % (C.G, C.R))
    print()
    rc = slot_tool.auto_slot(target, via="edl")
    print()
    if rc == 0:
        print("  %s✓ 成了。拔线，按电源，等 1-2 分钟开机。%s" % (C.G, C.R))
    elif rc == 2:
        print("  %s× 没成。看上面的候选列表：%s" % (C.BAD, C.R))
        print("     ① 有没有列出 xbl_s_devprg_ns.melf")
        print("     ② 没有 → 把解压出来的 images 文件夹放到桌面再试")
        print("     ③ 有但全失败 → 说明认证没过，回 t→11 看铁律")
    else:
        print("  %s× 返回 %d，把上面输出整段发我%s" % (C.BAD, rc, C.R))
    foot()


def slot_noauth():
    import slot_tool
    clear()
    print()
    print("  %s免授权 EDL%s  %s绕过小米 sig 认证%s" % (C.H, C.R, C.D, C.R))
    print("  " + hr())
    print()
    print("   %s原理%s  骁龙 firehose 的 sig 认证是 RSA-2048 解出随机挑战串。" % (C.G, C.R))
    for ln in wrap_body("挑战串只在设备收到 sig req 后才生成；设备断电后新鲜进 "
                        "9008 时挑战为空，比较循环被跳过，一段纯填充的 256 字节 "
                        "blob 就能过。", W - 14):
        print("        " + C.D + ln + C.R)
    print()
    print("   %s铁律%s  每试一次都要先断电重进 9008。" % (C.BAD, C.R))
    for ln in wrap_body("任何工具只要发过一次 req，挑战串就生成，本次作废。",
                        W - 20):
        print("        " + C.D + ln + C.R)
    print()
    print("   ① 拔线 → 长按电源 20 秒 → 重进 9008")
    print("   ② 立刻跑下面这条，中间别碰任何别的工具")
    print()
    print("   %s命令%s" % (C.G, C.R))
    print("     slot_tool.py --test-loader <loader路径>")
    print("     通了就 slot_tool.py --to a --loader <loader路径>")
    print()
    g = None
    code, model = slot_tool.read_model()
    if code:
        g = slot_tool.model_guide(code)
    if g and g[1].get("fw_url"):
        print("   %s你的 loader 在这%s" % (C.G, C.R))
        for ln in wrap_body(os.path.basename(g[1]["fw_url"]), W - 14):
            print("     " + C.D + ln + C.R)
        print("     包内路径 images/xbl_s_devprg_ns.melf（1651152 字节）")
    else:
        print("   %sloader%s  houji_images_*.tgz 里的 images/xbl_s_devprg_ns.melf" % (C.G, C.R))
    print()
    print("   %s补丁状态%s  已内置 edl/edlclient/Library/Modules/xiaomi.py" % (C.G, C.R))
    print("             两条历史 blob 依次试，只发 sig 从不发 req")
    print()
    print("   %s成功标志%s  不再出现「需要签名设备」，分区大小出真实数字" % (C.G, C.R))
    foot()


def slot_guide():
    import io, contextlib, slot_tool
    clear()
    print()
    print("  %s机型指引%s  %s查这台机器该走哪条路%s" % (C.H, C.R, C.D, C.R))
    print("  " + hr())
    print()
    code, model = slot_tool.read_model()
    if code:
        print("   %s识别到 %s（%s）%s" % (C.G, code, model or "型号未知", C.R))
    else:
        print("   %s没连上 adb，手动输入代号（如 houji）%s" % (C.D, C.R))
        code = input("   %s代号›%s " % (C.H, C.R)).strip().lower()
    g = slot_tool.model_guide(code) if code else None
    print()
    if not g:
        print("   %s机型库里没有这个代号%s" % (C.H, C.R))
        print("   %s常见的：houji 小米14 / shennong 14Pro / aurora 14Ultra%s" % (C.D, C.R))
        print("   %s      zhudi 小米13 / mondrian K60Pro / alioth 小米11%s" % (C.D, C.R))
        foot()
        return
    k, info = g
    print("   %s%s%s  %s%s%s" % (C.H, info["name"], C.R, C.W_, info["platform"], C.R))
    print()
    if info.get("hos3"):
        print("   HOS3      %s（Android %s）" % (info["hos3"], info.get("android", "")))
    if info.get("hos4"):
        print("   HOS4      %s" % info["hos4"])
    print("   切槽      %s" % ("fastboot --set-active" if info.get("via") in ("fastboot", "both")
                              else "9008 或 fastboot"))
    print()
    if info.get("edl") == "auth":
        print("   %s9008 走不通%s" % (C.BAD, C.R))
        for ln in wrap_body(info.get("why", ""), W - 8):
            print("     " + C.D + ln + C.R)
        print()
        print("   下一步：")
        print("     %s1%s  插线 → 开 USB 调试 → 按 t→8 用 fastboot 切，三秒完成" % (C.H, C.R))
        print("     %s2%s  变砖 → 线下售后网点（唯一能碰 EDL 的正规口）" % (C.H, C.R))
        print("     %s3%s  要 loader → 授权服务商 / 网点账号，外部没有免费版" % (C.H, C.R))
    else:
        print("   %s9008 可用%s  %s%s%s" % (C.G, C.R, C.D, info.get("loader", ""), C.R))
        print()
        print("   下一步：按 t→7 备齐，再 t→2 / t→3 切")
    if info.get("fw_url"):
        print()
        print("   官方固件：")
        for ln in wrap_body(info["fw_url"], W - 8):
            print("     " + ln)
        print("     md5 %s（%s）" % (info["fw_md5"], info["fw_size"]))
    foot()


def slot_try_loader():
    """自动列出本机所有 loader，由小到大排列，逐个试，不用输入任何东西。"""
    import slot_tool
    clear()
    print()
    print("  %s试 loader（全自动）%s  %s自己找、自己排、自己试%s" % (C.H, C.R, C.D, C.R))
    print("  " + hr())
    print()
    print("  %s正在扫本机…%s" % (C.D, C.R))
    lds = slot_tool.match_loaders("", "", slot_tool.auto_loaders())
    if not lds:
        print()
        print("  %s一个都没找到%s" % (C.BAD, C.R))
        print("  把 xbl_s_devprg_ns.melf 或 prog_firehose_ddr.elf 放桌面/下载/本目录")
        foot()
        return
    print()
    print("   找到 %d 个（由小到大）：" % len(lds))
    for i, f in enumerate(lds, 1):
        print("     %-2d %-44s %6.0f KB" % (i, os.path.basename(f)[:44], os.path.getsize(f) / 1024))
    print()
    print("  %s逐个试，成功即停。先确认手机在 9008。%s" % (C.G, C.R))
    for i, f in enumerate(lds, 1):
        print()
        print("  %s[%d/%d] %s%s" % (C.H, i, len(lds), os.path.basename(f), C.R))
        a = slot_tool.argparse.Namespace(edl="", loader=f, memory="ufs")
        rc = slot_tool.test_loader(a, f)
        print("        返回 %s" % rc)
        if rc == 0:
            print("  %s✓ 这份能用：%s%s" % (C.G, f, C.R))
            print("  接着按 t→2 / t→3 就能切")
            break
    else:
        print()
        print("  %s全部试过都不行%s  按 t→11 看认证那条路" % (C.BAD, C.R))
    foot()



def slot_fb():
    clear()
    print()
    print("  %sfastboot 直通%s  %s不用 loader、不用 9008%s" % (C.H, C.R, C.D, C.R))
    print("  " + hr())
    print()
    import io, contextlib, slot_tool
    b = slot_tool.fb_bin()
    print("   fastboot  %s%s%s" % (C.G if b else C.BAD, b or "没找到", C.R))
    cur = slot_tool.fastboot_slot() if b else None
    if cur:
        print("   当前槽    %s%s%s" % (C.H, cur[0], C.R))
        print("   解锁      %s%s%s" % (C.G if cur[1] else C.BAD,
                                      "unlocked" if cur[1] else "locked", C.R))
    else:
        print("   %s没看到 fastboot 设备：adb reboot bootloader 先%s" % (C.D, C.R))
    print()
    print("  " + hr())
    print()
    print("   1  切 A      2  切 B      b  回去")
    print()
    k = input("   %s›%s " % (C.H, C.R)).strip().lower()
    if k in ("1", "2"):
        t = "a" if k == "1" else "b"
        print()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = slot_tool.switch_via_fastboot(t)
        for ln in buf.getvalue().splitlines():
            x = ln.strip()
            col = C.G if x.startswith("✓") else (C.BAD if x.startswith("×") else
                                                (C.H if x.startswith("=") else C.R))
            print("  " + col + ln + C.R)
        print()
        print("   %s结论：%s%s" % (C.D, {0: "切好了", 2: "条件不够", 4: "写失败",
                                      5: "回读不符"}.get(rc, "退出码 %d" % rc), C.R))
        foot()


def slot_prep():
    clear()
    print()
    print("  %s备齐条件%s  %s一次把缺的找齐、造好%s" % (C.H, C.R, C.D, C.R))
    print("  " + hr())
    print()
    import io, contextlib, types, slot_tool
    buf = io.StringIO()
    ns = types.SimpleNamespace(edl="", loader=find_loader(), memory="ufs",
                               workdir=BASE, deep=False, to="a")
    with contextlib.redirect_stdout(buf):
        rc = slot_tool.auto_prepare(ns)
    for ln in buf.getvalue().splitlines():
        t = ln.strip()
        col = C.G if t.startswith("✓") else (C.BAD if t.startswith("×") else
                                            (C.H if t.startswith("!") or t.startswith("结论") else C.R))
        print("  " + col + ln + C.R)
    print()
    print("   %s结论：%s%s" % (C.D, "齐了，可以直接切" if rc == 0 else "上面 × 与 ! 是要补的", C.R))
    foot()


def slot_scan():
    clear()
    print()
    print("  %s平台与偏移%s  %s只读，不改设备%s" % (C.H, C.R, C.D, C.R))
    print("  " + hr())
    print()
    import io, contextlib, types, slot_tool
    buf = io.StringIO()
    ns = types.SimpleNamespace(edl="", loader=find_loader(), memory="ufs",
                               workdir=BASE, deep=False, to="a")
    with contextlib.redirect_stdout(buf):
        rc = slot_tool.do_scan(ns)
    for ln in buf.getvalue().splitlines():
        t = ln.strip()
        col = C.G if t.startswith("✓") else (C.BAD if t.startswith("×") else
                                            (C.H if t.startswith("结论") else C.R))
        print("  " + col + ln + C.R)
    print()
    print("   %s结论：%s%s" % (C.D, "可切" if rc == 0 else "先看上面 × 那几行", C.R))
    foot()


def slot_diag():
    clear()
    print()
    print("  %s诊断%s  %s逐项查，卡在哪一层%s" % (C.H, C.R, C.D, C.R))
    print("  " + hr())
    print()
    import io, contextlib, types, slot_tool
    buf = io.StringIO()
    ns = types.SimpleNamespace(edl="", loader=find_loader(), memory="ufs",
                               workdir=BASE, deep=False, to="a")
    with contextlib.redirect_stdout(buf):
        rc = slot_tool.diag(ns)
    for ln in buf.getvalue().splitlines():
        s2 = ln.strip()
        if s2.startswith("✓"):
            print("  " + C.G + ln + C.R)
        elif s2.startswith("×"):
            print("  " + C.BAD + ln + C.R)
        elif s2.startswith("→"):
            print("  " + C.H + ln + C.R)
        elif s2.startswith("─"):
            print("  " + C.W_ + ln + C.R)
        else:
            print("  " + ln)
    print()
    print("   %s结论：%s%s" % (C.D,
          "能切" if rc == 0 else "先解决上面 × 那几项", C.R))
    foot()


def slot_go(t):
    clear()
    print()
    print("  %s切到 %s 槽%s" % (C.H, t.upper(), C.R))
    print("  " + hr())
    print()
    import io, contextlib, slot_tool
    # 先试 fastboot：已解锁的 A/B 机型一条命令就够
    if slot_tool.fb_bin() and slot_tool.fastboot_slot():
        print("  %s走 fastboot（不用 loader）%s" % (C.D, C.R))
        print()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = slot_tool.switch_via_fastboot(t)
        for ln in buf.getvalue().splitlines():
            x = ln.strip()
            col = C.G if x.startswith("✓") else (C.BAD if x.startswith("×") else
                                                (C.H if x.startswith("=") else C.R))
            print("  " + col + ln + C.R)
        print()
        print("   %s结论：%s%s" % (C.D, {0: "切好了", 2: "条件不够", 4: "写失败",
                                      5: "回读不符"}.get(rc, "退出码 %d" % rc), C.R))
        foot()
        return
    if not slot_tool.fb_bin():
        print("  %s没有 fastboot%s   %s内置 platform-tools 里应有 fastboot.exe%s"
              % (C.BAD, C.R, C.D, C.R))
        print()
        print("   %s这台走 9008 需要 loader，先按 t→7 看缺什么%s" % (C.D, C.R))
        foot()
        return
    if slot_tool.device_present() is False:
        print("  %s9008 也不在线%s   %s插线进 EDL，或开机后 adb reboot bootloader%s"
              % (C.BAD, C.R, C.D, C.R))
        foot()
        return
    print("  %s没看到 fastboot 设备，改走 9008%s" % (C.D, C.R))
    print()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = slot_tool.main(slot_args(t))
    for ln in buf.getvalue().splitlines():
        s = ln.strip()
        col = C.R
        if s.startswith("✓"):
            col = C.G
        elif s.startswith("×"):
            col = C.BAD
        elif s.startswith("!") or s.startswith("="):
            col = C.H
        print("  " + col + ln + C.R)
    print()
    msg = {0: ("切好了", C.G), 2: ("环境不对", C.BAD), 3: ("目标槽是空的", C.BAD),
           4: ("没写进去", C.BAD), 5: ("回读不符，已退回", C.BAD)}
    t2, col = msg.get(rc, ("退出码 %d" % rc, C.W_))
    print("   %s%s%s" % (col, t2, C.R))
    foot()


def extra_menu():
    """附加工具：环境自检 / 备份清单 / 固件校验 / 只读侦察 / 报告导出。"""
    import tools_extra as te
    while True:
        clear()
        risk_box(tight=True)
        print()
        print("  %s附加工具%s  %s只读 / 备份 / 校验，不改设备%s" % (C.H, C.R, C.D, C.R))
        print("  " + hr())
        print()
        print("   1  环境自检（Python / adb / fastboot / edl / loader）")
        print("   2  本地备份清单（镜像大小与时间）")
        print("   3  固件包校验（sha256 / md5，可比对预期 md5）")
        print("   4  只读设备侦察（型号 / 版本 / 槽位 / 应用，不写入）")
        print("   5  导出环境与设备报告（Markdown）")
        print("   0  返回")
        c = input("\n   %s›%s " % (C.H, C.R)).strip().lower()
        if c in ("0", "q", "返回"):
            return
        if c == "1":
            e = te.env_check()
            print("\n  Python %s｜%s" % (e["python"], e["platform"]))
            for n, p in e["tools"].items():
                print("  %-9s %s" % (n, p or "缺失"))
            print("  loader  %d 个" % e["loader_count"])
            if e["missing"]:
                print("  缺项：%s" % "、".join(e["missing"]))
            input("\n   回车继续")
        elif c == "2":
            rows = te.list_backups()
            print("\n  本地备份 %d 个：" % len(rows))
            for b in rows:
                print("  %-28s %8.1f KB  %s" % (b["name"], b["size_kb"], b["mtime"]))
            input("\n   回车继续")
        elif c == "3":
            fp = input("   固件包路径： ").strip().strip('"')
            if not fp:
                continue
            md5 = input("   预期 md5（留空只算不比对）： ").strip().lower()
            r = te.fw_check(fp, md5 or None)
            if not r.get("ok"):
                print("  %s" % r.get("err", "校验失败"))
            else:
                print("  文件：%s（%.2f MB）" % (r["name"], r["size_mb"]))
                print("  sha256：%s" % r["sha256"])
                print("  md5　：%s" % r["md5"])
                if r["match"] is not None:
                    print("  校验：%s" % ("一致 ✓" if r["match"] else "不一致 ✗"))
            input("\n   回车继续")
        elif c == "4":
            r = te.adb_scan()
            if not r.get("ok"):
                print("\n  %s" % r.get("err", "侦察失败"))
            else:
                print("\n  型号：%s（%s）" % (r["model"], r["device"]))
                print("  定制：%s｜安卓：%s｜槽位：%s" % (r["mod_device"], r["android"], r["slot"]))
                print("  第三方应用：%d 个" % r["third_count"])
                if r.get("foreground"):
                    print("  前台：%s" % r["foreground"])
                dev = te.match_device(r)
                if dev:
                    print("  档案：%s（EDL %s）" % (dev.get("name", ""), dev.get("edl", "—")))
            input("\n   回车继续")
        elif c == "5":
            p = te.export_report()
            print("\n  报告已导出：%s" % p)
            input("\n   回车继续")


def slot_menu():
    while True:
        clear()
        risk_box(tight=True)
        print()
        try:
            _st = _st_ref()
            if _st.device_present():
                print("  %s● 检测到 9008 设备在线%s  %s按 t → 2 一把全自动切回 A%s"
                      % (C.G, C.R, C.D, C.R))
                print()
        except Exception:
            pass
        print()
        print("  %s切槽%s  %s9008 / EDL%s" % (C.H, C.R, C.D, C.R))
        print("  " + hr())
        print()
        print("   0  诊断（切不过去时先跑这个）")
        print("   8  fastboot 直通切槽（不用 loader，推荐）")
        print("   9  试一个 loader 能不能用")
        print("  10  机型指引（这台 loader 通不通）")
        print("  11  免授权 EDL（sig 认证绕过）")
        print("  12  一键切 A（全自动，什么都不用填）")
        print("  13  一键切 B（全自动，什么都不用填）")
        print("  14  设备握手表（341 条 HWID，小在上大在下）")
        print("  15  自动进 9008（adb/fastboot 推一把）")
        print("  16  存 GPT 分区表（落成 txt）")
        print("  17  备份单个分区（misc / boot_a …）")
        print("   6  看平台与槽位偏移（只读）")
        print("   7  备齐条件（找 loader、生成 vbmeta、读表）")
        print("   1  看现在在哪个槽")
        print("   2  切 A")
        print("   3  切 B")
        print("   4  回滚")
        print("   5  出去")
        print()
        print("   %sloader  %s%s" % (C.D, find_loader() or "没找到，放同目录", C.R))
        print("  " + hr())
        c = input("\n   %s›%s " % (C.H, C.R)).strip()
        if c == "0":
            slot_diag()
        elif c == "6":
            slot_scan()
        elif c == "8":
            slot_fb()
        elif c == "9":
            slot_try_loader()
        elif c == "10":
            slot_guide()
        elif c == "11":
            slot_noauth()
        elif c in ("12", "13"):
            slot_auto("a" if c == "12" else "b")
        elif c == "14":
            slot_hwid()
        elif c == "15":
            slot_edl()
        elif c == "16":
            slot_dumpgpt()
        elif c == "17":
            slot_bakpart()
        elif c == "7":
            slot_prep()
        elif c == "1":
            slot_status()
        elif c == "2":
            slot_auto("a")
        elif c == "3":
            slot_auto("b")
        elif c == "4":
            import io, contextlib, slot_tool
            _b = [f for f in os.listdir(BASE) if f.startswith("misc_backup_")]
            baks = sorted(_b, key=lambda x: (os.path.getsize(os.path.join(BASE, x)), x))
            if not baks:
                page("回滚")
                print("   没有 misc_backup_*.img")
                foot()
                continue
            page("回滚", "选一个")
            for i, b in enumerate(baks[:8], 1):
                print("   %s%d%s  %s" % (C.W_, i, C.R, b))
            print()
            print("  " + hr())
            k = input("\n   %s›%s " % (C.H, C.R)).strip()
            if k.isdigit() and 1 <= int(k) <= len(baks[:8]):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    slot_tool.main(["--rollback", os.path.join(BASE, baks[int(k) - 1]),
                                    "--workdir", BASE])
                clear()
                print()
                for ln in buf.getvalue().splitlines():
                    col = C.G if ln.startswith("✓") else (C.BAD if ln.startswith("×") else C.R)
                    print("   " + col + ln + C.R)
                foot()
        elif c in ("5", ""):
            return


def alls(caps):
    clear()
    print()
    print("  %s全部%s  %s%d 项%s" % (C.H, C.R, C.D, sum(len(g["items"]) for g in caps["groups"]), C.R))
    print("  " + hr())
    for i, g in enumerate(caps["groups"], 1):
        short = SHORT.get(g["id"], (g["name"], ""))[0]
        print()
        print("  %s%s%s %s%d%s" % (C.H, short, C.R, C.W_, len(g["items"]), C.R))
        for j, it in enumerate(g["items"], 1):
            print("   %s%d.%-2d%s %s" % (C.W_, i, j, C.R, it["name"]))
    foot()


def warm():
    """后台预热：caps pickle 缓存 + slot_tool 模块。TUI 启动时悄悄跑，不挡输入。"""
    def job():
        try:
            load_caps()
        except Exception:
            pass
        try:
            _st_ref()
        except Exception:
            pass
    try:
        import threading
        t = threading.Thread(target=job, daemon=True)
        t.start()
        return t
    except Exception:
        job()
        return None


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    init()
    if not argv:
        warm()
    caps = load_caps()

    if "--groups" in argv:
        for i, g in enumerate(caps["groups"], 1):
            print("%d\t%s\t%d" % (i, g["name"], len(g["items"])))
        return 0
    if "--grep" in argv:
        k = argv.index("--grep")
        if k + 1 >= len(argv) or not argv[k + 1].strip():
            print("用法：--grep 关键词   例如 --grep 9008")
            return 2
        q = argv[k + 1].lower()
        hit = 0
        for i, g in enumerate(caps["groups"], 1):
            for j, it in enumerate(g["items"], 1):
                if q in it["name"].lower() or q in g["name"].lower():
                    print("%d.%d\t%s\t%s" % (i, j, g["name"], it["name"]))
                    hit += 1
        print("-- 命中 %d 条" % hit)
        return 0
    if "--hwid" in argv:
        import slot_tool
        k = argv.index("--hwid")
        if k + 1 >= len(argv) or not argv[k + 1].strip():
            print("用法：--hwid 型号/HWID   例如 --hwid 23127PN0CC")
            return 2
        q = argv[k + 1]
        rows = slot_tool.hwid_find(q)
        print("%-18s %-4s %-18s %s" % ("HWID", "份", "PKHash", "平台"))
        for hw, v in rows:
            print("%-18s %-4d %-18s %s" % (hw, v.get("count", 0),
                  (v.get("pkhash") or [""])[0][:16], slot_tool.hwid_guess(hw)))
        print("-- 命中 %d 条" % len(rows))
        return 0
    if "--search" in argv:
        k = argv.index("--search")
        if k + 1 >= len(argv) or not argv[k + 1].strip():
            print("用法：--search 关键词   例如 --search 9008")
            return 2
        q = argv[k + 1].lower()
        hit = []
        for i, g in enumerate(caps["groups"], 1):
            for j, it in enumerate(g["items"], 1):
                n = (it.get("name") or "").lower()
                c = (it.get("cmd") or "").lower()
                if q in n:
                    hit.append((1, i, j, g["name"], it["name"], "标题"))
                elif q in c:
                    hit.append((0, i, j, g["name"], it["name"], "正文"))
        hit.sort(key=lambda x: (x[0], x[1], x[2]))
        for _, i, j, gn, nm, where in hit:
            print("%d.%d\t%s\t%s\t%s" % (i, j, gn, nm, where))
        print("-- 全文命中 %d 条" % len(hit))
        return 0
    if "--stats" in argv:
        gs = caps["groups"]
        tot = sum(len(g["items"]) for g in gs)
        chars = sum(len(it.get("cmd") or "") for g in gs for it in g["items"])
        print("组数      %d" % len(gs))
        print("条目      %d" % tot)
        print("正文字数  %d" % chars)
        print("平均每条  %d 字" % (chars // max(1, tot)))
        print()
        print("%-4s %-18s %6s %8s" % ("序", "组", "条数", "字数"))
        print("-" * 44)
        for i, g in enumerate(gs, 1):
            c = sum(len(it.get("cmd") or "") for it in g["items"])
            print("%-4d %-18s %6d %8d" % (i, g["name"][:18], len(g["items"]), c))
        return 0
    if "--export" in argv:
        k = argv.index("--export")
        fmt = (argv[k + 1] if k + 1 < len(argv) else "md").lower()
        if fmt not in ("md", "markdown", "json"):
            print("只认 md 或 json（收到「%s」）" % fmt)
            return 2
        import time as _t
        out = "PlayKit_export_%s.%s" % (_t.strftime("%Y%m%d_%H%M%S"), "md" if fmt in ("md", "markdown") else "json")
        with open(out, "w", encoding="utf-8") as f:
            if fmt in ("md", "markdown"):
                for g in caps["groups"]:
                    f.write("# %s\n\n" % g["name"])
                    for it in g["items"]:
                        f.write("## %s\n\n%s\n\n" % (it["name"], it.get("cmd") or ""))
            else:
                import json as _j
                _j.dump(caps, f, ensure_ascii=False, indent=1)
        print("已导出 %s（%.1f KB）" % (out, __import__("os").path.getsize(out) / 1024))
        return 0
    if "--fw-list" in argv:
        import tarfile, zipfile as _z
        k = argv.index("--fw-list")
        if k + 1 >= len(argv):
            print("用法：--fw-list 包路径   例如 --fw-list 固件.zip")
            return 2
        fp = argv[k + 1]
        if not os.path.exists(fp):
            print("文件不存在：%s" % fp)
            return 2
        if not fp.lower().endswith((".tgz", ".tar.gz", ".tar", ".zip")):
            print("只认 .tgz / .tar.gz / .tar / .zip（收到「%s」）" % os.path.basename(fp))
            return 2
        size = os.path.getsize(fp) / 1048576
        rows = []
        if fp.lower().endswith((".tgz", ".tar.gz", ".tar")):
            with tarfile.open(fp) as t:
                for m in t.getmembers():
                    if m.isfile():
                        rows.append((m.size, m.name))
        elif fp.lower().endswith(".zip"):
            with _z.ZipFile(fp) as z:
                for i in z.infolist():
                    if not i.is_dir():
                        rows.append((i.file_size, i.filename))
        else:
            print("只认 .tgz / .tar.gz / .zip")
            return 2
        rows.sort(key=lambda x: x[0])
        print("%s  %.1f MB  共 %d 个文件（小在上、大在下）" % (os.path.basename(fp), size, len(rows)))
        print("%10s  %s" % ("大小", "路径"))
        print("-" * 74)
        for sz, nm in rows:
            print("%9.1f KB  %s" % (sz / 1024, nm))
        return 0
    if "--list" in argv:
        for i, g in enumerate(caps["groups"], 1):
            print("[%d] %s（%d）" % (i, g["name"], len(g["items"])))
            for j, it in enumerate(g["items"], 1):
                print("  %d.%d %s" % (i, j, it["name"]))
        return 0
    if "--item" in argv:
        k = argv.index("--item")
        if k + 1 >= len(argv):
            print("用法：--item 组.条   例如 --item 1.1")
            return 2
        raw = argv[k + 1].strip()
        m = re.match(r"^(\d+)\.(\d+)$", raw)
        if not m:
            print("编号写法是 组.条，例如 1.1（收到「%s」）" % raw)
            return 2
        gi, ii = int(m.group(1)), int(m.group(2))
        if not (1 <= gi <= len(caps["groups"])):
            print("没有第 %d 组（一共 %d 组）" % (gi, len(caps["groups"])))
            return 2
        g = caps["groups"][gi - 1]
        if not (1 <= ii <= len(g["items"])):
            print("【%s】没有第 %d 条（一共 %d 条）" % (g["name"], ii, len(g["items"])))
            return 2
        it = g["items"][ii - 1]
        print("【%s】%s\n%s" % (g["name"], it["name"], it["cmd"]))
        return 0
    if "--env-check" in argv:
        import tools_extra as te
        e = te.env_check()
        print("Python %s｜%s" % (e["python"], e["platform"]))
        for n, p in e["tools"].items():
            print("  %-9s %s" % (n, p or "缺失"))
        print("  loader  %d 个" % e["loader_count"])
        if e["missing"]:
            print("  缺项：%s" % "、".join(e["missing"]))
        return 0
    if "--backups" in argv:
        import tools_extra as te
        rows = te.list_backups()
        print("本地备份 %d 个：" % len(rows))
        for b in rows:
            print("  %-28s %8.1f KB  %s" % (b["name"], b["size_kb"], b["mtime"]))
        return 0
    if "--fw-check" in argv:
        import tools_extra as te
        k = argv.index("--fw-check")
        if k + 1 >= len(argv):
            print("用法：--fw-check 固件包 [预期 md5]")
            return 2
        r = te.fw_check(argv[k + 1], argv[k + 2] if k + 2 < len(argv) else None)
        if not r.get("ok"):
            print(r.get("err", "校验失败"))
            return 2
        print("文件：%s（%.2f MB）" % (r["name"], r["size_mb"]))
        print("sha256：%s" % r["sha256"])
        print("md5　：%s" % r["md5"])
        if r["match"] is not None:
            print("校验：%s" % ("一致 ✓" if r["match"] else "不一致 ✗"))
        return 0
    if "--adb-scan" in argv:
        import tools_extra as te
        r = te.adb_scan()
        if not r.get("ok"):
            print(r.get("err", "侦察失败"))
            return 2
        print("型号：%s（%s）" % (r["model"], r["device"]))
        print("定制：%s｜安卓：%s｜槽位：%s" % (r["mod_device"], r["android"], r["slot"]))
        print("第三方应用：%d 个" % r["third_count"])
        if r.get("foreground"):
            print("前台：%s" % r["foreground"])
        return 0
    if "--report" in argv:
        import tools_extra as te
        p = te.export_report()
        print("报告已导出：%s" % p)
        return 0
    if "--detect" in argv:
        detect()
        return 0
    if "--slot-status" in argv:
        import slot_tool
        present = slot_tool.device_present()
        if present is False:
            print("9008 不在线，查不到槽位：插线进 EDL 再跑")
            return 2
        cmd = slot_tool.edl_cmd("")
        if not cmd:
            print("找不到 edl")
            return 2
        ld = find_loader()
        if not ld:
            print("没找到 loader，取不到槽位：把 prog_firehose_ddr.elf 放到本目录")
            return 2
        base = list(cmd) + ["--loader=%s" % ld, "--memory=ufs"]
        tmp = os.path.join(BASE, "misc_status.img")
        r = slot_tool.run(base + ["r", "misc", tmp], 45)
        if r["rc"] != 0:
            print("读 misc 失败：%s" % ((r["err"] or r["out"])[:120].strip()))
            return 2
        val, data = slot_tool.read_slot(tmp)
        print("misc %d 字节 | 槽位 %r" % (len(data), val))
        return 0
    for f, t in (("--slot-a", "a"), ("--slot-b", "b")):
        if f in argv:
            import slot_tool
            return slot_tool.main(slot_args(t))
    if "--rollback" in argv:
        k = argv.index("--rollback")
        if k + 1 >= len(argv) or not argv[k + 1].strip():
            print("用法：--rollback 备份文件   例如 --rollback boot_a_20261213_080106.img")
            return 2
        import slot_tool
        return slot_tool.main(["--rollback", argv[k + 1], "--workdir", BASE])

    FWD = ("--auto", "--auto-a", "--auto-b", "--enter-edl",
           "--scan", "--diag", "--prepare",
           "--test-loader", "--to", "--via",
           "--loader", "--memory", "--force", "--dry-run", "--no-reset",
           "--deep", "--rollback", "--workdir", "--edl",
           "--dump-gpt", "--backup-part")
    idx = None
    for i, x in enumerate(argv):
        if x in FWD or any(x.startswith(f + "=") for f in FWD):
            idx = i
            break
    if idx is not None:
        import slot_tool
        return slot_tool.main(argv[idx:])

    # 非交互终端（管道 / 重定向 / 被脚本调用）不进菜单，否则 input() 直接 EOFError
    if not sys.stdin.isatty():
        print("  当前不是交互终端，无法进入菜单。")
        print("  命令行用法：playkit.py <子命令>     例：playkit.py matrix")
        print("  子命令：device / matrix / module / selfcheck / env / backups / report / fw-check")
        print("  只查数据：playkit_tui.py --stats / --detect / --groups / --search 关键词")
        return 2

    while True:
        menu(caps)
        c = input("   %s›%s " % (C.H, C.R)).strip().lower()
        if c in ("q", "quit", "exit"):
            clear()
            print("\n   %s走了%s\n" % (C.D, C.R))
            return 0
        m = re.match(r"^(\d+)\.(\d+)$", c)
        if m:
            gi, ii = int(m.group(1)), int(m.group(2))
            if 1 <= gi <= len(caps["groups"]):
                g = caps["groups"][gi - 1]
                if 1 <= ii <= len(g["items"]):
                    item(g["items"][ii - 1], SHORT.get(g["id"], (g["name"], ""))[0],
                         "%d.%d" % (gi, ii))
                    continue
            print("   没有 %s 这一条" % c)
            input("   回车继续")
            continue
        if c == "d":
            alls(caps)
            continue
        if c == "i":
            detect()
            continue
        if c == "t":
            slot_menu()
            continue
        if c == "m":
            module()
            continue
        if c == "x":
            extra_menu()
            continue
        if c == "s":
            selfcheck()
            continue
        if "." in c:
            try:
                gi, ii = (int(x) for x in c.split("."))
                g = caps["groups"][gi - 1]
                item(g["items"][ii - 1], SHORT.get(g["id"], ("",))[0])
            except Exception:
                pass
            continue
        if c.isdigit() and 1 <= int(c) <= len(caps["groups"]):
            group(caps["groups"][int(c) - 1], int(c))
            continue


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyboardInterrupt, EOFError):
        print("\n")
        sys.exit(0)
    except BrokenPipeError:
        try:
            sys.stdout.close()
        except Exception:
            pass
        os._exit(0)