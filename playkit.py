#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""小米玩机工具箱（PlayKit）

Windows 桌面应用：内置 45 项明面/隐藏玩机能力、设备检测、模块打包、隐藏自检、能力矩阵界面。

用法：
  PlayKit.exe                     双击打开界面（默认 8765）
  PlayKit.exe device              设备与环境检测
  PlayKit.exe matrix              打印 45 项能力清单
  PlayKit.exe module 名字 包名    生成 Magisk 模块 zip
  PlayKit.exe selfcheck 目录      生成隐藏性自检脚本
  PlayKit.exe serve --port 8765   起界面
"""
import argparse, io, json, os, platform, shutil, subprocess, sys, time, webbrowser, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from version import APP, SUB, VERSION

VERSION = VERSION


def app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


APP_DIR = app_dir()
CAP_PATH = os.path.join(APP_DIR, "capabilities.json")


def cap_path():
    cands = [CAP_PATH]
    meipass = getattr(sys, "_MEIPASS", "")
    if meipass:
        cands.append(os.path.join(meipass, "capabilities.json"))
    for p in cands:
        if os.path.exists(p):
            return p
    return CAP_PATH


def load_caps():
    with open(cap_path(), encoding="utf-8") as f:
        return json.load(f)


def which(*names):
    for n in names:
        p = None
        try:
            from shutil import which as w
            p = w(n)
        except Exception:
            p = None
        if p:
            return p
    return None


def tool_env():
    """子进程 PATH 前面挂 platform-tools，adb 才找得到 AdbWinApi.dll。"""
    env = dict(os.environ)
    pt = os.path.join(APP_DIR, "platform-tools")
    if os.path.isdir(pt):
        env["PATH"] = pt + os.pathsep + env.get("PATH", "")
        env["ANDROID_HOME"] = APP_DIR
    return env


_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def run_cmd(cmd, timeout=30):
    """跑外部命令。传列表，不走 shell —— 否则超时只杀掉 shell，真正的 adb/fastboot 会变成
    孤儿进程继续挂在管道上，导致 subprocess 永远返回不了（fastboot 无设备时会一直打印
    "< waiting for any device >"，就是这个坑）。"""
    args = cmd if isinstance(cmd, (list, tuple)) else [cmd]
    try:
        p = subprocess.run(list(args), capture_output=True, text=True, timeout=timeout,
                           env=tool_env(), creationflags=_NO_WINDOW if os.name == "nt" else 0)
        return {"cmd": " ".join(args), "rc": p.returncode,
                "out": (p.stdout or "").strip()[-4000:], "err": (p.stderr or "").strip()[-2000:]}
    except subprocess.TimeoutExpired:
        return {"cmd": " ".join(args), "rc": -1, "out": "", "err": "超时 %ds" % timeout}
    except Exception as ex:
        return {"cmd": " ".join(args), "rc": -1, "out": "", "err": str(ex)}


# ---------------- 设备与环境 ----------------

def detect():
    info = {"os": platform.system(), "python": platform.python_version(),
            "tools": {}, "devices": {}, "edl_9008": None}
    pt = os.path.join(APP_DIR, "platform-tools")
    builtin = {
        "adb": os.path.join(pt, "adb.exe" if os.name == "nt" else "adb"),
        "fastboot": os.path.join(pt, "fastboot.exe" if os.name == "nt" else "fastboot"),
    }
    for name, cands in (("adb", ("adb", "adb.exe")), ("fastboot", ("fastboot", "fastboot.exe")),
                        ("edl", ("edl", "edl.exe", "edl.py"))):
        b = builtin.get(name, "")
        p = b if (b and os.path.exists(b)) else which(*cands)
        info["tools"][name] = p or ""
    if not info["tools"]["edl"]:
        for cand in (os.path.join(APP_DIR, "edl", "edl_run.py"),
                     os.path.join(APP_DIR, "edl", "edl.py")):
            if os.path.exists(cand):
                info["tools"]["edl"] = cand
                break
    if info["tools"]["adb"]:
        r = run_cmd([info["tools"]["adb"], "devices", "-l"], 15)
        lines = [l for l in r["out"].splitlines()[1:] if l.strip()]
        info["devices"]["adb"] = lines
    if info["tools"]["fastboot"]:
        r = run_cmd([info["tools"]["fastboot"], "devices"], 15)
        info["devices"]["fastboot"] = [l for l in r["out"].splitlines() if l.strip()]
        if info["devices"]["fastboot"]:
            r2 = run_cmd([info["tools"]["fastboot"], "getvar", "current-slot"], 15)
            info["devices"]["fastboot_slot"] = r2["out"] or r2["err"]
        else:
            info["devices"]["fastboot_slot"] = "无 fastboot 设备"
    sysname = platform.system().lower()
    try:
        if sysname == "linux":
            r = run_cmd(["lsusb"], 8)
            info["edl_9008"] = "05c6:9008" in r["out"].lower()
        elif sysname == "windows":
            r = run_cmd(["powershell", "-NoProfile", "-Command",
                         "Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -match "
                         "'VID_05C6&PID_9008' } | Select-Object -ExpandProperty FriendlyName"], 20)
            info["edl_9008"] = bool(r["out"].strip())
        else:
            r = run_cmd(["system_profiler", "SPUSBDataType"], 20)
            info["edl_9008"] = "9008" in r["out"]
    except Exception:
        info["edl_9008"] = None
    return info


# ---------------- 模块打包 ----------------

MODULE_PROP = """id={id}
name={name}
version={version}
versionCode={code}
author={author}
description={desc}
"""

CUSTOMIZE = """#!/system/bin/sh
SKIPUNZIP=0
ui_print "- 安装 {name}"
ui_print "- 版本 {version}"
set_perm_recursive $MODPATH 0 0 0755 0644
"""

SERVICE = """#!/system/bin/sh
# 开机后台执行
( sleep 20
  # 在这里放你的开机动作，例如 resetprop 或启动守护进程
) &
"""


def adb_path():
    """内置 platform-tools 优先，其次 PATH。"""
    exts = (".exe",) if os.name == "nt" else ("",)
    for d in (os.path.join(APP_DIR, "platform-tools"), APP_DIR):
        for e in exts:
            cand = os.path.join(d, "adb" + e)
            if os.path.exists(cand):
                return cand
    return shutil.which("adb") or shutil.which("adb.exe") or ""


def run_selfcheck_on_device(outdir=None):
    """自检脚本是给 Android 设备跑的（/system/bin/sh + getprop）。
    Windows/Linux 主机上没有这些，必须在设备端执行。"""
    p = write_selfcheck(outdir or APP_DIR)
    adb = adb_path()
    if not adb:
        return {"ok": False, "path": p, "out": "", "err": "没有 adb，自检要在设备上跑",
                "hint": "platform-tools 里没有 adb，PATH 里也没有。把 adb.exe 放回 platform-tools/ 再试"}
    r = run_cmd([adb, "get-state"], 15)
    if (r["out"] or "").strip() != "device":
        return {"ok": False, "path": p, "out": "", "err": "设备未连接（adb get-state 不是 device）",
                "hint": "开 USB 调试并授权，或先 adb devices 确认"}
    remote = "/data/local/tmp/" + os.path.basename(p)
    r1 = run_cmd([adb, "push", p, remote], 30)
    if r1["rc"] != 0:
        return {"ok": False, "path": p, "out": r1["out"], "err": r1["err"], "hint": "push 失败"}
    r2 = run_cmd([adb, "shell", "sh", remote], 60)
    return {"ok": r2["rc"] == 0, "path": p, "out": r2["out"], "err": r2["err"], "hint": ""}


def build_module(name, mod_id, version="1.0", author="local", outdir=None, extra_files=None):
    outdir = outdir or APP_DIR
    mod_id = "".join(c for c in mod_id.lower().replace(" ", "_") if c.isalnum() or c in "._-")
    if not mod_id:
        raise RuntimeError("模块 id 需含字母或数字")
    code = int(time.strftime("%Y%m%d"))
    dst = os.path.join(outdir, "%s.zip" % mod_id)
    files = {
        "module.prop": MODULE_PROP.format(id=mod_id, name=name, version=version,
                                          code=code, author=author, desc=name + "（PlayKit 生成）"),
        "customize.sh": CUSTOMIZE.format(name=name, version=version),
        "service.sh": SERVICE,
        "post-fs-data.sh": "#!/system/bin/sh\n# 开机早期执行，适合改属性\n# resetprop ro.debuggable 0\n",
    }
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        for fn, content in files.items():
            z.writestr(fn, content)
        for fn, content in (extra_files or {}).items():
            z.writestr(fn, content)
    ok = zipfile.ZipFile(dst).testzip() is None
    return {"path": dst, "size": os.path.getsize(dst), "files": list(files), "ok": ok,
            "bytes": os.path.getsize(dst)}


# ---------------- 隐藏性自检 ----------------

SELFCHECK = r"""#!/system/bin/sh
# PlayKit 隐藏性自检：逐项打印 PASS/FAIL
echo "=== root 痕迹自检 ==="
chk(){ if [ "$2" = "$3" ]; then echo "PASS  $1"; else echo "FAIL  $1 -> $2"; fi }
chk "su 二进制"      "$(ls /system/bin/su /system/xbin/su /sbin/su 2>/dev/null | wc -l)" "0"
chk "magisk 目录"    "$(ls -d /data/adb/magisk 2>/dev/null | wc -l)" "0"
chk "modules 目录"   "$(ls -d /data/adb/modules 2>/dev/null | wc -l)" "0"
chk "ksu 目录"       "$(ls -d /data/adb/ksu 2>/dev/null | wc -l)" "0"
chk "debuggable"     "$(getprop ro.debuggable)" "0"
chk "build.tags"     "$(getprop ro.build.tags)" "release-keys"
chk "build.type"     "$(getprop ro.build.type)" "user"
chk "magisk 属性"    "$(getprop | grep -ci magisk)" "0"
chk "挂载痕迹"       "$(cat /proc/self/mountinfo 2>/dev/null | grep -ci magisk)" "0"
chk "frida 进程"     "$(ps -A 2>/dev/null | grep -ci frida)" "0"
chk "xposed 类"      "$(ls /system/framework/XposedBridge.jar 2>/dev/null | wc -l)" "0"
chk "SELinux"        "$(getenforce)" "Enforcing"
chk "模块包名"       "$(pm list packages 2>/dev/null | grep -ciE 'magisk|kernelsu|apatch|shamiko')" "0"
echo "=== 依赖面自检 ==="
echo "adb:      $(command -v adb || echo 缺)"
echo "fastboot: $(command -v fastboot || echo 缺)"
echo "edl:      $(command -v edl || echo 缺)"
echo "=== 说明 ==="
echo "全部 PASS 才说明软件层干净；内核驱动型反作弊与 TEE 强完整性另算。"
"""


def write_selfcheck(outdir):
    os.makedirs(outdir, exist_ok=True)
    p = os.path.join(outdir, "selfcheck.sh")
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(SELFCHECK)
    os.chmod(p, 0o755)
    return p


# ---------------- 界面 ----------------

PAGE = r"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__APP__ __VER__</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#0e1014;color:#e7e3da;font:14px/1.65 -apple-system,"Noto Sans SC",sans-serif}
header{padding:22px 22px 10px}h1{margin:0;font-size:20px;letter-spacing:.5px}
.sub{color:#88857d;font-size:12.5px;margin-top:4px}
.tabs{display:flex;gap:8px;padding:12px 22px 0;flex-wrap:wrap}
.tab{background:#181b22;border:1px solid #262a33;color:#b9b5aa;padding:7px 14px;border-radius:8px;cursor:pointer;font-size:13px}
.tab.on{background:#2a2419;border-color:#6b5a34;color:#e6cf9d}
section{padding:16px 22px 60px;display:none}section.on{display:block}
.card{background:#15181f;border:1px solid #242832;border-radius:10px;padding:14px;margin-bottom:10px}
.card h3{margin:0 0 4px;font-size:14px;color:#e2d8bf;font-weight:600}
.card p{margin:0 0 8px;color:#8f8b83;font-size:12.5px}
code{display:block;background:#0b0d11;border:1px solid #20242c;border-radius:6px;padding:9px;font-size:12px;color:#9fb0c0;white-space:pre-wrap;word-break:break-all}
.btn{display:inline-block;margin-top:8px;background:#20242c;border:1px solid #333845;color:#cfc9bd;border-radius:6px;padding:5px 11px;font-size:12px;cursor:pointer}
.btn:hover{background:#262b35}.risk{color:#c08a68;font-size:11.5px}
pre{background:#0b0d11;border:1px solid #20242c;border-radius:8px;padding:12px;color:#9aa0a8;font-size:12px;max-height:320px;overflow:auto;white-space:pre-wrap}
.row{display:flex;justify-content:space-between;padding:5px 0;border-bottom:1px dashed #23262e;font-size:13px}
.row:last-child{border:0}.k{color:#88857d}
input{background:#0b0d11;border:1px solid #2a2f39;color:#ddd7cb;border-radius:6px;padding:7px 10px;font-size:13px;width:100%;margin-bottom:8px}
</style></head><body>
<header><h1>__APP__</h1><div class="sub">v__VER__ · __N__ 项能力 · 模块打包 · 隐藏自检</div></header>
<div class="tabs">
  <div class="tab on" data-t="surface">明面能力 20</div>
  <div class="tab" data-t="hidden">隐藏能力 25</div>
  <div class="tab" data-t="device">设备与环境</div>
  <div class="tab" data-t="extra">附加工具</div>
  <div class="tab" data-t="module">模块打包</div>
  <div class="tab" data-t="check">隐藏自检</div>
</div>

<section id="surface" class="on"></section>
<section id="hidden"></section>

<section id="device">
  <div class="card"><h3>检测</h3><p>只读探测：adb / fastboot / edl / 9008 口</p>
  <button class="btn" onclick="detect()">开始检测</button>
  <pre id="devout">未检测</pre></div>
</section>

<section id="extra">
  <div class="card"><h3>附加工具</h3><p>环境自检 / 备份清单 / 导出报告，只读不改设备</p>
  <button class="btn" onclick="fetchExtra('env')">环境自检</button>
  <button class="btn" onclick="fetchExtra('backups')">备份清单</button>
  <button class="btn" onclick="fetchExtra('report')">导出报告</button>
  <pre id="extraout">-</pre></div>
</section>

<section id="module">
  <div class="card"><h3>生成 Magisk 模块</h3><p>产出 module.prop / customize.sh / service.sh / post-fs-data.sh</p>
  <input id="mname" placeholder="模块名，例如 性能调度"><input id="mid" placeholder="模块 id，例如 perf_tune">
  <button class="btn" onclick="mkModule()">生成 zip</button>
  <pre id="modout">-</pre></div>
</section>

<section id="check">
  <div class="card"><h3>隐藏性自检脚本</h3><p>生成 selfcheck.sh，在设备上跑，逐项 PASS/FAIL</p>
  <button class="btn" onclick="mkCheck()">生成并在本机试跑</button>
  <pre id="chkout">-</pre></div>
</section>

<script>
const CAP = __CAP__;
function card(it){
  const risk = it.risk ? `<div class="risk">注意：${it.risk}</div>` : '';
  return `<div class="card"><h3>${it.name} <span style="color:#6f6b63;font-size:11px">${it.need}</span></h3>
  <p>${it.desc}</p><code>${it.cmd.replace(/</g,'&lt;')}</code>${risk}
  <button class="btn" onclick="cp(this,${JSON.stringify(it.cmd).replace(/"/g,'&quot;')})">复制命令</button></div>`;
}
function fill(){
  for(const g of CAP.groups){
    document.getElementById(g.id).innerHTML =
      `<div class="sub" style="margin-bottom:10px">${g.note}</div>` + g.items.map(card).join('');
  }
}
function cp(btn,text){navigator.clipboard.writeText(text);btn.textContent='已复制';setTimeout(()=>btn.textContent='复制命令',1200)}
function bindTabs(){
  document.querySelectorAll('.tab').forEach(t=>t.onclick=()=>{
    document.querySelectorAll('.tab').forEach(x=>x.classList.remove('on'));
    document.querySelectorAll('section').forEach(x=>x.classList.remove('on'));
    t.classList.add('on');document.getElementById(t.dataset.t).classList.add('on');
  });
}
function addExtraGroups(){
  const bar=document.querySelector('.tabs');
  const anchor=bar.querySelector('[data-t="device"]');
  const host=document.querySelector('#hidden');
  CAP.groups.forEach(g=>{
    if(g.id==='surface'||g.id==='hidden') return;
    if(document.getElementById(g.id)) return;
    const t=document.createElement('div'); t.className='tab'; t.dataset.t=g.id;
    t.textContent=g.name+' '+g.items.length;
    bar.insertBefore(t, anchor);
    const s=document.createElement('section'); s.id=g.id;
    s.innerHTML=`<div class="sub" style="margin-bottom:10px">${g.note||''}</div>`+g.items.map(card).join('');
    host.after(s);
  });
}
async function detect(){document.getElementById('devout').textContent='检测中…';
  const r=await fetch('/api/detect');document.getElementById('devout').textContent=JSON.stringify(await r.json(),null,1);}
async function fetchExtra(kind){const el=document.getElementById('extraout');el.textContent='处理中…';
  const r=await fetch('/api/extra?kind='+kind);const j=await r.json();el.textContent=JSON.stringify(j,null,1);}
async function mkModule(){
  const name=document.getElementById('mname').value||'未命名模块';
  const id=document.getElementById('mid').value||'playkit_mod';
  const r=await fetch('/api/module',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name,id})});
  document.getElementById('modout').textContent=JSON.stringify(await r.json(),null,1);}
async function mkCheck(){
  const r=await fetch('/api/selfcheck',{method:'POST'});document.getElementById('chkout').textContent=JSON.stringify(await r.json(),null,1);}
fill();
addExtraGroups();
bindTabs();
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    server_version = "PlayKit/" + VERSION

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            caps = load_caps()
            n = sum(len(g["items"]) for g in caps["groups"])
            page = PAGE.replace("__APP__", APP).replace("__VER__", VERSION) \
                       .replace("__N__", str(n)) \
                       .replace("__CAP__", json.dumps(caps, ensure_ascii=False))
            return self._send(200, page, "text/html; charset=utf-8")
        if self.path == "/api/detect":
            return self._send(200, json.dumps(detect(), ensure_ascii=False, indent=1))
        if self.path == "/api/caps":
            return self._send(200, json.dumps(load_caps(), ensure_ascii=False))
        if self.path.startswith("/api/extra"):
            import tools_extra as te
            from urllib.parse import urlparse, parse_qs
            kind = parse_qs(urlparse(self.path).query).get("kind", ["env"])[0]
            try:
                if kind == "backups":
                    return self._send(200, json.dumps({"ok": True, "rows": te.list_backups()}, ensure_ascii=False))
                if kind == "report":
                    return self._send(200, json.dumps({"ok": True, "path": te.export_report()}, ensure_ascii=False))
                return self._send(200, json.dumps({"ok": True, "env": te.env_check()}, ensure_ascii=False))
            except Exception as ex:
                return self._send(200, json.dumps({"ok": False, "error": str(ex)}, ensure_ascii=False))
        return self._send(404, json.dumps({"error": "not found"}))

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            body = {}
        try:
            if self.path == "/api/module":
                r = build_module(body.get("name") or "未命名模块",
                                 body.get("id") or "playkit_mod")
                return self._send(200, json.dumps({"ok": True, "result": r, "zip_ok": r["ok"]},
                                                  ensure_ascii=False))
            if self.path == "/api/selfcheck":
                r = run_selfcheck_on_device(APP_DIR)
                return self._send(200, json.dumps(r, ensure_ascii=False))
        except Exception as ex:
            return self._send(200, json.dumps({"ok": False, "error": str(ex)}, ensure_ascii=False))
        return self._send(404, json.dumps({"error": "not found"}))

    def log_message(self, *a):
        pass


def serve(port, host, open_browser):
    srv = ThreadingHTTPServer((host, port), Handler)
    url = "http://%s:%d" % (host, port)
    print("%s v%s 已启动：%s" % (APP, VERSION, url))
    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")
    finally:
        srv.server_close()


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        return serve(8765, "127.0.0.1", True) or 0
    ap = argparse.ArgumentParser(prog="playkit.py", description=APP)
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("device", help="设备与环境检测")
    sub.add_parser("matrix", help="打印能力矩阵")
    pm = sub.add_parser("module", help="生成 Magisk 模块")
    pm.add_argument("name")
    pm.add_argument("id")
    pm.add_argument("--out", default="")
    ps = sub.add_parser("selfcheck", help="生成隐藏自检脚本")
    ps.add_argument("--out", default="")
    ps.add_argument("--run", action="store_true")
    pe = sub.add_parser("env", help="环境与工具链就位检查")
    pb = sub.add_parser("backups", help="本地备份镜像清单")
    pr = sub.add_parser("report", help="导出环境与设备 Markdown 报告")
    pf = sub.add_parser("fw-check", help="固件包哈希校验")
    pf.add_argument("path")
    pf.add_argument("md5", nargs="?", default="")
    pv = sub.add_parser("serve", help="起界面")
    pv.add_argument("--port", type=int, default=8765)
    pv.add_argument("--host", default="127.0.0.1")
    pv.add_argument("--open", action="store_true")

    # ---- 纯查询类：源码版必须也能直接跑（1.1.2 之前只有 TUI 有，CLI 报 invalid choice）----
    sub.add_parser("stats", help="组数 / 条目 / 正文字数 / 平均每条")
    sub.add_parser("groups", help="只列分组与条目数")
    sub.add_parser("list", help="条目总表（组号.条号 + 标题）")
    pi = sub.add_parser("item", help="看某一条的完整正文")
    pi.add_argument("id")
    pg = sub.add_parser("grep", help="只搜标题")
    pg.add_argument("q")
    psh = sub.add_parser("search", help="全文搜索")
    psh.add_argument("q")
    ph = sub.add_parser("hwid", help="查设备握手库")
    ph.add_argument("q")
    pfl = sub.add_parser("fw-list", help="列固件包内文件")
    pfl.add_argument("path")
    px = sub.add_parser("export", help="导出成 Markdown")
    px.add_argument("fmt", nargs="?", default="md")
    a = ap.parse_args(argv)

    # 查询类统一转给 TUI 的同一份实现，保证两条入口输出完全一致
    _TUI_MAP = {"stats": [], "groups": [], "list": [],
                "item": [], "grep": [], "search": [], "hwid": [],
                "fw-list": [], "export": []}
    if a.cmd in _TUI_MAP:
        import playkit_tui as _tui
        _args = ["--" + a.cmd]
        if a.cmd in ("item", "grep", "search", "hwid", "fw-list"):
            _args.append(getattr(a, "id", None) or getattr(a, "q", None) or a.path)
        elif a.cmd == "export":
            _args.append(a.fmt or "md")
        try:
            rc = _tui.main(_args)
        except SystemExit as e:
            rc = getattr(e, "code", 0) or 0
        return rc if isinstance(rc, int) else 0

    if a.cmd == "device":
        print(json.dumps(detect(), ensure_ascii=False, indent=1))
        return 0
    if a.cmd == "matrix":
        caps = load_caps()
        for g in caps["groups"]:
            print("\n== %s（%d 项）== %s" % (g["name"], len(g["items"]), g.get("note", "")))
            for it in g["items"]:
                print("  [%s] %-16s %-10s %s" % (it.get("id", ""), it.get("name", ""),
                                                 it.get("need", "见正文"), it.get("cmd", "见正文")))
        return 0
    if a.cmd == "module":
        r = build_module(a.name, a.id, outdir=a.out or APP_DIR)
        print("已生成：%s（%.1f KB）" % (r["path"], r["size"] / 1024))
        print("内含：", ", ".join(r["files"]))
        print("完整性：", "OK" if r["ok"] else "损坏")
        return 0 if r["ok"] else 2
    if a.cmd == "selfcheck":
        p = write_selfcheck(a.out or APP_DIR)
        print("已生成：", p)
        if a.run:
            r = run_selfcheck_on_device(a.out or APP_DIR)
            print(r["out"] or r["err"])
            if r.get("hint"):
                print("提示：", r["hint"])
            return 0 if r["ok"] else 2
        print("跑法：adb push %s /data/local/tmp/ && adb shell sh /data/local/tmp/%s"
              % (os.path.basename(p), os.path.basename(p)))
        return 0
    if a.cmd == "env":
        import tools_extra as te
        e = te.env_check()
        print("Python %s｜%s" % (e["python"], e["platform"]))
        for n, p in e["tools"].items():
            print("  %-9s %s" % (n, p or "缺失"))
        print("  loader  %d 个" % e["loader_count"])
        if e["missing"]:
            print("  缺项：%s" % "、".join(e["missing"]))
        return 0
    if a.cmd == "backups":
        import tools_extra as te
        rows = te.list_backups()
        print("本地备份 %d 个：" % len(rows))
        for b in rows:
            print("  %-28s %8.1f KB  %s" % (b["name"], b["size_kb"], b["mtime"]))
        return 0
    if a.cmd == "report":
        import tools_extra as te
        print("报告已导出：%s" % te.export_report())
        return 0
    if a.cmd == "fw-check":
        import tools_extra as te
        r = te.fw_check(a.path, a.md5 or None)
        if not r.get("ok"):
            print(r.get("err", "校验失败"))
            return 2
        print("文件：%s（%.2f MB）" % (r["name"], r["size_mb"]))
        print("sha256：%s" % r["sha256"])
        print("md5　：%s" % r["md5"])
        if r["match"] is not None:
            print("校验：%s" % ("一致 ✓" if r["match"] else "不一致 ✗"))
        return 0
    if a.cmd == "serve":
        serve(a.port, a.host, a.open)
        return 0
    ap.print_help()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        try:
            sys.stdout.close()
        except Exception:
            pass
        os._exit(0)
    except KeyboardInterrupt:
        os._exit(0)