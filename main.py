"""SefaCast-TV v1.0 Final Release - Proxy + TV Sync + Dolby Passthrough + 5-Layer Discovery"""
import base64, hashlib, ipaddress, json, os, re, secrets, socket, ssl, struct, subprocess, sys, threading, time, uuid
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib import request as urlrequest
from urllib.error import HTTPError
from urllib.parse import parse_qs, quote, urljoin, urlparse
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape as xml_escape

APP_NAME = "SefaCast-TV"
DATA_DIR = Path(os.environ.get("APPDATA") or Path.home()) / APP_NAME
STATE_FILE, USER_CHANNELS, CUSTOM_CHANNELS, PAIRED_TVS_FILE = DATA_DIR / "state.json", DATA_DIR / "channels.json", DATA_DIR / "custom_channels.json", DATA_DIR / "paired_tvs.json"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
IPTV_ORG_URLS = ["https://iptv-org.github.io/iptv/countries/tr.m3u", "https://iptv-org.github.io/iptv/languages/tur.m3u"]
DEFAULT_SETTINGS = {"autoplayLast": False, "uiScale": 100, "brightness": 100, "hwAccel": True, "lowSpecMode": False, "buffer": 25, "channelsUrl": "", "volume": 80, "muted": False, "hideDead": True, "autoUpdate": True, "lastTvId": "", "roomCode": "", "dspMode": "std"}
TV_BRANDS = ("arcelik", "beko", "grundig", "vestel", "regal", "samsung", "lg", "philips", "sony", "tcl", "xiaomi", "sunny", "onvo", "hisense")
TV_MAC_OUI = {"00:12:FB": "Samsung", "00:15:99": "Samsung", "00:1A:8A": "Samsung", "1C:5A:3E": "Samsung", "50:85:69": "Samsung", "64:B5:C6": "Samsung", "8C:79:F5": "Samsung", "00:E0:91": "LG", "10:68:3F": "LG", "20:3D:BD": "LG", "34:E6:E6": "LG", "58:A2:B5": "LG", "64:BC:0C": "LG", "78:5D:C8": "LG", "A8:23:FE": "LG", "00:1D:BA": "Sony", "04:5D:4B": "Sony", "10:4F:A8": "Sony", "AC:9B:0A": "Sony", "00:09:DF": "Vestel", "00:25:68": "Vestel", "48:B2:5D": "Vestel", "1C:3B:F3": "Philips", "70:AF:24": "Philips", "C4:93:00": "Philips", "54:60:09": "Google", "F4:F5:D8": "Google"}

def resource_path(rel: str) -> str: return str(Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / rel)

def atomic_write(path: Path, text: str):
    DATA_DIR.mkdir(parents=True, exist_ok=True); tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f: f.write(text)
    tmp.replace(path)

def to_ascii_tr(s: str) -> str:
    rep = {"\u0130": "I", "\u0131": "i", "\u015e": "S", "\u015f": "s", "\u011e": "G", "\u011f": "g", "\u00dc": "U", "\u00fc": "u", "\u00d6": "O", "\u00f6": "o", "\u00c7": "C", "\u00e7": "c", "\u00ee": "i"}
    return "".join(rep.get(ch, ch) for ch in str(s))

def _tr_norm(s: str) -> str: return re.sub(r"[^a-z0-9]+", "", to_ascii_tr(s).lower())

def load_state() -> dict:
    st = {"favorites": [], "recent": [], "lastChannel": None, "dead": [], "lastTest": 0, "order": {}, "settings": dict(DEFAULT_SETTINGS)}
    try:
        raw = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            for k in ("favorites", "recent", "dead"): st[k] = [x for x in raw.get(k, []) if isinstance(x, str)]
            if isinstance(raw.get("lastChannel"), str): st["lastChannel"] = raw["lastChannel"]
            if isinstance(raw.get("lastTest"), (int, float)): st["lastTest"] = raw["lastTest"]
            if isinstance(raw.get("order"), dict): st["order"] = {k: [u for u in v if isinstance(u, str)] for k, v in raw["order"].items() if isinstance(k, str) and isinstance(v, list)}
            if isinstance(raw.get("settings"), dict): st["settings"].update(raw["settings"])
    except (OSError, ValueError): pass
    if not st["settings"].get("roomCode"): st["settings"]["roomCode"] = secrets.token_hex(3).upper()
    return st

def normalize_channels(data):
    items = data.get("channels") if isinstance(data, dict) else data
    out, seen = [], set()
    if not isinstance(items, list): return out
    for c in items:
        if not isinstance(c, dict): continue
        cid, name, cat = c.get("id"), c.get("name"), c.get("category")
        urls = [u.strip() for u in (c.get("urls") if isinstance(c.get("urls"), list) else [c.get("url")]) if isinstance(u, str) and re.match(r"^https?://", u.strip())]
        if not (isinstance(cid, str) and cid and isinstance(name, str) and name and isinstance(cat, str) and cat and urls) or cid in seen: continue
        seen.add(cid)
        item = {"id": cid, "name": to_ascii_tr(name), "category": to_ascii_tr(cat), "urls": urls[:8], "logo": c["logo"].strip() if isinstance(c.get("logo"), str) else ""}
        if isinstance(c.get("referer"), str) and c.get("referer").strip(): item["referer"] = c["referer"].strip()
        if isinstance(c.get("origin"), str) and c.get("origin").strip(): item["origin"] = c["origin"].strip()
        if c.get("custom"): item["custom"] = True
        out.append(item)
    return out

def _load_base_channels() -> list:
    for p in (USER_CHANNELS, Path(resource_path("data/channels.json"))):
        try:
            out = normalize_channels(json.loads(p.read_text(encoding="utf-8")))
            if out: return out
        except (OSError, ValueError): continue
    return []

def _load_custom_channels() -> list:
    try: return normalize_channels(json.loads(CUSTOM_CHANNELS.read_text(encoding="utf-8")))
    except (OSError, ValueError): return []

def load_channels() -> list:
    base = _load_base_channels(); bids = {c["id"] for c in base}; customs = _load_custom_channels()
    ov = {c["id"]: {**c, "custom": True, "override": c["id"] in bids} for c in customs}
    merged = [ov.pop(c["id"]) if c["id"] in ov else c for c in base]
    for c in customs:
        if c["id"] in ov: merged.insert(0, ov.pop(c["id"]))
    return merged

def load_paired_tvs() -> list:
    try:
        d = json.loads(PAIRED_TVS_FILE.read_text(encoding="utf-8"))
        return [x for x in d if isinstance(x, dict) and x.get("id") and x.get("ip")] if isinstance(d, list) else []
    except (OSError, ValueError): return []

def save_paired_tvs(items: list):
    try: atomic_write(PAIRED_TVS_FILE, json.dumps(items, ensure_ascii=False, indent=2))
    except OSError: pass

def _map_cat(group: str, name: str) -> str:
    g = (to_ascii_tr(group) + " " + to_ascii_tr(name)).lower()
    if any(k in g for k in ("news", "haber", "ekonomi", "business")): return "Haber"
    if any(k in g for k in ("sport", "spor", "tjk", "bein")): return "Spor"
    if any(k in g for k in ("doc", "belgesel", "yaban", "tarim", "ciftci", "agro", "bereket")): return "Belgesel"
    if any(k in g for k in ("kid", "child", "cocuk", "cartoon", "minika", "eba")): return "Cocuk"
    if any(k in g for k in ("music", "muzik", "pop", "kral", "power", "nr1", "dream", "number1")): return "Muzik"
    if any(k in g for k in ("local", "yerel", "bursa", "konya", "kocaeli", "karadeniz", "olay", "rumeli", "cay")): return "Yerel"
    return "Ulusal"

def parse_m3u_channels(m3u_text: str) -> list:
    out, cur, ref = [], None, ""
    for line in m3u_text.splitlines():
        s = line.strip()
        if not s: continue
        if s.startswith("#EXTINF"):
            name = to_ascii_tr(re.sub(r"\s*\([^)]*(720p|1080p|480p|360p|Geo|Not 24/7)[^)]*\)", "", s.split(",", 1)[-1], flags=re.I).strip())
            lm, gm = re.search(r'tvg-logo="([^"]*)"', s), re.search(r'group-title="([^"]*)"', s)
            cur, ref = {"name": name, "logo": lm.group(1).strip() if lm else "", "group": gm.group(1).strip() if gm else ""}, ""
        elif s.startswith("#EXTVLCOPT:http-referrer="): ref = s.split("=", 1)[1].strip()
        elif not s.startswith("#") and re.match(r"^https?://", s) and cur and cur["name"]:
            item = {"id": _tr_norm(cur["name"]) or f"tr_{len(out)}", "name": cur["name"], "category": _map_cat(cur["group"], cur["name"]), "logo": cur["logo"], "urls": [s]}
            if ref: item["referer"] = ref
            out.append(item); cur, ref = None, ""
    return out

def is_public_host(host: str) -> bool:
    try: infos = socket.getaddrinfo(host, None)
    except OSError: return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast: return False
    return True

