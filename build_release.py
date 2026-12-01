# -*- coding: utf-8 -*-
import os, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent

def run_pi(args):
    if subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--noconsole", "--onefile"] + args, cwd=str(ROOT)).returncode != 0: sys.exit(1)

def build():
    try: import PyInstaller  # noqa: F401
    except ImportError:
        if subprocess.run([sys.executable, "-m", "pip", "install", "pyinstaller>=6.0"]).returncode != 0: sys.exit(1)
    sep, ico = os.pathsep, ROOT / "assets" / "sefacast.ico"
    ia = ["--icon", str(ico)] if ico.exists() else []
    print("[1/2] SefaCast-TV.exe derleniyor...")
    run_pi(ia + ["--name", "SefaCast-TV", "--add-data", f"{ROOT/'web'}{sep}web", "--add-data", f"{ROOT/'data'}{sep}data", "--add-data", f"{ROOT/'assets'}{sep}assets", "--collect-all", "pychromecast", "--collect-all", "zeroconf", "--hidden-import", "webview", str(ROOT / "main.py")])
    pl = ROOT / "build" / "installer_payload"; shutil.rmtree(pl, ignore_errors=True); pl.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "dist" / "SefaCast-TV.exe", pl / "SefaCast-TV.exe")
    if ico.exists(): (pl / "assets").mkdir(exist_ok=True); shutil.copy2(ico, pl / "assets" / "sefacast.ico")
    sd = pl / "src"; sd.mkdir(exist_ok=True)
    for rel in ("main.py", "requirements.txt", "build_release.py", "README.md", "LICENSE"):
        if (ROOT / rel).exists(): shutil.copy2(ROOT / rel, sd / rel)
    for fd in ("web", "data", "assets"):
        if (ROOT / fd).exists(): shutil.copytree(ROOT / fd, sd / fd, dirs_exist_ok=True)
    print("[2/2] SefaCast-TV-Installer.exe derleniyor...")
    run_pi(ia + ["--name", "SefaCast-TV-Installer", "--add-data", f"{pl}{sep}payload", str(ROOT / "installer.py")])
    print(f"[TAMAM] {ROOT/'dist'/'SefaCast-TV.exe'} & {ROOT/'dist'/'SefaCast-TV-Installer.exe'}")

if __name__ == "__main__": build()
