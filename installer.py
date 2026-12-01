# -*- coding: utf-8 -*-
import json, os, shutil, subprocess, sys, threading, tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
APP_NAME, VERSION = "SefaCast-TV", "1.0.0"

def payload_root() -> Path: return Path(sys._MEIPASS) / "payload" if getattr(sys, "_MEIPASS", None) else Path(__file__).resolve().parent

def make_shortcut(target: Path, link_path: Path, icon: Path, work_dir: Path):
    if sys.platform != "win32": return
    link_path.parent.mkdir(parents=True, exist_ok=True)
    ps = f'$ws=New-Object -ComObject WScript.Shell;$sc=$ws.CreateShortcut("{link_path}");$sc.TargetPath="{target}";$sc.WorkingDirectory="{work_dir}";$sc.IconLocation="{icon}";$sc.Save()'
    kw = {"capture_output": True, "timeout": 10}
    if hasattr(subprocess, "CREATE_NO_WINDOW"): kw["creationflags"] = subprocess.CREATE_NO_WINDOW
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], **kw)

def register_uninstall(d: Path, u: Path, ico: Path):
    if sys.platform != "win32": return
    try:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{APP_NAME}") as k:
            for nm, val in (("DisplayName", APP_NAME), ("DisplayVersion", VERSION), ("Publisher", "SefaCast"), ("InstallLocation", str(d)), ("DisplayIcon", str(ico)), ("UninstallString", f'cmd /c "{u}"')):
                winreg.SetValueEx(k, nm, 0, winreg.REG_SZ, val)
            winreg.SetValueEx(k, "NoModify", 0, winreg.REG_DWORD, 1); winreg.SetValueEx(k, "NoRepair", 0, winreg.REG_DWORD, 1)
    except Exception: pass

class InstallerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} v{VERSION} Kurulum Sihirbazi"); self.geometry("640x530"); self.resizable(False, False); self.configure(bg="#0B0E14")
        ico = payload_root() / "assets" / "sefacast.ico"
        if ico.exists():
            try: self.iconbitmap(str(ico))
            except Exception: pass
        self.mode_var = tk.StringVar(value="lite")
        self.dir_var = tk.StringVar(value=str(Path(os.environ.get("LOCALAPPDATA") or Path.home()) / APP_NAME))
        self.desk_var, self.start_var, self.installed_exe = tk.BooleanVar(value=True), tk.BooleanVar(value=True), None
        hdr = tk.Frame(self, bg="#0E131B", padx=22, pady=16); hdr.pack(fill="x")
        tk.Label(hdr, text="SefaCast-TV v1.0", font=("Segoe UI", 16, "bold"), fg="#F1F5F9", bg="#0E131B").pack(anchor="w")
        tk.Label(hdr, text="Canli Turksat TV, Dolby DSP ve Evrensel Smart TV Yansitma Kurulumu", font=("Segoe UI", 9), fg="#94A3B8", bg="#0E131B").pack(anchor="w")
        body = tk.Frame(self, bg="#0B0E14", padx=22, pady=14); body.pack(fill="both", expand=True)
        tk.Label(body, text="1. Kurulum Modunu Secin:", font=("Segoe UI", 10, "bold"), fg="#38BDF8", bg="#0B0E14").pack(anchor="w", pady=(0, 8))
        self._card(body, "lite", "Secenek 1 - Dusuk / Eski Sistemler Icin Hafif Performans Kurulumu (Onerilen)", "Kaynak kodlari yuklemez; en hafif motoru kurar, dusuk bellek tamponu ve hafif performans modunu aktif eder.")
        self._card(body, "full", "Secenek 2 - Yuksek Sistemler Icin Tam Kurulum (Gelistirici & Maksimum Kalite)", "Tum ozellikler, yuksek tampon kalitesi ve acik kaynak kod dosyalari (src/) birlikte kurulur.")
        tk.Label(body, text="2. Kurulum Klasoru:", font=("Segoe UI", 10, "bold"), fg="#38BDF8", bg="#0B0E14").pack(anchor="w", pady=(12, 4))
        dr = tk.Frame(body, bg="#0B0E14"); dr.pack(fill="x")
        tk.Entry(dr, textvariable=self.dir_var, bg="#151A23", fg="#F1F5F9", insertbackground="#fff", relief="flat", font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 8))
        tk.Button(dr, text="Gozat...", command=lambda: (p := filedialog.askdirectory(initialdir=self.dir_var.get())) and self.dir_var.set(p), bg="#1B2230", fg="#F1F5F9", relief="flat", padx=12, pady=5).pack(side="right")
        cr = tk.Frame(body, bg="#0B0E14"); cr.pack(fill="x", pady=(10, 8))
        tk.Checkbutton(cr, text="Masaustune Kisayol Olustur", variable=self.desk_var, bg="#0B0E14", fg="#E2E8F0", selectcolor="#151A23", activebackground="#0B0E14").pack(side="left", padx=(0, 18))
        tk.Checkbutton(cr, text="Baslat Menusune Ekle", variable=self.start_var, bg="#0B0E14", fg="#E2E8F0", selectcolor="#151A23", activebackground="#0B0E14").pack(side="left")
        self.status_lbl = tk.Label(body, text="Kuruluma hazir.", font=("Segoe UI", 9), fg="#2DD4BF", bg="#0B0E14"); self.status_lbl.pack(anchor="w", pady=(6, 4))
        self.prog = ttk.Progressbar(body, mode="determinate", maximum=100); self.prog.pack(fill="x", pady=(0, 14))
        br = tk.Frame(body, bg="#0B0E14"); br.pack(fill="x")
        self.btn_install = tk.Button(br, text="Kurulumu Baslat", command=self._start, bg="#38BDF8", fg="#06222E", font=("Segoe UI", 10, "bold"), relief="flat", padx=18, pady=8); self.btn_install.pack(side="right")
        self.btn_launch = tk.Button(br, text="SefaCast-TV'yi Simdi Baslat", command=self._launch, bg="#2DD4BF", fg="#04201C", font=("Segoe UI", 10, "bold"), relief="flat", padx=16, pady=8)

    def _card(self, parent, val, title, desc):
        f = tk.Frame(parent, bg="#151A23", highlightbackground="#263042", highlightthickness=1, padx=12, pady=8); f.pack(fill="x", pady=4)
        tk.Radiobutton(f, text=title, variable=self.mode_var, value=val, bg="#151A23", fg="#F1F5F9", selectcolor="#0B0E14", activebackground="#151A23", font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x")
        l = tk.Label(f, text=desc, bg="#151A23", fg="#94A3B8", font=("Segoe UI", 8), wraplength=540, justify="left"); l.pack(anchor="w", padx=(22, 0)); l.bind("<Button-1>", lambda e: self.mode_var.set(val))

    def _start(self): self.btn_install.config(state="disabled"); threading.Thread(target=self._run, daemon=True).start()
    def _set_p(self, v, t): self.after(0, lambda: (self.prog.config(value=v), self.status_lbl.config(text=t)))

    def _run(self):
        try:
            dest = Path(self.dir_var.get().strip()); dest.mkdir(parents=True, exist_ok=True); sr = payload_root()
            exe_src = sr / "SefaCast-TV.exe" if (sr / "SefaCast-TV.exe").exists() else Path(__file__).resolve().parent / "dist" / "SefaCast-TV.exe"
            if not exe_src.exists(): raise FileNotFoundError("SefaCast-TV.exe bulunamadi.")
            self._set_p(25, "Uygulama motoru kopyalaniyor..."); exe_dst = dest / "SefaCast-TV.exe"; shutil.copy2(exe_src, exe_dst)
            ico_src, ico_dst = sr / "assets" / "sefacast.ico", dest / "assets" / "sefacast.ico"
            if ico_src.exists(): ico_dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(ico_src, ico_dst)
            mode = self.mode_var.get()
            if mode == "full" and (sr / "src").exists(): self._set_p(55, "Kaynak kodlar (src/) kopyalaniyor..."); shutil.copytree(sr / "src", dest / "src", dirs_exist_ok=True)
            self._set_p(75, "Performans profili ayarlaniyor..."); ad = Path(os.environ.get("APPDATA") or Path.home()) / APP_NAME; ad.mkdir(parents=True, exist_ok=True); sf = ad / "state.json"
            st = json.loads(sf.read_text(encoding="utf-8")) if sf.exists() else {}
            st.setdefault("settings", {}).update({"lowSpecMode": mode == "lite", "hwAccel": mode != "lite", "buffer": 15 if mode == "lite" else 30, "hideDead": True})
            sf.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
            self._set_p(90, "Kisayollar olusturuluyor..."); un = dest / "Uninstall.bat"
            un.write_text(f'@echo off\r\ntaskkill /F /IM SefaCast-TV.exe >nul 2>&1\r\nreg delete "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{APP_NAME}" /f >nul 2>&1\r\ndel /Q "%USERPROFILE%\\Desktop\\{APP_NAME}.lnk" >nul 2>&1\r\ndel /Q "%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\{APP_NAME}.lnk" >nul 2>&1\r\nrmdir /S /Q "{dest}"\r\n', encoding="utf-8")
            register_uninstall(dest, un, ico_dst)
            if self.desk_var.get(): make_shortcut(exe_dst, Path.home() / "Desktop" / f"{APP_NAME}.lnk", ico_dst, dest)
            if self.start_var.get(): make_shortcut(exe_dst, Path(os.environ.get("APPDATA") or Path.home()) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / f"{APP_NAME}.lnk", ico_dst, dest)
            self.installed_exe = exe_dst; self._set_p(100, "Kurulum tamamlandi!"); self.after(0, lambda: self.btn_launch.pack(side="left"))
        except Exception as e: self.after(0, lambda: (self.btn_install.config(state="normal"), messagebox.showerror("Hata", str(e))))

    def _launch(self):
        if self.installed_exe and self.installed_exe.exists(): subprocess.Popen([str(self.installed_exe)], cwd=str(self.installed_exe.parent))
        self.destroy()

if __name__ == "__main__": InstallerApp().mainloop()