class _SafeRedirect(urlrequest.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        host = urlparse(newurl).hostname
        if urlparse(newurl).scheme not in ("http", "https") or not host or not is_public_host(host): raise HTTPError(newurl, 403, "blocked", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)

_SSL_CTX = ssl._create_unverified_context()
_OPENER = urlrequest.build_opener(_SafeRedirect(), urlrequest.HTTPSHandler(context=_SSL_CTX))

def open_upstream(url: str, referer: str = "", origin: str = "", extra_headers=None, timeout: float = 12):
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname or not is_public_host(p.hostname): raise ValueError("gecersiz adres")
    hdr = {"User-Agent": UA, "Accept": "*/*"}
    if referer:
        hdr["Referer"] = referer
        if origin: hdr["Origin"] = origin
        else:
            rp = urlparse(referer)
            if rp.scheme and rp.netloc: hdr["Origin"] = f"{rp.scheme}://{rp.netloc}"
    elif origin: hdr["Origin"] = origin
    if extra_headers: hdr.update(extra_headers)
    return _OPENER.open(urlrequest.Request(url, headers=hdr), timeout=timeout)

def _is_virtual_ip(ip: str) -> bool:
    return ip.startswith(("127.", "169.254.", "192.168.56.", "172.17.", "172.18.", "172.19.", "172.20.", "172.21.", "172.22.", "172.23.", "172.24.", "172.25.", "172.26.", "172.27.", "172.28.", "172.29.", "172.30.", "172.31.", "100."))

def get_lan_ip_for(target_ip: str = "8.8.8.8") -> str:
    cands = []
    for probe in ([target_ip] if target_ip else []) + ["8.8.8.8", "1.1.1.1"]:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.settimeout(0.4); s.connect((probe, 80)); ip = s.getsockname()[0]
                if ip and not _is_virtual_ip(ip): return ip
                if ip and not ip.startswith(("127.", "169.254.")): cands.append(ip)
        except OSError: continue
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            if not _is_virtual_ip(info[4][0]): return info[4][0]
    except OSError: pass
    return cands[0] if cands else "127.0.0.1"

def get_all_local_ipv4s() -> list:
    ips = {get_lan_ip_for()}
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            if not _is_virtual_ip(info[4][0]): ips.add(info[4][0])
    except OSError: pass
    return [i for i in ips if i != "127.0.0.1"] or ["0.0.0.0"]

_GF_EXP, _GF_LOG, _x = [0] * 512, [0] * 256, 1
for _i in range(255): _GF_EXP[_i], _GF_LOG[_x] = _x, _i; _x = (_x << 1) ^ (0x11D if _x & 0x80 else 0)
for _i in range(255, 512): _GF_EXP[_i] = _GF_EXP[_i - 255]
def _gf_mul(a: int, b: int) -> int: return 0 if a == 0 or b == 0 else _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]
def _rs_ec(data: bytes, ec_len: int) -> bytes:
    gen = [1]
    for i in range(ec_len):
        nxt = [0] * (len(gen) + 1)
        for j, g in enumerate(gen): nxt[j] ^= g; nxt[j + 1] ^= _gf_mul(g, _GF_EXP[i])
        gen = nxt
    buf = list(data) + [0] * ec_len
    for i in range(len(data)):
        if buf[i]:
            for j in range(1, len(gen)): buf[i + j] ^= _gf_mul(gen[j], buf[i])
    return bytes(buf[len(data):])

def make_qr_svg(text: str) -> str:
    raw = text.encode("utf-8")[:78]
    ver, size, cap, ec_len, al = (3, 29, 55, 15, 22) if len(raw) <= 53 else (4, 33, 80, 20, 26)
    bits = [0, 1, 0, 0] + [(len(raw) >> i) & 1 for i in range(7, -1, -1)]
    for b in raw: bits.extend((b >> i) & 1 for i in range(7, -1, -1))
    bits.extend([0] * min(4, cap * 8 - len(bits)))
    while len(bits) % 8: bits.append(0)
    cw = bytearray(int("".join(str(x) for x in bits[i:i + 8]), 2) for i in range(0, len(bits), 8))
    while len(cw) < cap: cw.append((0xEC, 0x11)[len(cw) & 1])
    full = bytes(cw) + _rs_ec(bytes(cw), ec_len)
    mat, func = [[None] * size for _ in range(size)], [[False] * size for _ in range(size)]
    for r0, c0 in ((0, 0), (0, size - 7), (size - 7, 0)):
        for r in range(-1, 8):
            for c in range(-1, 8):
                rr, cc = r0 + r, c0 + c
                if 0 <= rr < size and 0 <= cc < size:
                    mat[rr][cc] = 1 if (0 <= r <= 6 and 0 <= c <= 6 and (r in (0, 6) or c in (0, 6) or (2 <= r <= 4 and 2 <= c <= 4))) else 0; func[rr][cc] = True
    for r in range(-2, 3):
        for c in range(-2, 3): mat[al + r][al + c], func[al + r][al + c] = (1 if max(abs(r), abs(c)) in (0, 2) else 0), True
    for i in range(8, size - 8):
        v = 1 - (i & 1)
        if not func[6][i]: mat[6][i], func[6][i] = v, True
        if not func[i][6]: mat[i][6], func[i][6] = v, True
    mat[4 * ver + 9][8], func[4 * ver + 9][8] = 1, True
    for i in range(9):
        if i != 6: func[8][i] = func[i][8] = True
    for i in range(8):
        func[8][size - 1 - i] = True
        if i < 7: func[size - 1 - i][8] = True
    bi, col, up = 0, size - 1, True
    while col > 0:
        if col == 6: col -= 1
        for r in (range(size - 1, -1, -1) if up else range(size)):
            for dc in (0, -1):
                c = col + dc
                if not func[r][c]:
                    b = ((full[bi >> 3] >> (7 - (bi & 7))) & 1) if bi < len(full) * 8 else 0
                    bi += 1; mat[r][c] = b ^ (1 if (r + c) % 2 == 0 else 0)
        col -= 2; up = not up
    fb = "111011111000100"
    for i in range(6): mat[8][i] = mat[size - 1 - i][8] = int(fb[i])
    mat[8][7], mat[8][8], mat[7][8] = int(fb[6]), int(fb[7]), int(fb[8])
    for i in range(6): mat[5 - i][8] = int(fb[9 + i])
    for i in range(8): mat[8][size - 8 + i] = int(fb[7 + i])
    mat[size - 7][8] = int(fb[6])
    rects = "".join(f'<rect x="{c + 2}" y="{r + 2}" width="1" height="1"/>' for r in range(size) for c in range(size) if mat[r][c] == 1)
    vb = size + 4
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vb} {vb}" shape-rendering="crispEdges"><rect width="{vb}" height="{vb}" fill="#fff"/><g fill="#0B0E14">{rects}</g></svg>'

