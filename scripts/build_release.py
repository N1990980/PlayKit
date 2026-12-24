#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PlayKit 免安装发布包构建脚本。

产物：Windows 免安装目录 + 单个 zip，双击 Start_PlayKit.bat 即用。
组件分层：
  · 可靠层：源码 + 知识库 + 嵌入式 CPython 3.11 + platform-tools + bkerler/edl 源码
  · 尽力层：edl 的纯 Python 依赖 wheel（C 扩展依赖若下载失败，见 README/THIRD-PARTY 标注）

第三方来源：
  · platform-tools  https://dl.google.com/android/repository/platform-tools-latest-windows.zip
  · CPython embeddable https://www.python.org/downloads/windows/  (PSF-2.0)
  · bkerler/edl     https://github.com/bkerler/edl  (GPL-3.0)

用法：
  python scripts/build_release.py [--out F:/PlayKit-build] [--emb <嵌入式解压目录>]
"""
import argparse
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# ───────────────────────── 配置 ─────────────────────────

PT_URL = "https://dl.google.com/android/repository/platform-tools-latest-windows.zip"
EDL_URL = "https://codeload.github.com/bkerler/edl/zip/refs/heads/master"

# 纯 Python 依赖 + requests 传递依赖；C 扩展重依赖见 requirements-edl.txt
PURE_PY_DEPS = ["pyusb", "pyserial", "docopt", "colorama", "passlib", "qrcode",
                 "requests", "urllib3", "charset-normalizer", "idna", "certifi"]

# 拷源码时排除的目录名 / 通配 / 后缀
EXCLUDE_DIRS = {".git", "__pycache__", ".github", "_work", "node_modules",
                ".playkit_cache", "device_store"}
EXCLUDE_GLOBS = ["PlayKit_report_*", "PlayKit_export_*", "gpt_*.txt", "misc_*.img",
                 "*.pyc", "*.pkl", "*.pyo", "PlayKit_mod.zip"]
EXCLUDE_SUFFIX = (".img", ".bin", ".elf", ".melf")

# 嵌入式 Python 必备文件（缺失则告警）
EMB_REQUIRED = ["python.exe", "python311.dll", "python3.dll", "python311.zip",
                "python311._pth", "_ctypes.pyd", "_hashlib.pyd", "_socket.pyd",
                "_ssl.pyd", "select.pyd", "libcrypto-3.dll", "libssl-3.dll",
                "libffi-8.dll"]


def read_version():
    ns = {}
    with open(os.path.join(ROOT, "version.py"), encoding="utf-8") as f:
        exec(f.read(), ns)
    return ns.get("VERSION", "0.0.0"), ns.get("APP", "PlayKit")


def sha256_file(path, block=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(block), b""):
            h.update(b)
    return h.hexdigest()


# ───────────────────────── 下载 / 解压 ─────────────────────────

def download(url, dst):
    import urllib.request
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst) and os.path.getsize(dst) > 0:
        return dst, "cached"
    print("  下载 %s" % url)
    req = urllib.request.Request(url, headers={"User-Agent": "PlayKit-build/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r, open(dst, "wb") as f:
        shutil.copyfileobj(r, f)
    return dst, "downloaded"


def unzip_strip(zip_path, dst_dir, strip_top=True):
    """解压 zip；strip_top=True 时去掉唯一顶层目录前缀。"""
    os.makedirs(dst_dir, exist_ok=True)
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
        top = ""
        if strip_top:
            prefixes = {n.split("/")[0] for n in names if n.strip("/")}
            if len(prefixes) == 1:
                top = next(iter(prefixes)) + "/"
        for n in names:
            if n.endswith("/"):
                continue
            rel = n[len(top):] if top else n
            if not rel:
                continue
            target = os.path.join(dst_dir, rel.replace("/", os.sep))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with z.open(n) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)


# ───────────────────────── 源码拷贝 ─────────────────────────

def _excluded(rel, name):
    if name in EXCLUDE_DIRS:
        return True
    for g in EXCLUDE_GLOBS:
        if fnmatch.fnmatch(name, g):
            return True
    if name.lower().endswith(EXCLUDE_SUFFIX):
        return True
    return False


def copy_source(stage):
    kept = []
    for dirpath, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
        for fn in files:
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, ROOT)
            if _excluded(rel, fn):
                continue
            dst = os.path.join(stage, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(full, dst)
            kept.append(rel)
    return kept


# ───────────────────────── 嵌入式 Python ─────────────────────────

def prepare_emb(stage, emb_src):
    """拷贝嵌入式 Python，改名 PlayKit.exe，修正 _pth 以加载 sitecustomize。"""
    if not emb_src or not os.path.isdir(emb_src):
        raise SystemExit("找不到嵌入式 Python 目录：%s（用 --emb 指定）" % emb_src)
    missing = [f for f in EMB_REQUIRED if not os.path.exists(os.path.join(emb_src, f))]
    if missing:
        print("  ! 嵌入式 Python 缺文件：%s" % ", ".join(missing))

    for fn in os.listdir(emb_src):
        s = os.path.join(emb_src, fn)
        if os.path.isfile(s):
            shutil.copy2(s, os.path.join(stage, fn))

    # python.exe → PlayKit.exe（保留 pythonw.exe 不动）
    pe_src = os.path.join(stage, "python.exe")
    pe_dst = os.path.join(stage, "PlayKit.exe")
    if os.path.exists(pe_src):
        shutil.move(pe_src, pe_dst)

    # 修正 _pth：必须含 . / python311.zip / import site（否则 sitecustomize 不加载）
    pth = os.path.join(stage, "python311._pth")
    lines = ["python311.zip", ".", "import site", ""]
    with open(pth, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    # sitecustomize.py 由源码拷贝带入；确认在位
    if not os.path.exists(os.path.join(stage, "sitecustomize.py")):
        print("  ! sitecustomize.py 未随源码拷贝到发布根目录")
    return {"src": emb_src, "missing": missing}


# ───────────────────────── edl 与依赖 ─────────────────────────

def prepare_edl(stage, cache):
    edl_dir = os.path.join(stage, "edl")
    zpath, how = download(EDL_URL, os.path.join(cache, "edl-master.zip"))
    unzip_strip(zpath, edl_dir, strip_top=True)
    # 校验关键文件
    probe = ["edl.py", "qc_diag.py", "requirements.txt", "LICENSE"]
    present = {f: os.path.exists(os.path.join(edl_dir, f)) for f in probe}
    compat = _edl_compat(edl_dir)
    return {"how": how, "present": present, "compat": compat}


def _edl_compat(edl_dir):
    """上游快照的两处坑：seriallib 变量注解先于 import，edlclient/edl.py 是符号链接被写成文本。

    不改上游逻辑，只做最小可运行性修补，并把实际动过的地方记进返回值，便于写进发布说明。
    """
    fixed = []
    sl = os.path.join(edl_dir, "edlclient", "Library", "Connection", "seriallib.py")
    if os.path.exists(sl):
        src = open(sl, encoding="utf-8").read()
        if "from types import ModuleType" in src:
            head = src.split("termios", 1)[0]
            if "from types import ModuleType" not in head:
                lines = src.split("\n")
                keep, seen = [], False
                for ln in lines:
                    if ln.strip() == "from types import ModuleType":
                        if seen:
                            continue
                        seen = True
                    keep.append(ln)
                for i, ln in enumerate(keep):
                    if ln.startswith("import sys"):
                        keep.insert(i + 1, "\nfrom types import ModuleType")
                        break
                open(sl, "w", encoding="utf-8").write("\n".join(keep))
                fixed.append("seriallib：ModuleType 提前到首次使用之前")
    link = os.path.join(edl_dir, "edlclient", "edl.py")
    real = os.path.join(edl_dir, "edl.py")
    if os.path.exists(real) and os.path.exists(link) and os.path.getsize(link) < 200:
        body = open(link, encoding="utf-8", errors="replace").read().strip()
        if body.startswith(".."):
            shutil.copy2(real, link)
            fixed.append("edlclient/edl.py：符号链接还原为真实副本")
    return fixed


def _extract_wheels(wheels_dir):
    """解压 wheels 目录里的 .whl（本质是 zip），包目录直接落在 wheels_dir 下。"""
    import glob
    import tarfile
    import tempfile
    for whl in glob.glob(os.path.join(wheels_dir, "*.whl")):
        try:
            with zipfile.ZipFile(whl) as z:
                z.extractall(wheels_dir)
        except Exception as ex:
            print("  ! 解压 wheel 失败 %s：%s" % (os.path.basename(whl), ex))
        try:
            os.remove(whl)  # 解压后删包体，不把 wheel 混进发行物
        except OSError:
            pass

    def _flatten(src_dir, dst_dir):
        """把 sdist 顶层包装目录内的包目录 / 单 .py 平铺到 dst_dir。"""
        skip = {"examples", "test", "tests", "setup.py", "setup.cfg", "pyproject.toml"}
        for entry in os.listdir(src_dir):
            if entry.endswith(".egg-info") or entry in skip:
                continue
            s = os.path.join(src_dir, entry)
            if os.path.isdir(s):
                if os.path.exists(os.path.join(s, "__init__.py")):
                    shutil.copytree(s, os.path.join(dst_dir, entry), dirs_exist_ok=True)
                else:
                    _flatten(s, dst_dir)
            elif entry.endswith(".py"):
                shutil.copy2(s, os.path.join(dst_dir, entry))

    # 处理只有 sdist（.tar.gz）的纯 Python 包，去掉顶层目录拷出包/单文件
    for tgz in glob.glob(os.path.join(wheels_dir, "*.tar.gz")):
        tmp = tempfile.mkdtemp(dir=wheels_dir)
        try:
            with tarfile.open(tgz) as t:
                t.extractall(tmp)
            _flatten(tmp, wheels_dir)
        except Exception as ex:
            print("  ! 解压 sdist 失败 %s：%s" % (os.path.basename(tgz), ex))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        try:
            os.remove(tgz)
        except OSError:
            pass


def fetch_pure_deps(stage, cache, py_exe):
    """尽力下载纯 Python 依赖到 edl/wheels；C 扩展重依赖见 requirements-edl.txt。"""
    wheels_dir = os.path.join(stage, "edl", "wheels")
    os.makedirs(wheels_dir, exist_ok=True)
    rec = {"ok": [], "fail": [], "note": "C 扩展重依赖（lxml/capstone/keystone-engine/paramiko/Exscript/pycryptodomex）见 requirements-edl.txt"}
    if not py_exe or not os.path.exists(py_exe):
        rec["fail"] = PURE_PY_DEPS
        return rec
    for dep in PURE_PY_DEPS:
        try:
            r = subprocess.run([py_exe, "-m", "pip", "download", "--no-deps",
                                "-d", wheels_dir, dep],
                               capture_output=True, text=True, timeout=120)
            if r.returncode == 0:
                rec["ok"].append(dep)
            else:
                rec["fail"].append(dep)
                print("  ! 依赖下载失败 %s：%s" % (dep, (r.stderr or r.stdout)[-120:]))
        except Exception as ex:
            rec["fail"].append(dep)
            print("  ! 依赖异常 %s：%s" % (dep, ex))
    _extract_wheels(wheels_dir)
    return rec


# ───────────────────────── 打包 ─────────────────────────

def build(out_root, emb_src, fetch_deps=True):
    version, app = read_version()
    stage = os.path.join(out_root, "PlayKit")
    zip_path = os.path.join(out_root, "PlayKit_%s_Windows.zip" % version)
    cache = os.path.join(out_root, "cache")

    for p in (stage, cache):
        os.makedirs(p, exist_ok=True)
    if os.path.exists(zip_path):
        os.remove(zip_path)

    print("== 1/6 拷贝源码 → %s" % stage)
    kept = copy_source(stage)
    print("  保留 %d 个文件" % len(kept))

    print("== 2/6 嵌入式 Python")
    emb = prepare_emb(stage, emb_src)

    print("== 3/6 platform-tools")
    pt_z, pt_how = download(PT_URL, os.path.join(cache, "platform-tools.zip"))
    # platform-tools.zip 自带 platform-tools/ 前缀，必须保留（不 strip）
    unzip_strip(pt_z, stage, strip_top=False)
    pt_ok = all(os.path.exists(os.path.join(stage, "platform-tools", x))
                for x in ("adb.exe", "fastboot.exe"))
    print("  platform-tools：%s（adb/fastboot 在位=%s）" % (pt_how, pt_ok))

    print("== 4/6 bkerler/edl")
    edl = prepare_edl(stage, cache)
    print("  edl：%s | %s" % (edl["how"], edl["present"]))

    deps = {"ok": [], "fail": [], "note": "未启用依赖下载"}
    if fetch_deps:
        print("== 5/6 纯 Python 依赖（尽力）")
        std_py = sys.executable
        deps = fetch_pure_deps(stage, cache, std_py)
        print("  成功 %d：%s" % (len(deps["ok"]), ", ".join(deps["ok"]) or "—"))
        if deps["fail"]:
            print("  失败 %d：%s" % (len(deps["fail"]), ", ".join(deps["fail"])))
    else:
        print("== 5/6 跳过依赖下载")

    print("== 6/6 压缩 zip")
    # 写构建信息
    info = {
        "app": app, "version": version, "built": time.strftime("%Y-%m-%d %H:%M:%S"),
        "components": {
            "platform_tools": pt_ok,
            "embedded_python": not emb["missing"],
            "edl": edl["present"],
        },
        "pure_python_deps": deps,
    }
    with open(os.path.join(stage, "BUILD_INFO.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for dirpath, _, files in os.walk(stage):
            for fn in files:
                full = os.path.join(dirpath, fn)
                arc = os.path.relpath(full, out_root)
                z.write(full, arc)

    size = os.path.getsize(zip_path)
    print("")
    print("完成：%s" % zip_path)
    print("大小：%.2f MB" % (size / 1048576))
    print("sha256：%s" % sha256_file(zip_path))
    return zip_path, info


def main():
    ap = argparse.ArgumentParser(description="PlayKit 发布包构建")
    ap.add_argument("--out", default="F:/PlayKit-build", help="输出根目录")
    ap.add_argument("--emb", default=os.environ.get("PLAYKIT_EMB", ""),
                    help="嵌入式 Python 解压目录")
    ap.add_argument("--no-deps", action="store_true", help="不下载纯 Python 依赖")
    args = ap.parse_args()
    build(args.out, args.emb, fetch_deps=not args.no_deps)
    return 0


if __name__ == "__main__":
    sys.exit(main())
