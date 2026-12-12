#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
XpBedWars 一键构建（无 Maven 环境的替代流水线）：

  1) javac 编译 bedwars-api  → bedwars-api/target/classes
  2) javac 编译 bedwars-plugin（排除两个依赖已下架的 PAF 文件）
  3) tools/relocate.py 把 shade 包名重定位（sidebar / bstats / hikari / slf4j）
  4) tools/pack.py 以现有 jar 为底覆盖打包 → build/XpBedWars-merged.jar

注意：relocate 会改写 target/classes，所以**每次都要先重编 API**，
否则第二次编译时 API 里的 ISidebar 会引用 libs.sidebar 而 classpath 里只有原始包。
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JDK = Path(r"D:\KrazeXP\.tools\jdk-21.0.12.1+1\bin\javac.exe")
TMP = Path(r"C:\Users\Administrator\AppData\Local\Temp\libs")
OUT_API = ROOT / "bedwars-api" / "target" / "classes"
OUT_PLUGIN = ROOT / "bedwars-plugin" / "target" / "classes"

jars = [str(p) for p in TMP.glob("*.jar")]
BASE_CP = [str(OUT_API), str(TMP / "unshaded"), str(TMP / "extra"), str(TMP / "paf-stub")] + jars
API_CP = [str(TMP / "unshaded"), str(TMP / "paf-stub")] + jars


def compile_module(src_dir: Path, out_dir: Path, cp, exclude=()):
    out_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in src_dir.rglob("*.java"))
    files = [p for p in files if not any(x in p.as_posix() for x in exclude)]
    arg_file = ROOT / "build" / ("srcs-%s.txt" % src_dir.parent.parent.name)
    arg_file.parent.mkdir(parents=True, exist_ok=True)
    arg_file.write_text("\n".join(p.as_posix() for p in files), encoding="utf-8")
    cmd = [str(JDK), "-encoding", "UTF-8", "-nowarn", "-cp", ";".join(cp),
           "-d", str(out_dir), "@" + str(arg_file)]
    print("javac %s (%d files)" % (src_dir.parent.parent.name, len(files)))
    r = subprocess.run(cmd, cwd=str(src_dir.parent), capture_output=True)
    out = (r.stdout + r.stderr).decode("gbk", "replace")
    if r.returncode != 0:
        print(out[-4000:])
        raise SystemExit("compile failed: %s" % src_dir)
    print("  ok, %d classes" % len(list(out_dir.rglob("*.class"))))


def main():
    compile_module(ROOT / "bedwars-api" / "src" / "main" / "java", OUT_API, API_CP)
    compile_module(ROOT / "bedwars-plugin" / "src" / "main" / "java", OUT_PLUGIN, BASE_CP,
                   exclude=("support/party/PAF",))
    print("relocate")
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "relocate.py"), str(OUT_PLUGIN), str(OUT_API)],
                       capture_output=True)
    print("  " + (r.stdout + r.stderr).decode("utf-8", "replace").strip().splitlines()[-1])
    print("pack")
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "pack.py")], capture_output=True)
    print((r.stdout + r.stderr).decode("utf-8", "replace").strip())
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