class _WsClient:
    def __init__(self, host: str, port: int, path: str = "/", use_tls: bool = False, timeout: float = 8.0):
        raw = socket.create_connection((host, port), timeout=timeout)
        self.sock = _SSL_CTX.wrap_socket(raw, server_hostname=host) if use_tls else raw
        self.sock.settimeout(timeout); key = base64.b64encode(os.urandom(16)).decode("ascii")
        self.sock.sendall(f"GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode("ascii"))
        buf = b""
        while b"\r\n\r\n" not in buf:
            c = self.sock.recv(4096)
            if not c: raise ConnectionError("WS closed")
            buf += c
        if b"101" not in buf.split(b"\r\n", 1)[0]: raise ConnectionError("WS rejected")

    def send_text(self, text: str):
        p, mk = text.encode("utf-8"), os.urandom(4); hdr = bytearray([0x81])
        if len(p) < 126: hdr.append(0x80 | len(p))
        elif len(p) < 65536: hdr.append(0x80 | 126); hdr.extend(struct.pack("!H", len(p)))
        else: hdr.append(0x80 | 127); hdr.extend(struct.pack("!Q", len(p)))
        hdr.extend(mk); self.sock.sendall(bytes(hdr) + bytes(b ^ mk[i & 3] for i, b in enumerate(p)))

    def _rx(self, n: int) -> bytes:
        out = bytearray()
        while len(out) < n:
            c = self.sock.recv(n - len(out))
            if not c: raise ConnectionError("WS EOF")
            out.extend(c)
        return bytes(out)

    def recv_text(self, timeout: float = 10.0) -> str:
        self.sock.settimeout(timeout)
        while True:
            b1, b2 = self._rx(2); op, ln = b1 & 0x0F, b2 & 0x7F
            if ln == 126: ln = struct.unpack("!H", self._rx(2))[0]
            elif ln == 127: ln = struct.unpack("!Q", self._rx(8))[0]
            data = bytes(b ^ m[i & 3] for i, b in enumerate(self._rx(ln))) if (b2 & 0x80 and (m := self._rx(4))) else self._rx(ln)
            if op == 0x8: raise ConnectionError("WS closed")
            if op == 0x9: self.sock.sendall(bytes([0x8A, 0x80]) + os.urandom(4)); continue
            if op in (0x1, 0x2): return data.decode("utf-8", "replace")

    def close(self):
        try: self.sock.close()
        except OSError: pass

TV_PLAYER_HTML = """<!DOCTYPE html>
<html lang="tr"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>SefaCast-TV</title>
<style>*{box-sizing:border-box;margin:0;padding:0}html,body{width:100%;height:100%;background:#000;color:#F1F5F9;font-family:"Segoe UI",Arial,sans-serif;overflow:hidden}#video{width:100%;height:100%;object-fit:contain;display:block}#hud{position:fixed;top:0;left:0;right:0;padding:18px 24px;background:linear-gradient(#000d,#0000);display:flex;align-items:center;gap:12px;transition:opacity .3s;z-index:5}#hud.hide,#bar.hide{opacity:0;pointer-events:none}.dot{width:10px;height:10px;border-radius:50%;background:#2DD4BF}.badge{background:#EF444444;color:#FCA5A5;padding:3px 10px;border-radius:99px;font-size:13px;font-weight:700}#msg{position:fixed;inset:0;display:grid;place-items:center;text-align:center;font-size:22px;padding:24px;background:#0B0E14;z-index:4}#msg.hidden{display:none}.sub{color:#94A3B8;font-size:15px;margin-top:8px}#bar{position:fixed;bottom:18px;left:50%;transform:translateX(-50%);display:flex;gap:10px;background:#151A23ee;border:1px solid #263042;padding:10px 16px;border-radius:12px;z-index:6;transition:opacity .3s}button{background:#1B2230;color:#F1F5F9;border:1px solid #2B3548;border-radius:8px;padding:8px 14px;font-size:15px;font-weight:600;cursor:pointer}button:hover{border-color:#38BDF8;color:#38BDF8}</style></head>
<body><video id="video" autoplay playsinline></video>
<div id="hud"><span class="dot"></span><strong id="chName" style="font-size:24px">SefaCast-TV</strong><span class="badge">TV MODU</span></div>
<div id="msg"><div><div id="msgTitle">SefaCast-TV Baglandi</div><div class="sub" id="msgSub">Bilgisayardan kanal secildiginde yayin burada acilir.</div></div></div>
<div id="bar"><button onclick="sw(-1)">Onceki</button><button onclick="tp()">Duraklat / Devam</button><button onclick="sw(1)">Sonraki</button><button onclick="fs()">Tam Ekran</button></div>
<script src="/app/hls.min.js"></script><script>
const TK="__TOKEN__",v=document.getElementById("video"),hud=document.getElementById("hud"),bar=document.getElementById("bar"),msg=document.getElementById("msg"),mt=document.getElementById("msgTitle"),ms=document.getElementById("msgSub"),cn=document.getElementById("chName");
let hls=null,cu="",chs=[],cid="",th=null;
function show(){hud.classList.remove("hide");bar.classList.remove("hide");clearTimeout(th);th=setTimeout(()=>{hud.classList.add("hide");bar.classList.add("hide")},3000)}
document.addEventListener("mousemove",show);document.addEventListener("keydown",show);
function clr(t,s){cu="";if(hls){hls.destroy();hls=null}v.pause();v.removeAttribute("src");v.load();mt.textContent=t;ms.textContent=s;msg.classList.remove("hidden");show()}
function playS(u,n){cn.textContent=n||"Canli";msg.classList.add("hidden");show();if(hls){hls.destroy();hls=null}if(window.Hls&&Hls.isSupported()){hls=new Hls({enableWorker:true,lowLatencyMode:true,maxBufferLength:25,fragLoadingMaxRetry:8});hls.on(Hls.Events.MANIFEST_PARSED,()=>v.play().catch(()=>{}));hls.loadSource(u);hls.attachMedia(v)}else{v.src=u;v.play().catch(()=>{})}}
async function poll(){try{const r=await fetch("/tv/status?k="+TK+"&_="+Date.now()),d=await r.json();chs=d.channels||chs;if(d.stopped){if(cu)clr("Yayin Bilgisayardan Sonlandirildi","Bilgisayardaki oynaticiya donuldu.");return}if(d.paused){if(!v.paused)v.pause()}else if(v.paused&&cu){v.play().catch(()=>{})}if(typeof d.volume==="number")v.volume=Math.max(0,Math.min(1,d.volume/100));v.muted=!!d.muted;if(d.streamUrl&&d.streamUrl!==cu){cu=d.streamUrl;cid=d.channelId||"";playS(cu,d.channelName)}}catch(e){}}
function tp(){v.paused?v.play().catch(()=>{}):v.pause()}
function fs(){document.fullscreenElement?document.exitFullscreen().catch(()=>{}):document.documentElement.requestFullscreen().catch(()=>{})}
function sw(d){if(!chs.length)return;let i=(chs.findIndex(c=>c.id===cid)+d+chs.length)%chs.length;const c=chs[i];cid=c.id;cu="/stream?k="+TK+"&g="+Date.now()+"&url="+encodeURIComponent(c.urls[0])+"&r="+encodeURIComponent(c.referer||"");playS(cu,c.name)}
setInterval(poll,1200);poll();show();
</script></body></html>"""

STATIC_MIME = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "application/javascript; charset=utf-8", ".json": "application/json; charset=utf-8", ".svg": "image/svg+xml; charset=utf-8", ".ico": "image/x-icon"}

class ProxyHandler(BaseHTTPRequestHandler):
    server_version, protocol_version = "SefaProxy/6", "HTTP/1.1"
    token, port, cast_mgr = "", 0, None

    def log_message(self, *args): pass
    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*"); self.send_header("Access-Control-Allow-Methods", "GET, HEAD, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Range, Content-Type"); self.send_header("Access-Control-Expose-Headers", "Content-Length, Content-Range")
        self.send_header("Cache-Control", "no-store"); self.send_header("Connection", "close")
    def _dlna_hdr(self):
        self.send_header("transferMode.dlna.org", "Streaming")
        self.send_header("contentFeatures.dlna.org", "DLNA.ORG_OP=01;DLNA.ORG_CI=0;DLNA.ORG_FLAGS=01700000000000000000000000000000")
    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code); self._cors(); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def _fail(self, code: int):
        try: self.send_response(code); self._cors(); self.send_header("Content-Length", "0"); self.end_headers()
        except OSError: pass
    def do_OPTIONS(self): self.send_response(204); self._cors(); self.end_headers()

    def _parse(self):
        p = urlparse(self.path)
        if p.path not in ("/p", "/proxy", "/stream"): return None
        q = parse_qs(p.query)
        if q.get("k", [""])[0] != self.token: return False
        if p.path == "/stream" and self.cast_mgr:
            g = q.get("g", [""])[0]
            if g.isdigit() and int(g) != self.cast_mgr.stream_gen: return "stopped"
        return p.path, q.get("u", q.get("url", [""]))[0], q.get("r", q.get("ref", [""]))[0], q.get("o", q.get("org", [""]))[0]

    def do_HEAD(self):
        res = self._parse()
        if res is None: return self._fail(404)
        if res is False: return self._fail(403)
        if res == "stopped": return self._fail(410)
        _, t, r, o = res
        try:
            with open_upstream(t, r, o, timeout=8) as resp:
                m3u = resp.read(256).lstrip(b"\xef\xbb\xbf").startswith(b"#EXTM3U") or ".m3u8" in t.lower()
                self.send_response(200); self._cors(); self._dlna_hdr()
                self.send_header("Content-Type", "application/vnd.apple.mpegurl; charset=utf-8" if m3u else resp.headers.get("Content-Type", "application/octet-stream")); self.end_headers()
        except HTTPError as e: self._fail(e.code)
        except (OSError, ValueError): self._fail(502)

    def do_GET(self):
        p = urlparse(self.path); q = parse_qs(p.query)
        if p.path == "/app" or p.path.startswith("/app/"):
            rel = Path(p.path[5:] if p.path.startswith("/app/") and p.path[5:] else "index.html").name
            fp = Path(resource_path(f"web/{rel}"))
            return self._send(200, fp.read_bytes(), STATIC_MIME.get(fp.suffix.lower(), "application/octet-stream")) if fp.is_file() else self._fail(404)
        if p.path == "/tv": return self._send(200, TV_PLAYER_HTML.replace("__TOKEN__", self.token).encode("utf-8"), "text/html; charset=utf-8")
        if p.path == "/remote":
            fp = Path(resource_path("web/remote.html"))
            return self._send(200, fp.read_bytes(), "text/html; charset=utf-8") if fp.is_file() else self._fail(404)
        if p.path == "/tv/status":
            if q.get("k", [""])[0] != self.token: return self._fail(403)
            st = self.cast_mgr.browser_status() if self.cast_mgr else {}; st["channels"] = load_channels()
            return self._send(200, json.dumps(st, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
        res = self._parse()
        if res is None: return self._fail(404)
        if res is False: return self._fail(403)
        if res == "stopped": return self._fail(410)
        route, t, r, o = res
        ex = {"Range": self.headers["Range"]} if self.headers.get("Range") else None
        try: resp = open_upstream(t, r, o, ex)
        except HTTPError as e: return self._fail(e.code)
        except (OSError, ValueError): return self._fail(502)
        try:
            with resp:
                fu, first = resp.geturl(), resp.read(8192)
                if first.lstrip(b"\xef\xbb\xbf").startswith(b"#EXTM3U"):
                    out = self._rewrite((first + resp.read(5 * 1024 * 1024)).decode("utf-8", "replace"), fu, r, o, route).encode("utf-8")
                    self.send_response(200); self._cors(); self._dlna_hdr()
                    self.send_header("Content-Type", "application/vnd.apple.mpegurl; charset=utf-8"); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out); return
                self.send_response(resp.status); self._cors(); self._dlna_hdr(); self.send_header("Content-Type", resp.headers.get("Content-Type", "application/octet-stream"))
                for h in ("Content-Range", "Content-Length"):
                    if resp.headers.get(h): self.send_header(h, resp.headers[h])
                self.end_headers(); self.wfile.write(first)
                while chunk := resp.read(65536):
                    if route == "/stream" and self.cast_mgr and q.get("g", [""])[0].isdigit() and int(q["g"][0]) != self.cast_mgr.stream_gen: break
                    self.wfile.write(chunk)
        except (OSError, ValueError): pass

    def _rewrite(self, text, base, ref, org, route):
        host = self.headers.get("Host", "")
        if not re.match(r"^[0-9a-zA-Z.\-:]+$", host): host = f"{get_lan_ip_for()}:{self.port}"
        gq = f"&g={self.cast_mgr.stream_gen}" if (route == "/stream" and self.cast_mgr) else ""
        pref = f"http://{host}/stream?k={self.token}{gq}&url=" if route == "/stream" else f"http://{host}/proxy?k={self.token}&url="
        conv = lambda u: f"{pref}{quote(urljoin(base, u), safe='')}&r={quote(ref, safe='')}&o={quote(org, safe='')}"
        return "\n".join(ln if not ln.strip() else (re.sub(r'URI="([^"]+)"', lambda m: f'URI="{conv(m.group(1))}"', ln) if ln.strip().startswith("#") else conv(ln.strip())) for ln in text.splitlines()) + "\n"

def start_proxy():
    ProxyHandler.token = secrets.token_hex(12); srv = ThreadingHTTPServer(("0.0.0.0", 0), ProxyHandler); srv.daemon_threads = True; ProxyHandler.port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start(); return srv.server_address[1], ProxyHandler.token

def _lan_get(url: str, timeout: float = 3.0) -> bytes:
    with urlrequest.urlopen(urlrequest.Request(url, headers={"User-Agent": UA}), timeout=timeout) as r: return r.read(512 * 1024)

def _detect_brand(fn: str, mf: str, md: str, hint: str = "") -> str:
    txt = f"{fn} {mf} {md} {hint}".lower()
    for b in TV_BRANDS:
        if b in txt: return b.capitalize()
    return to_ascii_tr(mf) or "Smart TV"

def _parse_upnp(loc: str):
    try: root = ET.fromstring(_lan_get(loc, 3.0))
    except Exception: return None
    fn = mf = md = udn = av = rc = ""
    for el in root.iter():
        t, txt = el.tag.split("}", 1)[-1], (el.text or "").strip()
        if t == "friendlyName" and not fn and txt: fn = txt
        elif t == "manufacturer" and not mf and txt: mf = txt
        elif t == "modelName" and not md and txt: md = txt
        elif t == "UDN" and not udn and txt: udn = txt
        elif t == "service":
            st = ct = ""
            for ch in el:
                k, v = ch.tag.split("}", 1)[-1], (ch.text or "").strip()
                if k == "serviceType": st = v
                elif k == "controlURL": ct = v
            if "AVTransport" in st and ct and not av: av = urljoin(loc, ct)
            elif "RenderingControl" in st and ct and not rc: rc = urljoin(loc, ct)
    if not av: return None
    ip, brand = urlparse(loc).hostname or "", _detect_brand(fn, mf, md); key = udn or f"{ip}:{urlparse(loc).port or 80}"
    return {"id": f"dlna:{hashlib.sha1(key.encode()).hexdigest()[:12]}", "name": to_ascii_tr(fn or f"{brand} TV ({ip})"), "model": to_ascii_tr(md or "Smart TV"), "manufacturer": brand, "type": "DLNA", "ip": ip, "location": loc, "av_ctrl": av, "rc_ctrl": rc}

def _dlna_soap(ctrl: str, svc: str, act: str, body: str, timeout: float = 5.0) -> str:
    env = f'<?xml version="1.0" encoding="utf-8"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body><u:{act} xmlns:u="{svc}">{body}</u:{act}></s:Body></s:Envelope>'.encode("utf-8")
    req = urlrequest.Request(ctrl, data=env, headers={"Content-Type": 'text/xml; charset="utf-8"', "SOAPAction": f'"{svc}#{act}"', "User-Agent": UA}, method="POST")
    with urlrequest.urlopen(req, timeout=timeout) as r: return r.read(256 * 1024).decode("utf-8", "replace")

class CastManager:
    def __init__(self, proxy_info):
        self._proxy, self._lock = proxy_info, threading.Lock()
        self._cc, self._dlna, self._meta, self._paired = {}, {}, {}, {}
        for d in load_paired_tvs():
            self._paired[d["id"]] = self._meta[d["id"]] = d
            if d.get("av_ctrl"): self._dlna[d["id"]] = d
        self._pin_ws, self._active, self._paused, self._volume, self._muted, self.stream_gen, self._remote_room = None, None, False, 50, False, 1, ""
        self._browser = {"streamUrl": "", "channelName": "", "channelId": "", "paused": False, "volume": 80, "muted": False, "stopped": False}

    def _publish_remote(self, room: str, payload: dict):
        if room: threading.Thread(target=lambda: self._post_ntfy(room, json.dumps(payload, ensure_ascii=False).encode("utf-8")), daemon=True).start()
    @staticmethod
    def _post_ntfy(room: str, body: bytes):
        try:
            with urlrequest.urlopen(urlrequest.Request(f"https://ntfy.sh/sefacast_tv_{room.upper()}", data=body, headers={"User-Agent": UA}, method="POST"), timeout=4.0): pass
        except Exception: pass

    def _online(self, d: dict) -> bool:
        ip = d.get("ip") or ""
        if not ip: return False
        ports = [urlparse(d["av_ctrl"]).port or 80] if d.get("av_ctrl") else ([d.get("port") or 8009] if d.get("type") == "Chromecast" else ([8001, 8002] if d.get("type") == "Samsung Tizen" else ([3000] if d.get("type") == "LG webOS" else [8009, 8001, 3000, 9197, 80])))
        for p in ports:
            try:
                with socket.create_connection((ip, int(p)), timeout=0.6): return True
            except OSError: continue
        return False

    def get_saved_with_status(self) -> list:
        with self._lock: items = [dict(v) for v in self._paired.values()]
        if items:
            with ThreadPoolExecutor(max_workers=min(8, len(items))) as pool:
                for it, ok in zip(items, pool.map(self._online, items)): it["online"] = ok
        return items

    def _ssdp(self, timeout: float = 3.2, unicast_ip: str = "") -> list:
        locs, seen = [], set()
        sts = ("urn:schemas-upnp-org:device:MediaRenderer:1", "urn:schemas-upnp-org:service:AVTransport:1", "urn:dial-multiscreen-org:service:dial:1", "ssdp:all")
        dest, socks = (unicast_ip or "239.255.255.250", 1900), []
        for lip in ([get_lan_ip_for(unicast_ip)] if unicast_ip else get_all_local_ipv4s()):
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                if not unicast_ip: s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 3)
                s.bind((lip, 0)); s.settimeout(0.35); socks.append(s)
            except OSError: pass
        for _ in range(3):
            for s in socks:
                for st in sts:
                    try: s.sendto(f"M-SEARCH * HTTP/1.1\r\nHOST: {dest[0]}:{dest[1]}\r\nMAN: \"ssdp:discover\"\r\nMX: 2\r\nST: {st}\r\n\r\n".encode("ascii"), dest)
                    except OSError: pass
            time.sleep(0.12)
        end = time.monotonic() + timeout
        try:
            while time.monotonic() < end and socks:
                for s in socks:
                    try: data, _ = s.recvfrom(4096)
                    except OSError: continue
                    m = re.search(r"^LOCATION:\s*(.+)$", data.decode("utf-8", "ignore"), re.I | re.M)
                    if m and m.group(1).strip().startswith("http") and m.group(1).strip() not in seen: seen.add(m.group(1).strip()); locs.append(m.group(1).strip())
        finally:
            for s in socks:
                try: s.close()
                except OSError: pass
        return locs

    def _cc_meta(self, cast) -> tuple:
        info = getattr(cast, "cast_info", None); uid = str(getattr(cast, "uuid", None) or getattr(info, "uuid", None) or uuid.uuid4())
        name = to_ascii_tr(getattr(cast, "name", None) or getattr(info, "friendly_name", None) or "Chromecast")
        model = to_ascii_tr(getattr(cast, "model_name", None) or getattr(info, "model_name", None) or "Google Cast")
        mfg, ip, port = to_ascii_tr(getattr(info, "manufacturer", None) or "Google"), getattr(info, "host", None) or getattr(cast, "host", ""), getattr(info, "port", None) or getattr(cast, "port", 8009)
        did = f"cc:{uid}"; return did, {"id": did, "name": name, "model": model, "manufacturer": mfg, "type": "Chromecast", "ip": ip, "port": port}

    def _arp_candidates(self) -> dict:
        found = {}
        try:
            kw = {"capture_output": True, "text": True, "timeout": 2}
            if hasattr(subprocess, "CREATE_NO_WINDOW"): kw["creationflags"] = subprocess.CREATE_NO_WINDOW
            for ip, mac in re.findall(r"(\d+\.\d+\.\d+\.\d+)\s+([0-9a-fA-F\-:]{17})", subprocess.run(["arp", "-a"], **kw).stdout or ""):
                if not ip.startswith(("224.", "239.", "255.")) and not ip.endswith(".255"): found[ip] = TV_MAC_OUI.get(mac.upper().replace("-", ":")[:8], "")
        except Exception: pass
        return found

    def _probe_ip_ports(self, ip: str, vendor: str = "") -> list:
        out, open_p = [], []
        for p in (8008, 8009, 8001, 8002, 3000, 3001, 1900, 49152, 55000, 8060, 9197, 7676):
            try:
                with socket.create_connection((ip, p), timeout=0.22): open_p.append(p)
            except OSError: continue
        if not open_p: return out
        if 8009 in open_p or 8008 in open_p:
            try:
                import pychromecast
                c = pychromecast.get_chromecast_from_host((ip, 8009, None, None, f"Cast ({ip})"))
                if c: c.wait(timeout=2.0); did, meta = self._cc_meta(c); self._cc[did] = c; self._meta[did] = meta; out.append(meta)
            except Exception: pass
        if 8001 in open_p or 8002 in open_p:
            try:
                inf = json.loads(_lan_get(f"http://{ip}:8001/api/v2/", 1.5).decode("utf-8", "replace")).get("device") or {}
                did = f"tizen:{ip}"; meta = {"id": did, "name": to_ascii_tr(inf.get("name") or f"Samsung TV ({ip})"), "model": inf.get("modelName") or "Tizen", "manufacturer": "Samsung", "type": "Samsung Tizen", "ip": ip}
                self._meta[did] = meta; out.append(meta)
            except Exception: pass
        if 3000 in open_p or 3001 in open_p:
            did = f"webos:{ip}"; meta = {"id": did, "name": f"LG webOS TV ({ip})", "model": "webOS", "manufacturer": vendor or "LG", "type": "LG webOS", "ip": ip}; self._meta[did] = meta; out.append(meta)
        for p in (9197, 7676, 49152, 55000):
            if p in open_p:
                for path in ("/dmr", "/description.xml", "/smp_7_", "/"):
                    d = _parse_upnp(f"http://{ip}:{p}{path}")
                    if d:
                        if vendor and d["manufacturer"] == "DLNA": d["manufacturer"] = vendor
                        self._dlna[d["id"]] = self._meta[d["id"]] = d; out.append(d); break
        return out

    def discover(self) -> dict:
        found, cc_err = {}, ""
        def run_mdns():
            nonlocal cc_err
            try:
                import pychromecast
                casts, br = pychromecast.get_chromecasts(timeout=3.8)
                for c in casts: did, meta = self._cc_meta(c); self._cc[did] = c; self._meta[did] = meta; found[did] = meta
                try: br.stop_discovery()
                except Exception: pass
            except Exception as e: cc_err = str(e)
        def run_ssdp():
            with ThreadPoolExecutor(max_workers=8) as pool:
                for d in pool.map(_parse_upnp, self._ssdp(3.0)):
                    if d: self._dlna[d["id"]] = self._meta[d["id"]] = d; found[d["id"]] = d
        def run_subnet():
            arp_m, lan = self._arp_candidates(), get_lan_ip_for()
            targets = list(arp_m.keys())
            if lan != "127.0.0.1" and lan.count(".") == 3:
                pref = lan.rsplit(".", 1)[0]; targets.extend(f"{pref}.{i}" for i in range(1, 255) if f"{pref}.{i}" != lan and f"{pref}.{i}" not in arp_m)
            with ThreadPoolExecutor(max_workers=64) as pool:
                for res in pool.map(lambda ip: self._probe_ip_ports(ip, arp_m.get(ip, "")), targets):
                    for d in res: found.setdefault(d["id"], d)
        ts = [threading.Thread(target=fn, daemon=True) for fn in (run_mdns, run_ssdp, run_subnet)]
        for t in ts: t.start()
        for t in ts: t.join(timeout=6.0)
        return {"devices": sorted(found.values(), key=lambda d: (0 if d["type"] == "Chromecast" else 1, d["name"].lower())), "saved": self.get_saved_with_status(), "ccError": cc_err}

    def connect_manual(self, raw_addr: str) -> dict:
        clean = (raw_addr or "").strip().split("://")[-1].split("/")[0].strip()
        if not clean: return {"ok": False, "error": "Gecerli IP girin."}
        host, cport = (clean.rsplit(":", 1)[0].strip(), int(clean.rsplit(":", 1)[1])) if (":" in clean and clean.rsplit(":", 1)[1].isdigit()) else (clean, None)
        try: ipaddress.ip_address(host)
        except ValueError:
            try: host = socket.gethostbyname(host)
            except OSError: return {"ok": False, "error": "IP cozumlenemedi."}
        try:
            import pychromecast
            c = pychromecast.get_chromecast_from_host((host, cport or 8009, None, None, f"TV ({host})"))
            if c: c.wait(timeout=3.0); did, meta = self._cc_meta(c); self._cc[did] = c; self._meta[did] = meta; return {"ok": True, "device": meta}
        except Exception: pass
        locs = self._ssdp(1.8, host) + [f"http://{host}:9197/dmr", f"http://{host}:7676/smp_7_", f"http://{host}:49152/description.xml", f"http://{host}:55000/description.xml"]
        if cport: locs.insert(0, f"http://{host}:{cport}/description.xml")
        for loc in locs:
            d = _parse_upnp(loc)
            if d: self._dlna[d["id"]] = self._meta[d["id"]] = d; return {"ok": True, "device": d}
        return {"ok": False, "error": f"{host} adresinde Chromecast/DLNA bulunamadi."}

    def pair_start(self, raw_ip: str, mode: str = "prompt") -> dict:
        ip = (raw_ip or "").strip().split("://")[-1].split("/")[0].split(":")[0].strip()
        try: ipaddress.ip_address(ip)
        except ValueError: return {"ok": False, "error": "Gecerli IPv4 girin."}
        try:
            inf = json.loads(_lan_get(f"http://{ip}:8001/api/v2/", 2.0).decode("utf-8", "replace")).get("device") or {}
            b64 = base64.b64encode(APP_NAME.encode("utf-8")).decode("ascii")
            for p, tls in ((8002, True), (8001, False)):
                try:
                    ws = _WsClient(ip, p, f"/api/v2/channels/samsung.remote.control?name={b64}", tls, 16.0); msg = json.loads(ws.recv_text(16.0)); ws.close()
                    if msg.get("event") == "ms.channel.connect":
                        dev = {"id": f"tizen:{ip}", "name": to_ascii_tr(inf.get("name") or f"Samsung TV ({ip})"), "type": "Samsung Tizen", "ip": ip, "token": (msg.get("data") or {}).get("token", ""), "manufacturer": "Samsung"}
                        self._save_paired(dev); return {"ok": True, "paired": True, "device": dev}
                except Exception: continue
        except Exception: pass
        try:
            ws = _WsClient(ip, 3000, "/", False, 18.0)
            ws.send_text(json.dumps({"type": "register", "id": "r0", "payload": {"forcePairing": False, "pairingType": "PIN" if mode == "pin" else "PROMPT", "manifest": {"manifestVersion": 1, "appVersion": "1.0", "signed": {"appId": "com.sefacast.tv", "created": "2024", "localizedAppNames": {"": APP_NAME}}, "permissions": ["LAUNCH", "CONTROL_AUDIO", "CONTROL_INPUT_MEDIA_PLAYBACK"]}}}))
            while True:
                r = json.loads(ws.recv_text(18.0))
                if r.get("type") == "response" and (r.get("payload") or {}).get("pairingType") == "PIN":
                    with self._lock:
                        if self._pin_ws: self._pin_ws.close()
                        self._pin_ws, self._pin_ip = ws, ip
                    return {"ok": True, "needsPin": True, "message": "TV ekranindaki PIN kodunu girin."}
                if r.get("type") == "registered":
                    key = (r.get("payload") or {}).get("client-key", ""); ws.close()
                    dev = {"id": f"webos:{ip}", "name": f"LG webOS TV ({ip})", "type": "LG webOS", "ip": ip, "clientKey": key, "manufacturer": "LG"}
                    self._save_paired(dev); return {"ok": True, "paired": True, "device": dev}
                if r.get("type") == "error": ws.close(); return {"ok": False, "error": "TV reddetti."}
        except Exception: pass
        return {"ok": False, "error": f"{ip} Samsung/LG eslestirmeye yanit vermedi."}

    def pair_submit_pin(self, pin: str) -> dict:
        with self._lock: ws, ip = self._pin_ws, getattr(self, "_pin_ip", "")
        if not ws: return {"ok": False, "error": "Aktif PIN oturumu yok."}
        try:
            ws.send_text(json.dumps({"type": "request", "id": "p0", "uri": "ssap://pairing/setPin", "payload": {"pin": pin.strip()}}))
            while True:
                r = json.loads(ws.recv_text(12.0))
                if r.get("type") == "registered":
                    key = (r.get("payload") or {}).get("client-key", ""); ws.close(); self._pin_ws = None
                    dev = {"id": f"webos:{ip}", "name": f"LG webOS TV ({ip})", "type": "LG webOS", "ip": ip, "clientKey": key, "manufacturer": "LG"}
                    self._save_paired(dev); return {"ok": True, "paired": True, "device": dev}
                if r.get("type") == "error": return {"ok": False, "error": "PIN hatali."}
        except Exception as e: self._pin_ws = None; return {"ok": False, "error": str(e)}

    def _save_paired(self, dev: dict):
        with self._lock:
            ex, clean = self._paired.get(dev["id"]), dict(dev)
            if ex and ex.get("customName"): clean["name"], clean["customName"] = ex["name"], True
            self._paired[dev["id"]] = self._meta[dev["id"]] = clean; save_paired_tvs(list(self._paired.values()))

    def rename_paired(self, did: str, name: str) -> dict:
        if not (name := to_ascii_tr((name or "").strip())): return {"ok": False}
        with self._lock:
            if did in self._paired:
                self._paired[did]["name"], self._paired[did]["customName"] = name, True
                if did in self._meta: self._meta[did]["name"] = name
                save_paired_tvs(list(self._paired.values()))
        return {"ok": True, "saved": self.get_saved_with_status()}

    def remove_paired(self, did: str) -> dict:
        with self._lock: self._paired.pop(did, None); save_paired_tvs(list(self._paired.values()))
        return {"ok": True, "saved": self.get_saved_with_status()}

    @staticmethod
    def pick_best_url(urls: list, referer: str = "", origin: str = "") -> str:
        if len(urls) <= 1: return urls[0] if urls else ""
        def _try(u):
            try:
                with open_upstream(u, referer, origin, timeout=2.0) as r:
                    if r.read(512).lstrip(b"\xef\xbb\xbf").startswith(b"#EXTM3U"): return u
            except Exception: pass
            return None
        with ThreadPoolExecutor(max_workers=min(6, len(urls))) as pool:
            for res in pool.map(_try, urls):
                if res: return res
        return urls[0]

    def _tv_url(self, tv_ip: str, u: str, r: str, o: str) -> str:
        return f"http://{get_lan_ip_for(tv_ip)}:{self._proxy[0]}/stream?k={self._proxy[1]}&g={self.stream_gen}&url={quote(u, safe='')}&r={quote(r or '', safe='')}&o={quote(o or '', safe='')}"

    def _dlna_get_vol(self, dlna: dict) -> tuple:
        if not dlna.get("rc_ctrl"): return self._volume, self._muted
        try:
            xr = _dlna_soap(dlna["rc_ctrl"], "urn:schemas-upnp-org:service:RenderingControl:1", "GetVolume", "<InstanceID>0</InstanceID><Channel>Master</Channel>", 2.5)
            m = re.search(r"<CurrentVolume>(\d+)</CurrentVolume>", xr)
            v = max(0, min(100, int(m.group(1)))) if m else self._volume
            xm = _dlna_soap(dlna["rc_ctrl"], "urn:schemas-upnp-org:service:RenderingControl:1", "GetMute", "<InstanceID>0</InstanceID><Channel>Master</Channel>", 2.5)
            mm = re.search(r"<CurrentMute>(\d+)</CurrentMute>", xm)
            mu = bool(int(mm.group(1))) if mm else self._muted
            return v, mu
        except Exception: return self._volume, self._muted

    def get_volume(self) -> dict:
        with self._lock: act = self._active
        if not act: return {"ok": False}
        did = act["id"]
        if act["type"] == "Chromecast" and did in self._cc:
            st = self._cc[did].status
            if st and st.volume_level is not None:
                self._volume, self._muted = round(float(st.volume_level) * 100), bool(st.volume_muted)
        elif act["type"] == "DLNA" and did in self._dlna:
            self._volume, self._muted = self._dlna_get_vol(self._dlna[did])
        return {"ok": True, "volume": self._volume, "muted": self._muted}

    def play(self, did: str, ch: dict) -> dict:
        with self._lock: meta, cc, dlna = self._meta.get(did) or self._paired.get(did), self._cc.get(did), self._dlna.get(did)
        if not meta: return {"ok": False, "error": "Cihaz bulunamadi."}
        urls = ch.get("urls") or []
        if not urls: return {"ok": False, "error": "Adres yok."}
        self.stream_gen += 1
        ref, org = ch.get("referer", ""), ch.get("origin", ""); chosen = self.pick_best_url(urls, ref, org)
        surl = self._tv_url(meta.get("ip", ""), chosen, ref, org); title = to_ascii_tr(ch.get("name", "Canli TV"))
        with self._lock: self._browser = {"streamUrl": surl, "channelName": title, "channelId": ch.get("id", ""), "paused": False, "volume": self._volume, "muted": self._muted, "stopped": False}

        if did.startswith("webos:"):
            ip = meta["ip"]
            try:
                ws = _WsClient(ip, 3000, "/", False, 8.0)
                ws.send_text(json.dumps({"type": "register", "id": "r1", "payload": {"client-key": meta.get("clientKey", "")}})); ws.recv_text(6.0)
                ws.send_text(json.dumps({"type": "request", "id": "o1", "uri": "ssap://system.launcher/open", "payload": {"target": f"http://{get_lan_ip_for(ip)}:{self._proxy[0]}/tv"}})); ws.close()
                self._save_paired(meta)
                with self._lock: self._active, self._paused = {"id": did, "type": "LG webOS", "name": meta["name"], "ip": ip}, False
                return {"ok": True, "device": meta, "volume": self._volume, "muted": False}
            except Exception as e: return {"ok": False, "error": f"LG webOS: {e}"}

        if did.startswith("tizen:"):
            ip = meta["ip"]; dm = next((d for d in self._dlna.values() if d.get("ip") == ip), None)
            if dm: dlna, did = dm, dm["id"]
            else:
                try:
                    b64, tok = base64.b64encode(APP_NAME.encode("utf-8")).decode("ascii"), meta.get("token", "")
                    ws = _WsClient(ip, 8002 if tok else 8001, f"/api/v2/channels/samsung.remote.control?name={b64}" + (f"&token={tok}" if tok else ""), bool(tok), 8.0); ws.recv_text(5.0)
                    ws.send_text(json.dumps({"method": "ms.channel.emit", "params": {"event": "ed.apps.launch", "to": "host", "data": {"appId": "org.tizen.browser", "action_type": "NATIVE_LAUNCH", "metaTag": f"http://{get_lan_ip_for(ip)}:{self._proxy[0]}/tv"}}})); ws.close()
                    self._save_paired(meta)
                    with self._lock: self._active, self._paused = {"id": did, "type": "Samsung Tizen", "name": meta["name"], "ip": ip}, False
                    return {"ok": True, "device": meta, "volume": self._volume, "muted": False}
                except Exception as e: return {"ok": False, "error": f"Samsung Tizen: {e}"}

        if did.startswith("cc:") and cc is None and meta.get("ip"):
            try:
                import pychromecast
                cc = pychromecast.get_chromecast_from_host((meta["ip"], int(meta.get("port") or 8009), None, None, meta["name"]))
                if cc: self._cc[did] = cc
            except Exception: cc = None

        if did.startswith("cc:") and cc is not None:
            try:
                cc.wait(timeout=8.0); mc = cc.media_controller
                mc.play_media(surl, "application/x-mpegURL", title=title, stream_type="LIVE", thumb=ch.get("logo") or None); mc.block_until_active(timeout=8.0)
                vol = round(float(cc.status.volume_level) * 100) if cc.status and cc.status.volume_level is not None else 50
                muted = bool(cc.status.volume_muted) if cc.status else False; self._save_paired(meta)
                with self._lock: self._active, self._paused, self._volume, self._muted = {"id": did, "type": "Chromecast", "name": meta["name"], "ip": meta["ip"]}, False, vol, muted
                return {"ok": True, "device": meta, "volume": vol, "muted": muted}
            except Exception as e: return {"ok": False, "error": f"Chromecast: {e}"}

        if did.startswith("dlna:") and dlna is not None:
            svc, eu, et = "urn:schemas-upnp-org:service:AVTransport:1", xml_escape(surl), xml_escape(title)
            didl = f'<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/"><item id="0" parentID="-1" restricted="1"><dc:title>{et}</dc:title><upnp:class>object.item.videoItem.videoBroadcast</upnp:class><res protocolInfo="{{p}}">{eu}</res></item></DIDL-Lite>'
            err = None
            for md in (xml_escape(didl.format(p="http-get:*:application/vnd.apple.mpegurl:DLNA.ORG_OP=01;DLNA.ORG_CI=0")), xml_escape(didl.format(p="http-get:*:application/x-mpegURL:*")), ""):
                try: _dlna_soap(dlna["av_ctrl"], svc, "SetAVTransportURI", f"<InstanceID>0</InstanceID><CurrentURI>{eu}</CurrentURI><CurrentURIMetaData>{md}</CurrentURIMetaData>"); err = None; break
                except Exception as e: err = e
            if err: return {"ok": False, "error": f"DLNA: {err}"}
            _dlna_soap(dlna["av_ctrl"], svc, "Play", "<InstanceID>0</InstanceID><Speed>1</Speed>")
            self._save_paired(dlna); v, mu = self._dlna_get_vol(dlna)
            with self._lock: self._active, self._paused, self._volume, self._muted = {"id": did, "type": "DLNA", "name": meta["name"], "ip": meta["ip"]}, False, v, mu
            return {"ok": True, "device": meta, "volume": v, "muted": mu}

        return {"ok": False, "error": "Cihaz baglantisi yok."}

    def browser_activate(self, ch: dict) -> dict:
        urls = (ch or {}).get("urls") or []
        if not urls: return {"ok": False, "error": "Adres yok."}
        self.stream_gen += 1; ref, org = ch.get("referer", ""), ch.get("origin", ""); chosen = self.pick_best_url(urls, ref, org); lan = get_lan_ip_for()
        surl = f"http://{lan}:{self._proxy[0]}/stream?k={self._proxy[1]}&g={self.stream_gen}&url={quote(chosen, safe='')}&r={quote(ref or '', safe='')}&o={quote(org or '', safe='')}"
        tv_url = f"http://{lan}:{self._proxy[0]}/tv"
        with self._lock:
            self._remote_room = ""
            self._browser = {"streamUrl": surl, "channelName": to_ascii_tr(ch.get("name", "")), "channelId": ch.get("id", ""), "paused": False, "volume": self._volume, "muted": self._muted, "stopped": False}
            self._active = {"id": "browser:tv", "type": "Yerel TV", "name": "TV Tarayicisi", "ip": lan}
        return {"ok": True, "tvUrl": tv_url, "qrSvg": make_qr_svg(tv_url), "device": {"id": "browser:tv", "name": "TV Tarayicisi", "type": "Tarayici", "ip": lan}}

    def remote_activate(self, room: str, ch: dict) -> dict:
        urls, room = (ch or {}).get("urls") or [], (room or "").strip().upper()
        if not urls or not room: return {"ok": False, "error": "Oda kodu eksik."}
        chosen = self.pick_best_url(urls, ch.get("referer", ""), ch.get("origin", ""))
        rurl = f"http://{get_lan_ip_for()}:{self._proxy[0]}/remote?room={room}"
        with self._lock: self._remote_room, self._active, self._paused = room, {"id": f"remote:{room}", "type": "Uzaktan Oda", "name": f"Oda {room}", "ip": "Internet"}, False
        self._publish_remote(room, {"action": "play", "streamUrl": chosen, "channelName": to_ascii_tr(ch.get("name", "Canli TV")), "ts": int(time.time())})
        return {"ok": True, "room": room, "remoteUrl": rurl, "qrSvg": make_qr_svg(rurl), "device": {"id": f"remote:{room}", "name": f"Uzaktan Oda ({room})", "type": "Uzaktan", "ip": "Internet"}}

    def browser_info(self): u = f"http://{get_lan_ip_for()}:{self._proxy[0]}/tv"; return {"tvUrl": u, "qrSvg": make_qr_svg(u)}
    def remote_info(self, room: str): rm = (room or "").strip().upper() or secrets.token_hex(3).upper(); u = f"http://{get_lan_ip_for()}:{self._proxy[0]}/remote?room={rm}"; return {"room": rm, "remoteUrl": u, "qrSvg": make_qr_svg(u)}
    def browser_status(self):
        with self._lock: return dict(self._browser)

    def toggle_pause(self) -> dict:
        with self._lock: act, p, rm = self._active, not self._paused, self._remote_room
        if not act: return {"ok": False}
        try:
            if act["type"] == "Chromecast": (self._cc[act["id"]].media_controller.pause if p else self._cc[act["id"]].media_controller.play)()
            elif act["type"] == "DLNA": _dlna_soap(self._dlna[act["id"]]["av_ctrl"], "urn:schemas-upnp-org:service:AVTransport:1", "Pause" if p else "Play", "<InstanceID>0</InstanceID>" + ("" if p else "<Speed>1</Speed>"))
            elif act["type"] == "Uzaktan Oda": self._publish_remote(rm, {"action": "pause" if p else "resume"})
            with self._lock: self._paused = self._browser["paused"] = p
            return {"ok": True, "paused": p}
        except Exception as e: return {"ok": False, "error": str(e)}

    def set_volume(self, lvl: int) -> dict:
        lvl = max(0, min(100, int(lvl)))
        with self._lock: act = self._active
        if not act: return {"ok": False}
        try:
            if act["type"] == "Chromecast":
                self._cc[act["id"]].set_volume(lvl / 100.0)
                if lvl > 0: self._cc[act["id"]].set_volume_muted(False)
            elif act["type"] == "DLNA" and self._dlna[act["id"]].get("rc_ctrl"):
                _dlna_soap(self._dlna[act["id"]]["rc_ctrl"], "urn:schemas-upnp-org:service:RenderingControl:1", "SetVolume", f"<InstanceID>0</InstanceID><Channel>Master</Channel><DesiredVolume>{lvl}</DesiredVolume>")
            with self._lock:
                self._volume = self._browser["volume"] = lvl
                if lvl > 0: self._muted = self._browser["muted"] = False
            return {"ok": True, "volume": lvl, "muted": self._muted}
        except Exception as e: return {"ok": False, "error": str(e)}

    def toggle_mute(self) -> dict:
        with self._lock: act, nm = self._active, not self._muted
        if not act: return {"ok": False}
        try:
            if act["type"] == "Chromecast": self._cc[act["id"]].set_volume_muted(nm)
            elif act["type"] == "DLNA" and self._dlna[act["id"]].get("rc_ctrl"):
                _dlna_soap(self._dlna[act["id"]]["rc_ctrl"], "urn:schemas-upnp-org:service:RenderingControl:1", "SetMute", f"<InstanceID>0</InstanceID><Channel>Master</Channel><DesiredMute>{1 if nm else 0}</DesiredMute>")
            with self._lock: self._muted = self._browser["muted"] = nm
            return {"ok": True, "muted": nm}
        except Exception as e: return {"ok": False, "error": str(e)}

    def stop(self) -> dict:
        self.stream_gen += 1
        with self._lock:
            act, rm = self._active, self._remote_room; self._active, self._paused, self._remote_room = None, False, ""
            self._browser["streamUrl"], self._browser["stopped"] = "", True
        if rm: self._publish_remote(rm, {"action": "stop", "ts": int(time.time())})
        if act:
            try:
                if act["type"] == "Chromecast" and act["id"] in self._cc:
                    try: self._cc[act["id"]].media_controller.stop()
                    except Exception: pass
                    self._cc[act["id"]].quit_app()
                elif act["type"] == "DLNA" and act["id"] in self._dlna:
                    _dlna_soap(self._dlna[act["id"]]["av_ctrl"], "urn:schemas-upnp-org:service:AVTransport:1", "Stop", "<InstanceID>0</InstanceID>")
            except Exception: pass
        return {"ok": True}

class Api:
    def __init__(self):
        self._window, self._proxy, self._cast = None, (0, ""), None
        self._fs = self._mini = False; self._norm_sz, self._drag = (1280, 760), (0, 0)
        self._test, self._tlock = {"running": False, "done": 0, "total": 0, "dead": [], "order": {}}, threading.Lock()

    def boot(self): return {"channels": load_channels(), "state": load_state(), "savedTvs": self._cast.get_saved_with_status(), "proxy": {"port": self._proxy[0], "token": self._proxy[1]}}
    def save_state(self, s):
        try: atomic_write(STATE_FILE, json.dumps(s, ensure_ascii=False, indent=2)); return True
        except Exception: return False
    def pick_best_url(self, urls, referer="", origin=""): return self._cast.pick_best_url(urls or [], referer or "", origin or "")

    def save_channel(self, ch):
        name, cat = to_ascii_tr((ch.get("name") or "").strip()), to_ascii_tr((ch.get("category") or "").strip())
        urls = [u.strip() for u in (ch.get("urls") or []) if isinstance(u, str) and re.match(r"^https?://", u.strip())]
        if not name or not cat or not urls: return {"ok": False, "error": "Kanal adi, kategori ve M3U8 adresi girin."}
        cid = (ch.get("id") or "").strip() or f"custom_{_tr_norm(name) or 'ch'}_{secrets.token_hex(3)}"
        entry = {"id": cid, "name": name, "category": cat, "urls": urls[:8], "logo": (ch.get("logo") or "").strip(), "custom": True}
        if (ch.get("referer") or "").strip(): entry["referer"] = ch["referer"].strip()
        if (ch.get("origin") or "").strip(): entry["origin"] = ch["origin"].strip()
        atomic_write(CUSTOM_CHANNELS, json.dumps({"channels": [entry] + [x for x in _load_custom_channels() if x["id"] != cid]}, ensure_ascii=False, indent=2))
        return {"ok": True, "id": cid, "channels": load_channels()}

    def delete_channel(self, cid):
        atomic_write(CUSTOM_CHANNELS, json.dumps({"channels": [x for x in _load_custom_channels() if x["id"] != (cid or "").strip()]}, ensure_ascii=False, indent=2))
        return {"ok": True, "channels": load_channels()}

    def toggle_fullscreen(self):
        if self._mini: self.set_mini(False, False)
        self._window.toggle_fullscreen(); self._fs = not self._fs; return self._fs
    def set_on_top(self, flag): self._window.on_top = bool(flag); return bool(flag)

    def _set_border(self, vis):
        try:
            from System import Action; from System.Windows.Forms import FormBorderStyle
            f = self._window.native; f.Invoke(Action(lambda: setattr(f, "FormBorderStyle", FormBorderStyle.Sizable if vis else getattr(FormBorderStyle, "None"))))
        except Exception: pass

    def set_mini(self, flag, keep_top=False):
        flag = bool(flag)
        if flag == self._mini: return self._mini
        if flag:
            if self._fs: self._window.toggle_fullscreen(); self._fs = False
            self._norm_sz = (self._window.width, self._window.height); self._window.on_top = True; self._set_border(False); self._window.resize(480, 280)
        else: self._set_border(True); self._window.on_top = bool(keep_top); self._window.resize(*self._norm_sz)
        self._mini = flag; return self._mini

    def drag_start(self):
        try: self._drag = (self._window.x, self._window.y)
        except Exception: self._drag = (0, 0)
        return True
    def drag_move(self, dx, dy):
        try: self._window.move(int(self._drag[0] + dx), int(self._drag[1] + dy))
        except Exception: pass
        return True

    def cast_saved_list(self): return self._cast.get_saved_with_status()
    def cast_discover(self): return self._cast.discover()
    def cast_manual(self, a): return self._cast.connect_manual(a)
    def cast_pair_start(self, ip, m="prompt"): return self._cast.pair_start(ip, m)
    def cast_pair_pin(self, p): return self._cast.pair_submit_pin(p)
    def cast_rename_paired(self, i, n): return self._cast.rename_paired(i, n)
    def cast_remove_paired(self, i): return self._cast.remove_paired(i)
    def cast_browser_info(self): return self._cast.browser_info()
    def cast_browser_activate(self, c): return self._cast.browser_activate(c)
    def cast_remote_info(self, r): return self._cast.remote_info(r)
    def cast_remote_activate(self, r, c): return self._cast.remote_activate(r, c)
    def cast_play(self, i, c): return self._cast.play(i, c)
    def cast_toggle_pause(self): return self._cast.toggle_pause()
    def cast_get_volume(self): return self._cast.get_volume()
    def cast_volume(self, l): return self._cast.set_volume(l)
    def cast_toggle_mute(self): return self._cast.toggle_mute()
    def cast_stop(self): return self._cast.stop()

    def allow_firewall(self):
        if sys.platform != "win32": return {"ok": True, "msg": "Windows disi sistem."}
        port = self._proxy[0]
        ps = f'New-NetFirewallRule -DisplayName "SefaCast-TV" -Direction Inbound -Protocol TCP -LocalPort {port} -Action Allow -ErrorAction SilentlyContinue'
        try:
            kw = {"capture_output": True, "text": True, "timeout": 6}
            if hasattr(subprocess, "CREATE_NO_WINDOW"): kw["creationflags"] = subprocess.CREATE_NO_WINDOW
            if subprocess.run(["powershell", "-NoProfile", "-Command", ps], **kw).returncode == 0: return {"ok": True, "msg": f"Port {port} Firewall izni eklendi."}
            subprocess.run(["powershell", "-NoProfile", "-Command", f'Start-Process powershell -Verb RunAs -ArgumentList \'-NoProfile -Command "{ps}"\''], **kw)
            return {"ok": True, "msg": f"Yonetici izni istendi (Port {port})."}
        except Exception as e: return {"ok": False, "msg": f"Hata: {e}"}

    def network_status(self):
        lan, port = get_lan_ip_for(), self._proxy[0]
        try: import pychromecast; cc = True  # noqa: F401
        except ImportError: cc = False
        reach = False
        try:
            with socket.create_connection((lan, port), timeout=1.0): reach = True
        except OSError: pass
        return {"lanIp": lan, "port": port, "reachable": reach, "pychromecast": cc, "ruleCmd": f'New-NetFirewallRule -DisplayName "SefaCast-TV" -Direction Inbound -Protocol TCP -LocalPort {port} -Action Allow'}

    def sync_iptv_tr(self):
        m3u, err = "", ""
        for u in IPTV_ORG_URLS:
            try:
                with open_upstream(u, timeout=12) as r: m3u = r.read(4 * 1024 * 1024).decode("utf-8", "replace")
                if "#EXTINF" in m3u: break
            except Exception as e: err = str(e)
        if "#EXTINF" not in m3u: return {"ok": False, "error": f"Liste indirilemedi: {err}"}
        inc, base = parse_m3u_channels(m3u), _load_base_channels()
        by_id, by_n = {c["id"]: dict(c) for c in base}, {_tr_norm(c["name"]): c["id"] for c in base}
        added = updated = 0
        for it in inc:
            k = _tr_norm(it["name"]); tid = by_n.get(k) or (it["id"] if it["id"] in by_id else None)
            if tid:
                ex = by_id[tid]; nu = [u for u in it["urls"] if u not in ex["urls"]]
                if nu: ex["urls"] = (nu + ex["urls"])[:8]; updated += 1
                if not ex.get("logo") and it.get("logo"): ex["logo"] = it["logo"]
            else:
                if it["id"] in by_id: it["id"] = f"{it['id']}_{secrets.token_hex(2)}"
                by_id[it["id"]], by_n[k], added = it, it["id"], added + 1
        merged = list(by_id.values())
        atomic_write(USER_CHANNELS, json.dumps({"version": 3, "channels": merged}, ensure_ascii=False, indent=1))
        return {"ok": True, "added": added, "updated": updated, "count": len(merged), "channels": load_channels()}

    def update_channels(self, url):
        url = (url or "").strip()
        if not url.startswith("https://"): return {"ok": False, "error": "https:// ile baslayan adres girin."}
        try:
            with open_upstream(url, timeout=12) as r: fresh = normalize_channels(json.loads(r.read(3 * 1024 * 1024).decode("utf-8-sig")))
        except Exception as e: return {"ok": False, "error": str(e)}
        if not fresh: return {"ok": False, "error": "Gecerli kanal yok."}
        atomic_write(USER_CHANNELS, json.dumps({"version": 3, "channels": fresh}, ensure_ascii=False, indent=1))
        m = load_channels(); return {"ok": True, "updated": True, "count": len(m), "channels": m}

    @staticmethod
    def _probe(url, ref, org="", timeout=2.0):
        try:
            with open_upstream(url, ref, org, timeout=timeout) as r: return r.read(1024).lstrip(b"\xef\xbb\xbf").startswith(b"#EXTM3U")
        except Exception: return False

    def start_test(self, channels, timeout=2.0, workers=24):
        with self._tlock:
            if self._test["running"]: return False
            chans = normalize_channels(channels); self._test = {"running": True, "done": 0, "total": len(chans), "dead": [], "order": {}}
        threading.Thread(target=self._run_test, args=(chans, float(timeout), int(workers)), daemon=True).start(); return True

    def _run_test(self, chans, timeout, workers):
        def chk(ch):
            ok = [u for u in ch["urls"] if self._probe(u, ch.get("referer", ""), ch.get("origin", ""), timeout)]
            with self._tlock:
                self._test["done"] += 1
                if ok: self._test["order"][ch["id"]] = ok + [u for u in ch["urls"] if u not in ok]
                else: self._test["dead"].append(ch["id"])
        try:
            with ThreadPoolExecutor(max_workers=workers) as pool: list(pool.map(chk, chans))
        finally:
            with self._tlock: self._test["running"] = False

    def test_progress(self):
        with self._tlock:
            t = self._test; return {"running": t["running"], "done": t["done"], "total": t["total"], "dead": list(t["dead"]), "order": dict(t["order"])}

def main():
    import webview
    st = load_state()["settings"]
    os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = " ".join(["--autoplay-policy=no-user-gesture-required"] + ([] if st.get("hwAccel", True) else ["--disable-gpu"]))
    api = Api(); api._proxy = start_proxy(); api._cast = CastManager(api._proxy); ProxyHandler.cast_mgr = api._cast
    ico = Path(resource_path("assets/sefacast.ico"))
    kw = {"js_api": api, "width": 1280, "height": 760, "min_size": (420, 240), "background_color": "#0B0E14"}
    if ico.exists(): kw["icon"] = str(ico)
    try: win = webview.create_window(APP_NAME, f"http://127.0.0.1:{api._proxy[0]}/app/index.html", **kw)
    except TypeError: kw.pop("icon", None); win = webview.create_window(APP_NAME, f"http://127.0.0.1:{api._proxy[0]}/app/index.html", **kw)
    api._window = win; DATA_DIR.mkdir(parents=True, exist_ok=True)
    webview.start(storage_path=str(DATA_DIR / "webview"), private_mode=False)

if __name__ == "__main__": main()
