# -*- coding: utf-8 -*-
"""SefaCast-TV v1.0 Final Release - %100 ASCII Temiz Kurulum Betigi"""
import json, os, shutil, struct, subprocess, sys, zlib
from pathlib import Path
from urllib import request as urlrequest

ROOT = Path(__file__).resolve().parent


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def _render_icon_png(sz: int) -> bytes:
    rows = bytearray()
    cx, cy = sz * 0.5, sz * 0.50
    for y in range(sz):
        rows.append(0)
        for x in range(sz):
            nx, ny = (x + 0.5) / sz, (y + 0.5) / sz
            dx, dy = abs(nx - 0.5), abs(ny - 0.5)
            r, g, b, a = 11, 14, 20, 255
            if max(dx, dy) > 0.46 and (dx - 0.36) ** 2 + (dy - 0.36) ** 2 > 0.14 ** 2:
                a = 0
            else:
                r, g, b = 12, 22, 38
                in_b = 0.14 <= nx <= 0.86 and 0.18 <= ny <= 0.76
                edge = in_b and (nx < 0.21 or nx > 0.79 or ny < 0.25 or ny > 0.69)
                stand = (0.32 <= nx <= 0.68 and 0.81 <= ny <= 0.87) or (0.45 <= nx <= 0.55 and 0.76 <= ny <= 0.82)
                if edge or stand: r, g, b = 56, 189, 248
                elif in_b:
                    r, g, b = 15, 28, 46
                    dist = ((x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2) ** 0.5 / sz
                    if dist < 0.09 or (0.15 < dist < 0.21 and nx >= 0.48): r, g, b = 45, 212, 191
            rows.extend((r, g, b, a))
    return b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", struct.pack("!IIBBBBB", sz, sz, 8, 6, 0, 0, 0)) + _png_chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + _png_chunk(b"IEND", b"")


def write_sefacast_ico(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    sizes = (48, 32, 16)
    imgs = [_render_icon_png(s) for s in sizes]
    off = 6 + 16 * len(imgs)
    dirs = [struct.pack("<BBBBHHII", s, s, 0, 0, 1, 32, len(d), off + sum(len(x) for x in imgs[:i])) for i, (s, d) in enumerate(zip(sizes, imgs))]
    with open(path, "wb") as f:
        f.write(struct.pack("<HHH", 0, 1, len(imgs)) + b"".join(dirs) + b"".join(imgs))


CHANNELS_DATA = [
    ("trt1","TRT 1","Ulusal",["https://tv-trt1.medya.trt.com.tr/master.m3u8","https://tv-trt1-dai.medya.trt.com.tr/master.m3u8"],"https://upload.wikimedia.org/wikipedia/commons/8/85/TRT_1_logo_%282021-%29.svg","https://www.trtizle.com/"),
    ("trt2","TRT 2","Ulusal",["https://tv-trt2.medya.trt.com.tr/master.m3u8"],"https://upload.wikimedia.org/wikipedia/commons/2/26/TRT_2_logo_%282019%29.svg","https://www.trtizle.com/"),
    ("trtturk","TRT Turk","Ulusal",["https://tv-trtturk.medya.trt.com.tr/master.m3u8"],"","https://www.trtizle.com/"),
    ("trtavaz","TRT Avaz","Ulusal",["https://tv-trtavaz.medya.trt.com.tr/master.m3u8"],"","https://www.trtizle.com/"),
    ("trtkurdi","TRT Kurdi","Ulusal",["https://tv-trtkurdi.medya.trt.com.tr/master.m3u8"],"","https://www.trtizle.com/"),
    ("atv","ATV","Ulusal",["https://trkvz-live.ercdn.net/atvhd/atvhd.m3u8","https://yayin.turkuvazradyolar.com/atv/atv.m3u8"],"https://upload.wikimedia.org/wikipedia/commons/4/45/Atv_logo_2010.svg","https://www.atv.com.tr/"),
    ("kanald","Kanal D","Ulusal",["https://demiroren-live.daioncdn.net/kanald/kanald.m3u8","https://live.duhnet.tv/S2/HLS_LIVE/kanaldnp/playlist.m3u8"],"https://upload.wikimedia.org/wikipedia/commons/4/43/Kanal_D_logo.svg","https://www.kanald.com.tr/"),
    ("showtv","Show TV","Ulusal",["https://ciner-live.daioncdn.net/showtv/showtv.m3u8","https://rmnxow.ciner.com.tr/showtv/showtv.m3u8"],"https://upload.wikimedia.org/wikipedia/commons/f/f1/Show_TV_logo.svg","https://www.showtv.com.tr/"),
    ("startv","Star TV","Ulusal",["https://dogus-live.daioncdn.net/startv/startv.m3u8","https://live.startv.com.tr/startv/startv.m3u8"],"https://upload.wikimedia.org/wikipedia/commons/e/e5/Star_TV_logo_2012.svg","https://www.startv.com.tr/"),
    ("tv8","TV8","Ulusal",["https://tv8-live.daioncdn.net/tv8/tv8.m3u8","https://mn-nl.mncdn.com/tv8/tv8/playlist.m3u8"],"https://upload.wikimedia.org/wikipedia/commons/e/ea/TV8_logo.svg","https://www.tv8.com.tr/"),
    ("tv85","TV8.5","Ulusal",["https://tv8-live.daioncdn.net/tv8bucuk/tv8bucuk.m3u8","https://mn-nl.mncdn.com/tv8bucuk/tv8bucuk/playlist.m3u8"],"","https://www.tv8.com.tr/"),
    ("nowtv","NOW","Ulusal",["https://uycyycheck.akamaized.net/live/disk1/nowtv/hls_fta/nowtv.m3u8","https://nowtv-live.daioncdn.net/nowtv/nowtv.m3u8"],"","https://www.nowtv.com.tr/"),
    ("kanal7","Kanal 7","Ulusal",["https://kanal7-live.daioncdn.net/kanal7/kanal7.m3u8","https://kanal7.blutv.com/blutv_kanal7_live/live.m3u8"],"","https://www.kanal7.com/"),
    ("beyaztv","Beyaz TV","Ulusal",["https://beyaztv-live.daioncdn.net/beyaztv/beyaztv.m3u8","https://beyaztv.blutv.com/blutv_beyaztv_live/live.m3u8"],"","https://www.beyaztv.com.tr/"),
    ("teve2","Teve2","Ulusal",["https://demiroren-live.daioncdn.net/teve2/teve2.m3u8","https://live.duhnet.tv/S2/HLS_LIVE/teve2np/playlist.m3u8"],"https://upload.wikimedia.org/wikipedia/commons/2/2c/Teve2_logo.svg","https://www.teve2.com.tr/"),
    ("tv360","360","Ulusal",["https://turkmedya-live.ercdn.net/tv360/tv360.m3u8","https://mn-nl.mncdn.com/360/360/playlist.m3u8"],"","https://www.tv360.com.tr/"),
    ("a2","A2","Ulusal",["https://trkvz-live.ercdn.net/a2tv/a2tv.m3u8","https://yayin.turkuvazradyolar.com/a2tv/a2tv.m3u8"],"","https://www.atv.com.tr/"),
    ("diyanettv","Diyanet TV","Ulusal",["https://eustr73.mediatriple.net/videoonlylive/mtkgeuihrlfwlive/broadcast_5c9e17b0c82da.smil/playlist.m3u8","https://diyanettv-live.ercdn.net/diyanettv/diyanettv.m3u8"],"","https://www.diyanet.tv/"),
    ("semerkandtv","Semerkand TV","Ulusal",["https://semerkand-live.ercdn.net/semerkand/semerkand.m3u8"],"","https://www.semerkand.tv/"),
    ("lalegultv","Lalegul TV","Ulusal",["https://lalegul-live.ercdn.net/lalegul/lalegul.m3u8"],"",""),
    ("kanalb","Kanal B","Ulusal",["https://kanalb-live.ercdn.net/kanalb/kanalb.m3u8"],"",""),
    ("showmax","Show Max","Ulusal",["https://ciner-live.daioncdn.net/showmax/showmax.m3u8"],"","https://www.showtv.com.tr/"),
    ("eurod","Euro D","Ulusal",["https://demiroren-live.daioncdn.net/eurod/eurod.m3u8"],"","https://www.kanald.com.tr/"),
    ("eurostar","Euro Star","Ulusal",["https://dogus-live.daioncdn.net/eurostar/eurostar.m3u8"],"","https://www.startv.com.tr/"),
    ("atvavrupa","ATV Avrupa","Ulusal",["https://trkvz-live.ercdn.net/atvavrupa/atvavrupa.m3u8"],"","https://www.atv.com.tr/"),
    ("trthaber","TRT Haber","Haber",["https://tv-trthaber.medya.trt.com.tr/master.m3u8"],"https://upload.wikimedia.org/wikipedia/commons/1/1e/TRT_Haber_logo_%282020%29.svg","https://www.trthaber.com/"),
    ("cnnturk","CNN Turk","Haber",["https://demiroren-live.daioncdn.net/cnnturk/cnnturk.m3u8","https://live.duhnet.tv/S2/HLS_LIVE/cnnturknp/playlist.m3u8"],"https://upload.wikimedia.org/wikipedia/commons/d/dd/CNN_Turk_logo.svg","https://www.cnnturk.com/"),
    ("ntv","NTV","Haber",["https://dogus-live.daioncdn.net/ntv/ntv.m3u8","https://mn-nl.mncdn.com/ntv/ntv/playlist.m3u8"],"https://upload.wikimedia.org/wikipedia/commons/b/b5/NTV_logo.svg","https://www.ntv.com.tr/"),
    ("haberturk","Haberturk","Haber",["https://ciner-live.daioncdn.net/haberturktv/haberturktv.m3u8","https://rmnxow.ciner.com.tr/haberturktv/haberturktv.m3u8"],"https://upload.wikimedia.org/wikipedia/commons/e/e1/Haberturk_TV_logo.svg","https://www.haberturk.com/"),
    ("ahaber","A Haber","Haber",["https://trkvz-live.ercdn.net/ahaberhd/ahaberhd.m3u8","https://yayin.turkuvazradyolar.com/ahaber/ahaber.m3u8"],"","https://www.ahaber.com.tr/"),
    ("sozcutv","Sozcu TV","Haber",["https://szctv-live.ercdn.net/szctv/szctv.m3u8","https://sozcutv-live.daioncdn.net/sozcutv/sozcutv.m3u8"],"","https://www.sozcu.com.tr/"),
    ("halktv","Halk TV","Haber",["https://halktv-live.daioncdn.net/halktv/halktv.m3u8","https://mn-nl.mncdn.com/halktv/halktv/playlist.m3u8"],"https://upload.wikimedia.org/wikipedia/commons/9/96/Halk_TV_logo.svg","https://halktv.com.tr/"),
    ("tele1","Tele1","Haber",["https://tele1-live.ercdn.net/tele1/tele1.m3u8","https://mn-nl.mncdn.com/tele1/tele1/playlist.m3u8"],"","https://tele1.com.tr/"),
    ("krttv","KRT TV","Haber",["https://krt-live.ercdn.net/krttv/krttv.m3u8","https://mn-nl.mncdn.com/krttv/krttv/playlist.m3u8"],"","https://www.krttv.com.tr/"),
    ("haberglobal","Haber Global","Haber",["https://haberglobal-live.daioncdn.net/haberglobal/haberglobal.m3u8","https://tv.haberglobal.com.tr/live/haberglobal.m3u8"],"","https://haberglobal.com.tr/"),
    ("tv100","TV100","Haber",["https://tv100-live.daioncdn.net/tv100/tv100.m3u8","https://mn-nl.mncdn.com/tv100/tv100/playlist.m3u8"],"","https://www.tv100.com/"),
    ("bloomberght","Bloomberg HT","Haber",["https://ciner-live.daioncdn.net/bloomberght/bloomberght.m3u8"],"","https://www.bloomberght.com/"),
    ("ekoturk","Ekoturk","Haber",["https://ekoturk-live.ercdn.net/ekoturk/ekoturk.m3u8"],"","https://www.ekoturk.com/"),
    ("apara","A Para","Haber",["https://trkvz-live.ercdn.net/aparahd/aparahd.m3u8","https://yayin.turkuvazradyolar.com/apara/apara.m3u8"],"","https://www.apara.com.tr/"),
    ("ulusalkanal","Ulusal Kanal","Haber",["https://ulusalkanal-live.ercdn.net/ulusalkanal/ulusalkanal.m3u8","https://mn-nl.mncdn.com/ulusalkanal/ulusalkanal/playlist.m3u8"],"","https://www.ulusal.com.tr/"),
    ("benguturk","Benguturk","Haber",["https://benguturk-live.ercdn.net/benguturk/benguturk.m3u8","https://mn-nl.mncdn.com/benguturk/benguturk/playlist.m3u8"],"",""),
    ("tvnet","TVNET","Haber",["https://tvnet-live.ercdn.net/tvnet/tvnet.m3u8"],"","https://www.tvnet.com.tr/"),
    ("liderhaber","Lider Haber","Haber",["https://liderhaber-live.ercdn.net/liderhaber/liderhaber.m3u8"],"",""),
    ("ulketv","Ulke TV","Haber",["https://ulketv-live.daioncdn.net/ulketv/ulketv.m3u8","https://ulketv.blutv.com/blutv_ulketv_live/live.m3u8"],"","https://www.ulketv.com.tr/"),
    ("kanal24","Kanal 24","Haber",["https://turkmedya-live.ercdn.net/tv24/tv24.m3u8","https://mn-nl.mncdn.com/tv24/tv24/playlist.m3u8"],"","https://www.yirmidort.tv/"),
    ("tgrthaber","TGRT Haber","Haber",["https://tgrt-live.ercdn.net/tgrthaber/tgrthaber.m3u8"],"","https://www.tgrthaber.com.tr/"),
    ("flashhaber","Flash Haber","Haber",["https://flashhaber-live.ercdn.net/flashhaber/flashhaber.m3u8"],"",""),
    ("trtworld","TRT World","Haber",["https://tv-trtworld.medya.trt.com.tr/master.m3u8"],"","https://www.trtworld.com/"),
    ("akittv","Akit TV","Haber",["https://akittv-live.ercdn.net/akittv/akittv.m3u8"],"",""),
    ("tgrteu","TGRT EU","Haber",["https://tgrt-live.ercdn.net/tgrteu/tgrteu.m3u8"],"",""),
    ("trtspor","TRT Spor","Spor",["https://tv-trtspor1.medya.trt.com.tr/master.m3u8"],"https://upload.wikimedia.org/wikipedia/commons/e/e1/TRT_Spor_logo_%282020%29.svg","https://www.trtspor.com.tr/"),
    ("trtsporyildiz","TRT Spor Yildiz","Spor",["https://tv-trtspor2.medya.trt.com.tr/master.m3u8"],"","https://www.trtspor.com.tr/"),
    ("aspor","A Spor","Spor",["https://trkvz-live.ercdn.net/asporhd/asporhd.m3u8","https://yayin.turkuvazradyolar.com/aspor/aspor.m3u8"],"","https://www.aspor.com.tr/"),
    ("fbtv","FB TV","Spor",["https://fbtv-live.ercdn.net/fbtv/fbtv.m3u8","https://mn-nl.mncdn.com/fbtv/fbtv/playlist.m3u8"],"","https://www.fenerbahce.org/"),
    ("gstv","GS TV","Spor",["https://gstv-live.ercdn.net/gstv/gstv.m3u8","https://mn-nl.mncdn.com/gstv/gstv/playlist.m3u8"],"","https://www.galatasaray.org/"),
    ("bjktv","BJK TV","Spor",["https://bjktv-live.ercdn.net/bjktv/bjktv.m3u8","https://mn-nl.mncdn.com/bjktv/bjktv/playlist.m3u8"],"","https://bjk.com.tr/"),
    ("sportstv","Sports TV","Spor",["https://live.sportstv.com.tr/hls/low/sportstv.m3u8","https://sportstv-live.ercdn.net/sportstv/sportstv.m3u8"],"","https://www.sportstv.com.tr/"),
    ("tjktv","TJK TV","Spor",["https://tjktv-live.tjk.org/tjktv.m3u8"],"","https://www.tjk.org/"),
    ("htspor","HT Spor","Spor",["https://ciner-live.daioncdn.net/htspor/htspor.m3u8"],"","https://www.haberturk.com/"),
    ("beinsportshaber","beIN Sports Haber","Spor",["https://beinsportshaber-live.daioncdn.net/beinsportshaber/beinsportshaber.m3u8"],"","https://beinsports.com.tr/"),
    ("tlc","TLC","Belgesel",["https://dogus-live.daioncdn.net/tlc/tlc.m3u8","https://mn-nl.mncdn.com/tlc/tlc/playlist.m3u8"],"https://upload.wikimedia.org/wikipedia/commons/7/74/TLC_Logo.svg","https://www.tlctv.com.tr/"),
    ("dmax","DMAX","Belgesel",["https://dogus-live.daioncdn.net/dmax/dmax.m3u8","https://mn-nl.mncdn.com/dmax/dmax/playlist.m3u8"],"https://upload.wikimedia.org/wikipedia/commons/6/63/DMAX_Logo_2016.svg","https://www.dmax.com.tr/"),
    ("trtbelgesel","TRT Belgesel","Belgesel",["https://tv-trtbelgesel.medya.trt.com.tr/master.m3u8"],"https://upload.wikimedia.org/wikipedia/commons/8/87/TRT_Belgesel_logo_%282019%29.svg","https://www.trtbelgesel.com.tr/"),
    ("yabantv","Yaban TV","Belgesel",["https://yabantv-live.daioncdn.net/yabantv/yabantv.m3u8","https://mn-nl.mncdn.com/yabantv/yabantv/playlist.m3u8"],"","https://www.yabantv.com/"),
    ("ciftcitv","Ciftci TV","Belgesel",["https://ciftcitv-live.ercdn.net/ciftcitv/ciftcitv.m3u8","https://mn-nl.mncdn.com/ciftcitv/ciftcitv/playlist.m3u8"],"",""),
    ("tarimtv","Tarim TV","Belgesel",["https://yayin.tarimtv.gov.tr/live/tarimtv/playlist.m3u8","https://tarimtv-live.ercdn.net/tarimtv/tarimtv.m3u8"],"","https://www.tarimtv.gov.tr/"),
    ("tgrtbelgesel","TGRT Belgesel","Belgesel",["https://tgrt-live.ercdn.net/tgrtbelgesel/tgrtbelgesel.m3u8"],"",""),
    ("berekettv","Bereket TV","Belgesel",["https://berekettv-live.ercdn.net/berekettv/berekettv.m3u8"],"",""),
    ("agrotv","Agro TV","Belgesel",["https://agrotv-live.ercdn.net/agrotv/agrotv.m3u8"],"",""),
    ("trtcocuk","TRT Cocuk","Cocuk",["https://tv-trtcocuk.medya.trt.com.tr/master.m3u8"],"https://upload.wikimedia.org/wikipedia/commons/3/38/TRT_%C3%87ocuk_logo_%282021%29.svg","https://www.trtcocuk.net.tr/"),
    ("minikago","MinikaGO","Cocuk",["https://trkvz-live.ercdn.net/minikago/minikago.m3u8"],"","https://www.minikago.com.tr/"),
    ("minikacocuk","MinikaCocuk","Cocuk",["https://trkvz-live.ercdn.net/minikacocuk/minikacocuk.m3u8"],"","https://www.minikacocuk.com.tr/"),
    ("cartoonnetwork","Cartoon Network","Cocuk",["https://demiroren-live.daioncdn.net/cartoonnetwork/cartoonnetwork.m3u8","https://live.duhnet.tv/S2/HLS_LIVE/cartoonnetworknp/playlist.m3u8"],"https://upload.wikimedia.org/wikipedia/commons/8/80/Cartoon_Network_2010_logo.svg","https://www.cartoonnetwork.com.tr/"),
    ("trteba","TRT EBA","Cocuk",["https://tv-trteba.medya.trt.com.tr/master.m3u8"],"","https://www.trtizle.com/"),
    ("kralpop","Kral Pop","Muzik",["https://dogus-live.daioncdn.net/kralpoptv/kralpoptv.m3u8","https://mn-nl.mncdn.com/kralpoptv/kralpoptv/playlist.m3u8"],"","https://www.kralmuzik.com.tr/"),
    ("kraltv","Kral TV","Muzik",["https://dogus-live.daioncdn.net/kraltv/kraltv.m3u8","https://mn-nl.mncdn.com/kraltv/kraltv/playlist.m3u8"],"","https://www.kralmuzik.com.tr/"),
    ("powerturk","PowerTurk TV","Muzik",["https://livetv.powerapp.com.tr/powerturkTV/powerturkhd.smil/playlist.m3u8"],"","https://www.powerapp.com.tr/"),
    ("powertv","Power TV","Muzik",["https://livetv.powerapp.com.tr/powerTV/powerhd.smil/playlist.m3u8"],"","https://www.powerapp.com.tr/"),
    ("number1turk","Number1 Turk","Muzik",["https://b01c02nl.mediatriple.net/videoonlylive/mtkgeuihrlfwlive/broadcast_5c9e189b79346.smil/playlist.m3u8"],"","https://www.numberone.com.tr/"),
    ("nr1tv","NR1 TV","Muzik",["https://b01c02nl.mediatriple.net/videoonlylive/mtkgeuihrlfwlive/broadcast_5c9e186787918.smil/playlist.m3u8"],"","https://www.numberone.com.tr/"),
    ("dreamturk","Dream Turk","Muzik",["https://demiroren-live.daioncdn.net/dreamturk/dreamturk.m3u8"],"","https://www.dreamturk.com.tr/"),
    ("trtmuzik","TRT Muzik","Muzik",["https://tv-trtmuzik.medya.trt.com.tr/master.m3u8"],"https://upload.wikimedia.org/wikipedia/commons/1/13/TRT_M%C3%BCzik_logo_%282021%29.svg","https://www.trtmuzik.net.tr/"),
    ("tatlisestv","Tatlises TV","Muzik",["https://tatlisestv-live.ercdn.net/tatlisestv/tatlisestv.m3u8"],"",""),
    ("olaytv","Olay TV","Yerel",["https://olaytv-live.ercdn.net/olaytv/olaytv.m3u8"],"",""),
    ("bursaastv","Bursa AS TV","Yerel",["https://astv-live.ercdn.net/astv/astv.m3u8"],"",""),
    ("kocaelitv","Kocaeli TV","Yerel",["https://kocaelitv-live.ercdn.net/kocaelitv/kocaelitv.m3u8"],"",""),
    ("konyatv","Konya TV","Yerel",["https://kontv-live.ercdn.net/kontv/kontv.m3u8"],"",""),
    ("caytv","Cay TV","Yerel",["https://caytv-live.ercdn.net/caytv/caytv.m3u8"],"",""),
    ("mavikaradeniz","Mavi Karadeniz TV","Yerel",["https://mavikaradeniz-live.ercdn.net/mavikaradeniz/mavikaradeniz.m3u8"],"",""),
    ("kanalv","Kanal V","Yerel",["https://kanalv-live.ercdn.net/kanalv/kanalv.m3u8"],"",""),
]

FILES = {
    ".gitignore": ".venv/\nvenv/\n__pycache__/\n*.py[cod]\nbuild/\ndist/\n*.spec\n*.log\n.vscode/\n.idea/\n",
    "LICENSE": "MIT License\n\nCopyright (c) 2025 SefaCast-TV\nPermission is hereby granted, free of charge, to any person obtaining a copy of this software, to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software.\nTHE SOFTWARE IS PROVIDED 'AS IS', WITHOUT WARRANTY OF ANY KIND.\n",
    "requirements.txt": "pywebview>=5.0\npychromecast>=13.0.0\n",
    "README.md": "# SefaCast-TV v1.0 Final Release\n\nWindows masaustu icin SSL/Referer bypass proxy, Web Audio DSP ekolayzer (Dolby/Stadyum/Gece), YouTube tarzi DVR sarma cubugu ve Arcelik, Beko, Grundig, Vestel, Regal, Samsung, LG, Philips, Sony, Android TV destekli evrensel TV yansitma uygulamasi.\n\n```powershell\npython kur.py\n.\\.venv\\Scripts\\python.exe main.py\n.\\.venv\\Scripts\\python.exe build_release.py\n```\n",
    "build_release.py": r'''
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
'''[1:],

    "installer.py": r'''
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
'''[1:],

    "main.py": r'''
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
'''[1:],

    "web/remote.html": r'''
<!DOCTYPE html>
<html lang="tr"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>SefaCast-TV Uzaktan Alici</title>
<style>*{box-sizing:border-box;margin:0;padding:0}html,body{width:100%;height:100%;background:#0B0E14;color:#F1F5F9;font-family:"Segoe UI",Arial,sans-serif;overflow:hidden}#video{width:100%;height:100%;object-fit:contain;background:#000;display:block}#join{position:fixed;inset:0;display:grid;place-items:center;padding:20px;background:#0B0E14;z-index:10}.card{width:min(400px,100%);background:#151A23;border:1px solid #263042;border-radius:16px;padding:24px;text-align:center}h1{font-size:21px;margin-bottom:8px}p{color:#94A3B8;font-size:14px;margin-bottom:16px}input{width:100%;background:#0B0E14;border:1px solid #263042;border-radius:10px;padding:12px;color:#fff;font-size:20px;text-align:center;letter-spacing:4px;text-transform:uppercase;margin-bottom:12px;outline:none}button{width:100%;background:#38BDF8;color:#06222E;border:0;border-radius:10px;padding:12px;font-size:15px;font-weight:700;cursor:pointer}#status{margin-top:12px;font-size:13px;color:#2DD4BF}</style></head>
<body><video id="video" autoplay playsinline controls></video>
<div id="join"><div class="card"><h1>SefaCast-TV Uzaktan Alici</h1><p>Bilgisayardaki 6 haneli Oda Kodunu girin.</p><input id="code" maxlength="6" placeholder="XXXXXX"><button onclick="connectRoom()">Odaya Baglan</button><div id="status"></div></div></div>
<script src="https://cdn.jsdelivr.net/npm/hls.js@1/dist/hls.min.js"></script><script>
const v=document.getElementById("video"),j=document.getElementById("join"),st=document.getElementById("status");let hls=null,es=null,cs="";
function playU(u){if(!u||u===cs)return;cs=u;j.style.display="none";if(hls){hls.destroy();hls=null}if(window.Hls&&Hls.isSupported()){hls=new Hls({enableWorker:true,lowLatencyMode:true,maxBufferLength:25,fragLoadingMaxRetry:8});hls.on(Hls.Events.MANIFEST_PARSED,()=>v.play().catch(()=>{}));hls.loadSource(u);hls.attachMedia(v)}else{v.src=u;v.play().catch(()=>{})}}
function stopP(){cs="";if(hls){hls.destroy();hls=null}v.pause();v.removeAttribute("src");v.load();j.style.display="grid";st.textContent="Yayin bilgisayardan sonlandirildi."}
function connectRoom(){const c=document.getElementById("code").value.trim().toUpperCase();if(!c)return;st.textContent="Baglaniliyor...";if(es)es.close();es=new EventSource("https://ntfy.sh/sefacast_tv_"+c+"/sse?since=2m");es.onopen=()=>{st.textContent="Oda baglandi. Yayin bekleniyor..."};es.onmessage=(e)=>{try{const m=JSON.parse(JSON.parse(e.data).message);if(m.action==="play")playU(m.streamUrl);else if(m.action==="pause")v.pause();else if(m.action==="resume")v.play().catch(()=>{});else if(m.action==="stop")stopP()}catch(x){}}}
const q=new URLSearchParams(location.search).get("room");if(q){document.getElementById("code").value=q;connectRoom()}
</script></body></html>
'''[1:],

    "web/index.html": r'''
<!DOCTYPE html>
<html lang="tr">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>SefaCast-TV</title><link rel="stylesheet" href="style.css"></head>
<body>
<svg class="hidden" aria-hidden="true">
  <symbol id="i-x" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M18 6L6 18M6 6l12 12"/></symbol>
  <symbol id="i-gear" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.86 1 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></symbol>
  <symbol id="i-cast" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M2 16.1A5 5 0 0 1 5.9 20M2 12.05A9 9 0 0 1 9.95 20M2 8V6a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-6"/><line x1="2" y1="20" x2="2.01" y2="20"/></symbol>
  <symbol id="i-edit" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></symbol>
  <symbol id="i-back" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M19 12H5M12 19l-7-7 7-7"/></symbol>
  <symbol id="i-plus" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><path d="M12 5v14M5 12h14"/></symbol>
  <symbol id="i-globe" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M3.6 9h16.8M3.6 15h16.8M12 3a14.5 14.5 0 0 1 0 18M12 3a14.5 14.5 0 0 0 0 18"/></symbol>
  <symbol id="i-pin" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 17v5M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z"/></symbol>
  <symbol id="i-mini" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="18" height="18" rx="2"/><rect x="12" y="12" width="7" height="7" rx="1" fill="currentColor"/></symbol>
  <symbol id="i-full" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M8 3H5a2 2 0 0 0-2 2v3m18 0V5a2 2 0 0 0-2-2h-3m0 18h3a2 2 0 0 0 2-2v-3M3 16v3a2 2 0 0 0 2 2h3"/></symbol>
  <symbol id="i-tv" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="4" width="20" height="14" rx="2"/><path d="M8 21h8M12 18v3"/></symbol>
</svg>
<div id="app">
  <header class="topbar">
    <div class="brand"><span class="dot"></span>SefaCast<b>-TV</b></div>
    <div id="homeCastBanner" class="home-cast hidden"><span class="hc-dot"></span><span id="homeCastText">TV'de Oynatiliyor</span><button id="btnHomeRemote" class="hc-btn">Kumanda</button><button id="btnHomeCastStop" class="hc-stop">TV Baglantisini Kes</button></div>
    <div class="search"><input id="search" type="text" placeholder="Kanal ara... (Ctrl+F)" autocomplete="off" spellcheck="false"><button id="btnClear" class="clear hidden"><svg width="15" height="15"><use href="#i-x"/></svg></button></div>
    <button id="btnTopSync" class="btn-top"><svg width="15" height="15"><use href="#i-globe"/></svg><span>Guncel Turksat Listesini Cek</span></button>
    <button id="btnAddChannel" class="btn-top-accent"><svg width="15" height="15"><use href="#i-plus"/></svg><span>Kanal Ekle</span></button>
    <button id="btnSettings" class="btn-top"><svg width="15" height="15"><use href="#i-gear"/></svg><span>Ayarlar</span></button>
  </header>

  <main id="home">
    <section id="quick"></section>
    <div class="tabs-bar"><nav id="tabs" class="tabs"></nav><div class="tabs-tools"><button id="btnOnlyAlive" class="chip-toggle">Sadece Calisan Kanallar</button><div id="probeBanner" class="probe-pill hidden">Kanallar taraniyor...</div></div></div>
    <section id="grid" class="grid"></section>
  </main>

  <div id="dim"></div>

  <section id="player" class="hidden">
    <video id="video" playsinline></video>
    <div class="p-top">
      <button id="btnBack" class="ctl-btn"><svg width="15" height="15"><use href="#i-back"/></svg><span>Geri</span></button>
      <div class="p-title hide-mini"><span id="pName"></span><span id="pBadge" class="badge">BAGLANIYOR</span></div>
      <div class="spacer"></div>
      <select id="dspSelect" class="sleep-sel hide-mini" title="Ses Modu / Ekolayzer"><option value="std">Ses: Standart</option><option value="dolby">Ses: Dolby Sinema</option><option value="stadium">Ses: Stadyum Spor</option><option value="night">Ses: Gece Modu</option></select>
      <select id="sleepSelect" class="sleep-sel hide-mini"><option value="0">Uyku: Kapali</option><option value="15">Uyku: 15 dk</option><option value="30">Uyku: 30 dk</option><option value="60">Uyku: 60 dk</option></select>
      <span id="sleepLeft" class="sleep-left hidden hide-mini"></span>
      <button id="btnPEdit" class="ctl-btn hide-mini"><svg width="14" height="14"><use href="#i-edit"/></svg><span>Duzenle</span></button>
      <button id="btnPStar" class="icon-btn hide-mini" title="Favori"></button>
      <button id="btnPSettings" class="ctl-btn hide-mini"><svg width="14" height="14"><use href="#i-gear"/></svg><span>Ayarlar</span></button>
    </div>

    <div id="spinner" class="spinner hidden"></div>
    <div id="errBox" class="err hidden">
      <div class="err-ico"><svg viewBox="0 0 24 24" width="38" height="38" fill="none" stroke="#38BDF8" stroke-width="2"><path d="M5 12.55a11 11 0 0 1 14.08 0M1.42 9a16 16 0 0 1 21.16 0M8.53 16.11a6 6 0 0 1 6.95 0M12 20h.01"/></svg></div>
      <h3>Yayin Baglantisi Bekleniyor</h3><p id="errMsg"></p><p class="muted">Yayin otomatik olarak yeniden denenmeye devam ediyor.</p>
      <button id="btnRetry" class="btn">Simdi yeniden dene</button>
    </div>

    <div id="castBar" class="cast-bar hidden">
      <div class="cast-status"><span class="cast-pulse"><svg width="22" height="22"><use href="#i-tv"/></svg></span><div><div class="cast-title">TV'de Oynatiliyor: <b id="castDevName"></b> (PC Sesi Kapali)</div><div class="cast-sub" id="castChSub"></div></div></div>
      <div class="cast-controls">
        <button id="btnCastPrev" class="cast-btn">Onceki</button><button id="btnCastPause" class="cast-btn primary">Duraklat</button><button id="btnCastNext" class="cast-btn">Sonraki</button>
        <div class="cast-vol"><button id="btnCastMute" class="icon-btn"></button><button id="btnCastVolDown" class="icon-btn txt">-</button><input id="castVol" type="range" min="0" max="100" value="50"><span id="castVolPct" class="muted">50%</span><button id="btnCastVolUp" class="icon-btn txt">+</button></div>
        <button id="btnCastStop" class="cast-btn stop">TV Baglantisini Tamamen Kes</button>
      </div>
    </div>

    <button id="btnLive" class="live-btn hidden"><span class="live-dot"></span><span>Canli Yayina Don</span></button>
    <div id="osd" class="osd"></div>

    <div class="p-bottom-wrap">
      <div class="timeline-row hide-mini">
        <span id="seekTime" class="seek-time"><span class="live-dot"></span>CANLI</span>
        <div class="seek-wrap"><div id="seekTip" class="seek-tip hidden">00:00</div><input id="seekBar" type="range" min="0" max="1000" value="1000"></div>
        <button id="btnSeekLiveBadge" class="seek-live-badge"><span class="live-dot"></span>CANLI</button>
      </div>
      <div class="p-bottom">
        <button id="btnPlayPause" class="icon-btn"></button><button id="btnMute" class="icon-btn"></button><input id="vol" type="range" min="0" max="100" value="80">
        <button id="btnBack30" class="icon-btn txt hide-mini">-30s</button><button id="btnBack15" class="icon-btn txt hide-mini">-15s</button><button id="btnFwd15" class="icon-btn txt hide-mini">+15s</button>
        <div class="spacer"></div><select id="quality" class="hide-mini"></select>
        <button id="btnQuickCast" class="ctl-btn quick-cast hidden hide-mini"><svg width="14" height="14"><use href="#i-cast"/></svg><span id="quickCastLbl">Son TV</span></button>
        <button id="btnCast" class="ctl-btn accent hide-mini"><svg width="14" height="14"><use href="#i-cast"/></svg><span>TV'ye Yansit</span></button>
        <button id="btnTop" class="icon-btn hide-mini" title="Her zaman ustte"><svg width="15" height="15"><use href="#i-pin"/></svg></button>
        <button id="btnMini" class="ctl-btn"><svg width="14" height="14"><use href="#i-mini"/></svg><span>Mini Mod</span></button>
        <button id="btnFull" class="icon-btn hide-mini" title="Tam ekran"><svg width="15" height="15"><use href="#i-full"/></svg></button>
      </div>
    </div>
  </section>

  <div id="castModal" class="modal hidden">
    <div class="modal-card modal-wide">
      <div class="modal-head">
        <h2>Evrensel TV Yansitma (5 Katmanli Kesif)</h2>
        <div class="modal-head-actions"><button id="btnBrandHelp" class="btn-chip">TV Marka Yardimi</button><button id="btnNetStatus" class="btn-chip">Ag Durumu</button><button id="btnCastClose" class="icon-btn"><svg width="17" height="17"><use href="#i-x"/></svg></button></div>
      </div>
      <div id="brandHelpBox" class="net-box hidden"><b>Marka Bazli Hizli Baglanti Rehberi:</b><ul class="help-list"><li><b>Arcelik / Beko / Grundig:</b> <i>Kaynaklar</i> veya <i>Ayarlar &gt; Ag &gt; DLNA / Mirashare</i> acin.</li><li><b>Vestel / Regal / Sunny / Onvo:</b> <i>Ayarlar &gt; Ag &gt; Medya Paylasimi / DLNA</i> acin.</li><li><b>Samsung (Tizen):</b> TV ekraninda <i>Izin Ver</i> onayini verin.</li><li><b>LG (webOS):</b> <i>LG Connect Apps</i> acin ve PIN/Onay sekmesinden eslestirin.</li><li><b>Android TV / Google TV / TCL / Xiaomi / Philips / Sony:</b> Otomatik <i>Chromecast</i> olarak cikar.</li></ul></div>
      <div id="netBox" class="net-box hidden"></div>
      <div class="cast-tabs">
        <button class="ctab active" data-ctab="saved">Kayitli Cihazlarim</button><button class="ctab" data-ctab="auto">Yakindan: 5 Katmanli Tara</button><button class="ctab" data-ctab="pair">PIN / Onay</button><button class="ctab" data-ctab="manual">Manuel IP</button><button class="ctab" data-ctab="browser">Yerel TV (/tv)</button><button class="ctab" data-ctab="remote">Uzaktan Oda Kodu</button>
      </div>
      <div id="paneSaved" class="cast-pane"><div id="savedTvList" class="dev-list"></div><div class="pane-actions"><button id="btnRefreshSaved" class="btn-ghost">Durumlari Yenile</button><button id="btnGoScan" class="btn">Agda Yeni TV Ara</button></div></div>
      <div id="paneAuto" class="cast-pane hidden"><div id="castScanning" class="scan-bar hidden"><span class="mini-spin"></span><span>mDNS, 3-burst SSDP/DIAL, Alt Ag Portlari ve ARP MAC taraniyor...</span></div><div id="castDevices" class="dev-list"></div><div class="pane-actions"><button id="btnRescan" class="btn-ghost">Tekrar Tara</button></div></div>
      <div id="panePair" class="cast-pane hidden"><p class="muted" style="margin-bottom:.7rem">Samsung (Tizen) veya LG (webOS) TV IP adresini girin.</p><div class="manual-ip" style="margin-bottom:.6rem"><input id="pairIp" type="text" placeholder="192.168.1.45"></div><div class="pane-actions" style="margin-bottom:.8rem"><button id="btnPairPrompt" class="btn">Ekran Onayi ile Eslestir</button><button id="btnPairPinMode" class="btn-ghost">PIN Kodu ile Eslestir</button></div><div id="pinBox" class="pin-box hidden"><label class="f-row"><span>TV Ekranindaki PIN</span><div class="manual-ip"><input id="pairPinInput" type="text" maxlength="8"><button id="btnPairPinSubmit" class="btn">Dogrula</button></div></label></div><div id="pairMsg" class="muted"></div></div>
      <div id="paneManual" class="cast-pane hidden"><p class="muted" style="margin-bottom:.7rem">TV yerel IP adresini girin.</p><div class="manual-ip"><input id="manualIp" type="text" placeholder="192.168.1.45 veya 192.168.1.45:8009"><button id="btnManualConnect" class="btn">Baglan ve Yansit</button></div></div>
      <div id="paneBrowser" class="cast-pane hidden"><p class="muted" style="margin-bottom:.7rem">Ayni Wi-Fi'daki TV tarayicisindan acin:</p><div class="browser-grid"><div id="qrBox" class="qr-box"></div><div class="browser-info"><div class="muted">Yerel TV Adresi:</div><div id="tvWebUrl" class="url-pill">http://...</div><div class="pane-actions" style="margin-top:.6rem"><button id="btnCopyTvUrl" class="btn-ghost">Kopyala</button><button id="btnStartBrowserCast" class="btn">Yayini Baslat</button></div></div></div></div>
      <div id="paneRemote" class="cast-pane hidden"><p class="muted" style="margin-bottom:.7rem">Farkli agdaki aliciya 6 haneli Oda Kodunu girin:</p><div class="browser-grid"><div id="remoteQrBox" class="qr-box"></div><div class="browser-info"><div class="muted">Oda Kodu:</div><div class="room-row"><div id="roomCodeDisplay" class="room-code">------</div><button id="btnNewRoomCode" class="btn-ghost">Yeni Kod</button></div><div class="muted" style="margin-top:.5rem">Alici Adresi:</div><div id="remoteWebUrl" class="url-pill">http://...</div><div class="pane-actions" style="margin-top:.6rem"><button id="btnCopyRemoteCode" class="btn-ghost">Kodu Kopyala</button><button id="btnStartRemoteCast" class="btn">Uzaktan Yayini Baslat</button></div></div></div></div>
    </div>
  </div>

  <div id="channelModal" class="modal hidden">
    <div class="modal-card">
      <div class="modal-head"><h2 id="chModalTitle">Yeni Kanal / M3U8 Ekle</h2><button id="btnChClose" class="icon-btn"><svg width="17" height="17"><use href="#i-x"/></svg></button></div>
      <form id="chForm" class="ch-form">
        <input type="hidden" id="chId"><label class="f-row"><span>Kanal Adi</span><input type="text" id="chName" required></label>
        <label class="f-row"><span>Kategori</span><select id="chCat"><option value="Ulusal">Ulusal</option><option value="Haber">Haber</option><option value="Spor">Spor</option><option value="Belgesel">Belgesel</option><option value="Cocuk">Cocuk</option><option value="Muzik">Muzik</option><option value="Yerel">Yerel</option></select></label>
        <label class="f-row"><span>M3U8 Yayin Adresleri <small>(Her satira 1 link)</small></span><textarea id="chUrls" rows="4" required spellcheck="false"></textarea></label>
        <div class="f-grid"><label class="f-row"><span>Logo URL</span><input type="text" id="chLogo" spellcheck="false"></label><label class="f-row"><span>Referer</span><input type="text" id="chRef" spellcheck="false"></label></div>
        <div class="f-actions"><button type="button" id="btnChDelete" class="btn-danger hidden">Sil / Varsayilana Dondur</button><div class="spacer"></div><button type="button" id="btnChCancel" class="btn-ghost">Iptal</button><button type="submit" class="btn">Kaydet</button></div>
      </form>
    </div>
  </div>

  <aside id="settings" class="hidden">
    <div class="s-head"><h2>Ayarlar</h2><button id="btnSClose" class="icon-btn"><svg width="17" height="17"><use href="#i-x"/></svg></button></div>
    <h3>Performans ve donanim</h3>
    <label class="row"><span>Dusuk sistem performans modu<small>Hafif animasyonlar ve dusuk RAM</small></span><span class="switch"><input type="checkbox" id="setLow"><i></i></span></label>
    <label class="row"><span>Donanim hizlandirma (GPU)<small>Yeniden baslatmada gecerli</small></span><span class="switch"><input type="checkbox" id="setHw"><i></i></span></label>
    <label class="row col"><span>Tampon bellegi (DVR): <b id="bufVal"></b> sn</span><input type="range" id="setBuffer" min="15" max="180" step="5"></label>
    <h3>Baslangic ve gorunum</h3>
    <label class="row"><span>Acilista son kanali baslat</span><span class="switch"><input type="checkbox" id="setAuto"><i></i></span></label>
    <label class="row col"><span>Arayuz olcegi: <b id="scaleVal"></b>%</span><input type="range" id="setScale" min="80" max="130" step="5"></label>
    <label class="row col"><span>Tema parlakligi: <b id="brightVal"></b>%</span><input type="range" id="setBright" min="50" max="100" step="5"></label>
    <h3>Kanal baglantilari</h3>
    <label class="row"><span>Sadece calisan kanallari goster<small id="deadInfo">Otomatik dogrulanir</small></span><span class="switch"><input type="checkbox" id="setHide"><i></i></span></label>
    <div style="display:flex;flex-direction:column;gap:.5rem;margin-top:.35rem"><button id="btnTest" class="btn">Baglantilari simdi test et</button><button id="btnSyncIptv" class="btn-ghost">Guncel Turksat Listesini Cek (iptv-org TR)</button></div>
    <p id="testInfo" class="muted" style="margin-top:.4rem"></p>
    <h3>Kaynak yonetimi</h3>
    <label class="row col"><span>channels.json adresi</span><input type="text" id="setUrl" placeholder="https://raw.githubusercontent.com/.../channels.json" spellcheck="false"></label>
    <label class="row"><span>Acilista sessizce guncelle</span><span class="switch"><input type="checkbox" id="setUpd"><i></i></span></label>
    <button id="btnUpdate" class="btn">Kanal listesini guncelle</button>
    <h3>Kisayollar</h3>
    <ul class="keys"><li><kbd>Yukari</kbd>/<kbd>Asagi</kbd> Kanal | <kbd>Sol</kbd>/<kbd>Sag</kbd> 15 sn sar</li><li><kbd>F</kbd> Tam ekran | <kbd>M</kbd> Sessiz | <kbd>Bosluk</kbd> Duraklat</li><li><kbd>Esc</kbd> Geri | <kbd>Ctrl+F</kbd> Ara</li></ul>
  </aside>
  <div id="toast"></div><div id="notice"></div>
</div>
<script src="hls.min.js"></script><script src="app.js"></script>
</body></html>
'''[1:],

    "web/style.css": r'''
@charset "UTF-8";
:root{--bg:#0B0E14;--card:#151A23;--card2:#1B2230;--line:#263042;--text:#F1F5F9;--muted:#94A3B8;--accent:#38BDF8;--accent2:#2DD4BF;--danger:#F87171;--live:#EF4444}
*{box-sizing:border-box;margin:0;padding:0}html{font-size:16px}
html,body{height:100%;background:var(--bg);color:var(--text);font-family:"Segoe UI",system-ui,sans-serif;overflow:hidden;user-select:none;-webkit-user-select:none}
button,input,select,textarea{font:inherit;color:inherit}button{cursor:pointer;border:0;background:none}.hidden{display:none!important}.spacer{flex:1}.muted{color:var(--muted);font-size:.85rem}
.low-spec *{transition:none!important;backdrop-filter:none!important}:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
::-webkit-scrollbar{width:.6rem;height:.6rem}::-webkit-scrollbar-thumb{background:var(--line);border-radius:1rem}::-webkit-scrollbar-track{background:transparent}
#app{height:100%;position:relative}.topbar{height:3.6rem;display:flex;align-items:center;gap:.65rem;padding:0 1.2rem;border-bottom:1px solid var(--line);background:#0E131B}
.brand{font-size:1.15rem;font-weight:700;display:flex;align-items:center;gap:.55rem;white-space:nowrap}.brand b{color:var(--accent)}
.dot{width:.7rem;height:.7rem;border-radius:50%;background:var(--accent2);box-shadow:0 0 .8rem var(--accent2)}
.home-cast{display:flex;align-items:center;gap:.55rem;background:#0F2928;border:1px solid var(--accent2);padding:.3rem .65rem;border-radius:2rem;font-size:.82rem}.hc-dot{width:.55rem;height:.55rem;border-radius:50%;background:var(--accent2)}.hc-btn{color:var(--accent2);font-weight:600;padding:.15rem .45rem}.hc-stop{color:#FCA5A5;font-weight:600;padding:.15rem .45rem}
.search{position:relative;flex:1;max-width:22rem;margin-left:auto}#search{width:100%;background:var(--card);border:1px solid var(--line);border-radius:.7rem;padding:.45rem 2.1rem .45rem .85rem;outline:none;user-select:text;-webkit-user-select:text}#search:focus{border-color:var(--accent)}
.clear{position:absolute;right:.35rem;top:50%;transform:translateY(-50%);width:1.7rem;height:1.7rem;border-radius:50%;color:var(--muted);display:grid;place-items:center}.clear:hover{background:var(--line);color:var(--text)}
.btn-top,.btn-top-accent{display:inline-flex;align-items:center;gap:.38rem;font-size:.83rem;font-weight:600;padding:.45rem .82rem;border-radius:.65rem;white-space:nowrap}.btn-top{background:var(--card2);border:1px solid var(--line);color:var(--text)}.btn-top:hover{border-color:var(--accent);color:var(--accent)}.btn-top-accent{background:var(--accent);color:#06222E;border:1px solid var(--accent)}
.icon-btn{min-width:2.25rem;height:2.25rem;border-radius:.6rem;display:grid;place-items:center;color:var(--text)}.icon-btn.txt{font-size:.82rem;font-weight:700;padding:0 .45rem}.icon-btn:hover{background:var(--card2)}.icon-btn.on{color:var(--accent2);background:var(--card2)}
.ctl-btn{display:inline-flex;align-items:center;gap:.38rem;height:2.25rem;padding:0 .72rem;border-radius:.6rem;font-size:.84rem;font-weight:600;background:#151C28d9;border:1px solid #ffffff26;color:#F8FAFC;white-space:nowrap}.ctl-btn:hover{border-color:var(--accent);background:#1E293B}.ctl-btn.accent{background:var(--accent);color:#06222E;border-color:var(--accent)}.ctl-btn.quick-cast{background:#0F2928;border-color:var(--accent2);color:var(--accent2)}.ctl-btn.on{background:var(--accent2);color:#04201C;border-color:var(--accent2)}
#home{height:calc(100% - 3.6rem);overflow-y:auto;padding:1.2rem 1.5rem 2rem}#quick h1{font-size:1.08rem;font-weight:600;margin-bottom:.85rem}.qrow{margin-bottom:1.1rem}.qrow h2{font-size:.88rem;font-weight:500;color:var(--muted);margin-bottom:.5rem}.qlist{display:flex;gap:.75rem;overflow-x:auto;padding-bottom:.4rem}.qlist .card{min-width:20.5rem;flex:0 0 auto}.hint{color:var(--muted);font-size:.85rem}
.tabs-bar{display:flex;align-items:center;justify-content:space-between;gap:.75rem;flex-wrap:wrap;margin:1rem 0}.tabs{display:flex;gap:.45rem;flex-wrap:wrap}.tab{padding:.42rem .9rem;border-radius:2rem;background:var(--card);border:1px solid var(--line);color:var(--muted);font-size:.88rem;display:flex;align-items:center;gap:.4rem}.tab i{font-style:normal;font-size:.74rem;background:var(--line);color:var(--text);border-radius:1rem;padding:.05rem .45rem}.tab.active{background:var(--accent);border-color:var(--accent);color:#06222E;font-weight:600}.tab.active i{background:#06222E33;color:#06222E}
.tabs-tools{display:flex;align-items:center;gap:.55rem}.chip-toggle{font-size:.8rem;font-weight:600;padding:.35rem .8rem;border-radius:2rem;background:var(--card);border:1px solid var(--line);color:var(--muted)}.chip-toggle.on{background:#0F2928;border-color:var(--accent2);color:var(--accent2)}.probe-pill{font-size:.8rem;color:var(--accent);background:var(--card2);border:1px solid var(--line);padding:.3rem .75rem;border-radius:2rem}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(20.5rem,1fr));gap:.75rem}.empty{color:var(--muted);padding:2rem 0;grid-column:1/-1}
.card{background:var(--card);border:1px solid var(--line);border-radius:.9rem;padding:.72rem .82rem;display:flex;align-items:center;gap:.72rem;cursor:pointer;transition:border-color .15s,background .15s}.card:hover,.card:focus-visible{border-color:var(--accent);background:var(--card2)}.card.is-dead{opacity:.56}
.logo{width:2.85rem;height:2.85rem;border-radius:.7rem;flex:0 0 auto;display:grid;place-items:center;overflow:hidden;background:#fff}.logo img{width:100%;height:100%;object-fit:contain;padding:.2rem}.logo svg{width:100%;height:100%;display:block}.logo.badge-only{background:none}
.meta{flex:1;min-width:0}.name{font-weight:700;font-size:.95rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-bottom:.2rem}.meta-sub{display:flex;align-items:center;gap:.45rem;font-size:.75rem;color:var(--muted)}.cat-tag{background:var(--bg);border:1px solid var(--line);padding:.05rem .45rem;border-radius:.4rem}
.live-pill{display:inline-flex;align-items:center;gap:.3rem;font-weight:700;font-size:.7rem;padding:.06rem .45rem;border-radius:1rem;background:#22C55E1F;color:#4ADE80}.live-pill .ldot{width:.4rem;height:.4rem;border-radius:50%;background:currentColor}.live-pill.dead{background:#F871711F;color:#FCA5A5}.live-pill.checking{background:#38BDF81F;color:#7DD3FC}
.card-actions{display:flex;align-items:center;gap:.18rem;flex:0 0 auto}.act-btn{width:1.95rem;height:1.95rem;border-radius:.5rem;display:grid;place-items:center;color:var(--muted);background:#0B0E1466;border:1px solid transparent}.act-btn:hover{background:var(--bg);border-color:var(--line);color:var(--text)}.act-btn.play:hover{color:var(--accent);border-color:var(--accent)}.act-btn.cast:hover{color:var(--accent2);border-color:var(--accent2)}.act-btn.star.on,.act-btn.star:hover{color:#FBBF24}.act-btn.edit:hover{color:var(--accent)}
#dim{position:fixed;inset:0;background:#000;opacity:0;pointer-events:none;z-index:10}#player{position:fixed;inset:0;background:#000;z-index:20}#video{width:100%;height:100%;object-fit:contain;background:#000;display:block}
.p-top,.p-bottom-wrap{position:absolute;left:0;right:0;transition:opacity .3s ease;z-index:3}.p-top{top:0;display:flex;align-items:center;gap:.5rem;padding:.85rem 1.1rem;background:linear-gradient(#000d,#0000)}.p-bottom-wrap{bottom:0;padding:1.1rem 1.1rem .8rem;background:linear-gradient(#0000,#000e 45%,#000f)}.p-bottom{display:flex;align-items:center;gap:.45rem;margin-top:.45rem;flex-wrap:wrap}
.idle .p-top,.idle .p-bottom-wrap,.idle .live-btn{opacity:0;pointer-events:none}.idle{cursor:none}#player.casting .p-top,#player.casting .p-bottom-wrap{opacity:1;pointer-events:auto}#player.casting{cursor:default}
.timeline-row{display:flex;align-items:center;gap:.75rem;padding:0 .1rem}.seek-time{display:inline-flex;align-items:center;gap:.35rem;font-size:.78rem;font-weight:700;min-width:4.8rem;color:var(--accent2);font-variant-numeric:tabular-nums}.seek-wrap{position:relative;flex:1;display:flex;align-items:center}.seek-tip{position:absolute;bottom:1.25rem;transform:translateX(-50%);background:#0B0E14ee;border:1px solid var(--line);color:#fff;font-size:.74rem;font-weight:700;padding:.18rem .45rem;border-radius:.35rem;pointer-events:none;white-space:nowrap}
#seekBar{width:100%;-webkit-appearance:none;appearance:none;height:6px;border-radius:99px;background:linear-gradient(90deg,var(--live) var(--pct,100%),#ffffff33 var(--pct,100%));outline:none;cursor:pointer}#seekBar:hover{height:8px}#seekBar::-webkit-slider-thumb{-webkit-appearance:none;appearance:none;width:14px;height:14px;border-radius:50%;background:#fff;border:2px solid var(--live);cursor:pointer}#seekBar:disabled{opacity:.45;cursor:default}
.seek-live-badge{display:inline-flex;align-items:center;gap:.35rem;font-size:.73rem;font-weight:700;color:#FCA5A5;padding:.15rem .45rem;border-radius:.4rem}.live-dot{width:8px;height:8px;border-radius:50%;background:#EF4444;display:inline-block;box-shadow:0 0 6px #EF4444}
.p-title{display:flex;align-items:center;gap:.7rem;font-size:1.08rem;font-weight:600}.badge{font-size:.74rem;font-weight:700;padding:.2rem .6rem;border-radius:2rem;background:#ffffff22;color:var(--muted)}.badge.live{background:#EF444433;color:#FCA5A5}.badge.behind{background:#FB714033;color:#FDBA74}.badge.cast{background:#2DD4BF33;color:var(--accent2)}
.sleep-sel{background:#0B0E14cc;border:1px solid var(--line);border-radius:.5rem;padding:.32rem .5rem;font-size:.82rem;outline:none}.sleep-left{font-size:.8rem;color:var(--accent2);font-weight:700}
.live-btn{position:absolute;right:1.25rem;bottom:6.2rem;z-index:4;display:inline-flex;align-items:center;gap:.45rem;background:linear-gradient(135deg,#EF4444,#F97316);color:#fff;font-weight:700;font-size:.86rem;padding:.55rem 1.1rem;border-radius:2rem;box-shadow:0 .35rem 1.2rem #000a;border:1px solid #ffffff33;transition:opacity .3s ease}.live-btn .live-dot{background:#fff;box-shadow:none}
#vol{width:6.2rem;accent-color:var(--accent)}#quality{background:#0B0E14cc;border:1px solid var(--line);border-radius:.5rem;padding:.32rem .5rem;outline:none;font-size:.84rem}#quality option,.sleep-sel option{background:var(--card)}
.spinner{position:absolute;top:50%;left:50%;width:3rem;height:3rem;margin:-1.5rem 0 0 -1.5rem;border:.2rem solid #ffffff2a;border-top-color:var(--accent);border-radius:50%;animation:spin .9s linear infinite;z-index:1}@keyframes spin{to{transform:rotate(360deg)}}
.err{position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);background:var(--card);border:1px solid var(--line);border-radius:1rem;padding:1.5rem 2rem;text-align:center;max-width:90%;z-index:4}.err-ico{margin-bottom:.35rem;display:grid;place-items:center}.err h3{margin:.4rem 0}.err p{margin-bottom:.4rem}
.btn{background:var(--accent);color:#06222E;font-weight:600;padding:.55rem 1.1rem;border-radius:.6rem}.btn:disabled{filter:grayscale(.8);cursor:default}.btn-ghost{background:var(--card2);border:1px solid var(--line);color:var(--text);font-weight:500;padding:.5rem .95rem;border-radius:.6rem}.btn-danger{background:#F8717122;border:1px solid var(--danger);color:#FCA5A5;font-weight:600;padding:.5rem .95rem;border-radius:.6rem}.btn-chip{background:var(--card2);border:1px solid var(--line);color:var(--accent2);font-size:.82rem;font-weight:600;padding:.35rem .7rem;border-radius:2rem}
.cast-bar{position:absolute;left:50%;bottom:6.2rem;transform:translateX(-50%);width:min(48rem,94%);background:#151A23eb;border:1px solid var(--accent2);border-radius:1rem;padding:.9rem 1.15rem;z-index:5;box-shadow:0 .8rem 2.5rem #000c;backdrop-filter:blur(8px)}.cast-status{display:flex;align-items:center;gap:.8rem;margin-bottom:.75rem}.cast-pulse{width:2.5rem;height:2.5rem;border-radius:.7rem;background:#2DD4BF22;display:grid;place-items:center;border:1px solid #2DD4BF55}.cast-title{font-size:.96rem}.cast-title b{color:var(--accent2)}.cast-sub{color:var(--muted);font-size:.82rem;margin-top:.1rem}.cast-controls{display:flex;flex-wrap:wrap;align-items:center;gap:.5rem}.cast-btn{background:var(--card2);border:1px solid var(--line);color:var(--text);padding:.45rem .8rem;border-radius:.55rem;font-weight:600;font-size:.84rem}.cast-btn.primary{background:var(--accent);color:#06222E;border-color:var(--accent)}.cast-btn.stop{background:#F8717122;border-color:var(--danger);color:#FCA5A5;margin-left:auto}.cast-vol{display:flex;align-items:center;gap:.25rem;background:var(--bg);border:1px solid var(--line);border-radius:.55rem;padding:.1rem .45rem}.cast-vol input[type=range]{width:5.5rem;accent-color:var(--accent2)}
.modal{position:fixed;inset:0;background:#000b;backdrop-filter:blur(4px);display:grid;place-items:center;z-index:35;padding:1rem}.modal-card{width:min(34rem,100%);max-height:92vh;overflow-y:auto;background:var(--card);border:1px solid var(--line);border-radius:1.1rem;padding:1.25rem}.modal-card.modal-wide{width:min(46rem,100%)}.modal-head{display:flex;align-items:center;justify-content:space-between;gap:.75rem;margin-bottom:.9rem}.modal-head h2{font-size:1.15rem}.modal-head-actions{display:flex;align-items:center;gap:.45rem}
.net-box{background:var(--bg);border:1px solid var(--line);border-radius:.75rem;padding:.85rem;margin-bottom:1rem;font-size:.84rem;line-height:1.55}.net-box code{display:block;background:#0007;border:1px solid var(--line);border-radius:.45rem;padding:.4rem .6rem;margin-top:.4rem;font-family:Consolas,monospace;font-size:.78rem;user-select:all;-webkit-user-select:all;word-break:break-all;color:var(--accent)}.help-list{margin:.4rem 0 0 1.1rem;color:var(--muted)}
.cast-tabs{display:flex;gap:.4rem;flex-wrap:wrap;margin-bottom:1rem;border-bottom:1px solid var(--line);padding-bottom:.75rem}.ctab{padding:.42rem .75rem;border-radius:.6rem;background:var(--bg);border:1px solid var(--line);color:var(--muted);font-size:.81rem;font-weight:600}.ctab.active{background:var(--accent);color:#06222E;border-color:var(--accent)}.cast-pane{min-height:10rem}.pane-actions{display:flex;gap:.5rem;flex-wrap:wrap;align-items:center}
.scan-bar{display:flex;align-items:center;gap:.75rem;background:var(--card2);border:1px solid var(--line);border-radius:.75rem;padding:.75rem 1rem;margin-bottom:.9rem;font-size:.9rem}.mini-spin{width:1.2rem;height:1.2rem;border:.16rem solid #ffffff2a;border-top-color:var(--accent);border-radius:50%;animation:spin .8s linear infinite;flex:0 0 auto}
.dev-list{display:flex;flex-direction:column;gap:.55rem;margin-bottom:.9rem;max-height:15rem;overflow-y:auto}.dev-row{display:flex;align-items:center;gap:.4rem}.dev-item{flex:1;display:flex;align-items:center;gap:.85rem;background:var(--bg);border:1px solid var(--line);border-radius:.8rem;padding:.7rem .95rem;text-align:left}.dev-item:hover{border-color:var(--accent2);background:var(--card2)}.dev-ico{width:2.4rem;height:2.4rem;border-radius:.6rem;background:var(--card2);display:grid;place-items:center;color:var(--accent)}.dev-meta{flex:1;min-width:0}.dev-name{font-weight:600;display:flex;align-items:center;gap:.45rem}.status-dot{width:.55rem;height:.55rem;border-radius:50%;background:#64748B;display:inline-block}.status-dot.on{background:#22C55E;box-shadow:0 0 6px #22C55E}.status-dot.off{background:#EF4444}.dev-sub{font-size:.8rem;color:var(--muted)}.dev-tag{font-size:.75rem;font-weight:600;padding:.2rem .55rem;border-radius:1rem;background:var(--card2);color:var(--accent)}.dev-tag.dlna{color:var(--accent2)}
.manual-ip{display:flex;gap:.5rem}.manual-ip input{flex:1;background:var(--bg);border:1px solid var(--line);border-radius:.6rem;padding:.5rem .75rem;outline:none;user-select:text;-webkit-user-select:text}.pin-box{background:var(--bg);border:1px solid var(--accent2);border-radius:.75rem;padding:.85rem;margin-bottom:.75rem}
.browser-grid{display:flex;gap:1.1rem;align-items:center;flex-wrap:wrap;background:var(--bg);border:1px solid var(--line);border-radius:.9rem;padding:1rem}.qr-box{width:9.5rem;height:9.5rem;border-radius:.6rem;overflow:hidden;background:#fff;flex:0 0 auto;display:grid;place-items:center}.qr-box svg{width:100%;height:100%;display:block}.browser-info{flex:1;min-width:14rem}.url-pill{background:var(--card2);border:1px solid var(--line);border-radius:.55rem;padding:.55rem .8rem;margin-top:.35rem;font-family:Consolas,monospace;font-size:.88rem;color:var(--accent);user-select:all;-webkit-user-select:all;word-break:break-all}.room-row{display:flex;align-items:center;gap:.65rem;margin-top:.35rem}.room-code{background:var(--card2);border:1px solid var(--accent2);color:var(--accent2);font-family:Consolas,monospace;font-size:1.45rem;font-weight:800;letter-spacing:.2rem;padding:.35rem .9rem;border-radius:.6rem;user-select:all;-webkit-user-select:all}
.ch-form{display:flex;flex-direction:column;gap:.85rem}.f-row{display:flex;flex-direction:column;gap:.35rem;font-size:.9rem}.f-row small{color:var(--muted);font-size:.78rem}.f-row input,.f-row select,.f-row textarea{background:var(--bg);border:1px solid var(--line);border-radius:.6rem;padding:.55rem .75rem;outline:none;user-select:text;-webkit-user-select:text}.f-grid{display:grid;grid-template-columns:1fr 1fr;gap:.75rem}.f-actions{display:flex;align-items:center;gap:.5rem;margin-top:.3rem}
.osd{position:absolute;top:4.5rem;right:1.5rem;background:#000b;padding:.5rem 1rem;border-radius:.6rem;font-weight:600;opacity:0;transition:opacity .25s;pointer-events:none;z-index:2}.osd.show{opacity:1}
.mini .hide-mini{display:none!important}.mini .p-top,.mini .p-bottom-wrap{padding:.45rem .6rem}.mini #vol{width:5rem}.mini .live-btn{bottom:3.6rem;right:.6rem;padding:.35rem .8rem;font-size:.8rem}.mini #video{cursor:move}
#settings{position:fixed;top:0;right:0;bottom:0;width:min(25rem,100%);background:var(--card);border-left:1px solid var(--line);z-index:30;overflow-y:auto;padding:1.25rem}.s-head{display:flex;align-items:center;justify-content:space-between;margin-bottom:.5rem}#settings h3{font-size:.85rem;color:var(--accent);font-weight:600;margin:1.3rem 0 .55rem}.row{display:flex;align-items:center;justify-content:space-between;gap:1rem;padding:.5rem 0}.row.col{flex-direction:column;align-items:stretch;gap:.45rem}.row small{display:block;color:var(--muted);font-size:.78rem;margin-top:.15rem}.row input[type=range]{accent-color:var(--accent);width:100%}#setUrl{background:var(--bg);border:1px solid var(--line);border-radius:.5rem;padding:.5rem .7rem;outline:none;user-select:text;-webkit-user-select:text}
.switch{position:relative;width:2.6rem;height:1.5rem;flex:0 0 auto}.switch input{opacity:0;width:100%;height:100%;position:absolute;inset:0;margin:0;cursor:pointer;z-index:1}.switch i{position:absolute;inset:0;background:var(--line);border-radius:1rem}.switch i::after{content:"";position:absolute;top:.2rem;left:.2rem;width:1.1rem;height:1.1rem;border-radius:50%;background:var(--text);transition:transform .15s}.switch input:checked+i{background:var(--accent2)}.switch input:checked+i::after{transform:translateX(1.1rem);background:#04201C}
.keys{list-style:none;color:var(--muted);font-size:.88rem;line-height:2}kbd{background:var(--bg);border:1px solid var(--line);border-radius:.35rem;padding:.05rem .45rem;color:var(--text);font-family:inherit;font-size:.82rem}
#toast{position:fixed;left:50%;bottom:1.5rem;transform:translate(-50%,1rem);background:var(--card2);border:1px solid var(--line);padding:.6rem 1.1rem;border-radius:.7rem;opacity:0;pointer-events:none;transition:all .2s;z-index:40;max-width:90%;text-align:center}#toast.show{opacity:1;transform:translate(-50%,0)}
#notice{position:fixed;right:1.25rem;bottom:1.25rem;background:var(--card2);border:1px solid var(--accent2);border-left-width:.3rem;padding:.7rem 1.1rem;border-radius:.7rem;opacity:0;transform:translateY(.8rem);pointer-events:none;transition:all .25s;z-index:41;max-width:20rem}#notice.show{opacity:1;transform:none}
@media (prefers-reduced-motion:reduce){*{transition:none!important;animation-duration:.01ms!important}}
'''[1:],

    "web/app.js": r'''
(() => {
'use strict';
const $ = (s) => document.querySelector(s);
const video = $('#video');
const CATS = ['Tumu', 'Favoriler', 'Ulusal', 'Haber', 'Spor', 'Belgesel', 'Cocuk', 'Muzik', 'Yerel'];
const CAT_COLORS = {'Ulusal':{bg1:'#0C2D48',bg2:'#075985',fg:'#7DD3FC'},'Haber':{bg1:'#45121B',bg2:'#7F1D1D',fg:'#FCA5A5'},'Spor':{bg1:'#063B2C',bg2:'#065F46',fg:'#6EE7B7'},'Belgesel':{bg1:'#422B06',bg2:'#78350F',fg:'#FCD34D'},'Cocuk':{bg1:'#2E1065',bg2:'#581C87',fg:'#D8B4FE'},'Muzik':{bg1:'#500724',bg2:'#831843',fg:'#F9A8D4'},'Yerel':{bg1:'#1E293B',bg2:'#334155',fg:'#CBD5E1'}};
const DEFAULTS = { autoplayLast: false, uiScale: 100, brightness: 100, hwAccel: true, lowSpecMode: false, buffer: 25, channelsUrl: '', volume: 80, muted: false, hideDead: true, autoUpdate: true, lastTvId: '', roomCode: '', dspMode: 'std' };
const SVG = {
  play: '<svg viewBox="0 0 24 24" width="15" height="15" fill="currentColor"><polygon points="6,4 20,12 6,20"/></svg>',
  pause: '<svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor"><rect x="6" y="4" width="4" height="16"/><rect x="14" y="4" width="4" height="16"/></svg>',
  cast: '<svg width="15" height="15"><use href="#i-cast"/></svg>',
  starOn: '<svg viewBox="0 0 24 24" width="15" height="15" fill="currentColor" stroke="currentColor" stroke-width="1.5"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>',
  starOff: '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>',
  edit: '<svg width="14" height="14"><use href="#i-edit"/></svg>',
  trash: '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6m5 0V4a1 1 0 0 1 1-1h2a1 1 0 0 1 1 1v2"/></svg>',
  volOn: '<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07M19.07 4.93a10 10 0 0 1 0 14.14"/></svg>',
  volOff: '<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><line x1="23" y1="9" x2="17" y2="15"/><line x1="17" y1="9" x2="23" y2="15"/></svg>',
  tv: '<svg width="18" height="18"><use href="#i-tv"/></svg>',
};

let api = null, booted = false, proxy = { port: 0, token: '' };
let channels = [], byId = {}, savedTvs = [];
let state = { favorites: [], recent: [], lastChannel: null, dead: [], lastTest: 0, order: {}, settings: { ...DEFAULTS } };
let tab = 'Tumu', query = '', current = null, hls = null, recoverCount = 0, netRecoverCount = 0;
let urlIdx = 0, cycleFails = 0, playedOnUrl = false, isScrubbing = false, sleepEnd = 0, tSleep = null, tCastVol = null;
let isFull = false, isMini = false, isPinned = false, testing = false, updating = false, drag = null;
let castState = { active: false, device: null, paused: false, volume: 50, muted: false };
let tReco = null, tWatch = null, tStall = null, tUi = null, tSave = null;
let audioCtx = null, dsp = null;
const failedLogos = new Set();

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const norm = (s) => String(s).replace(/\u0130|\u0131/g, 'i').replace(/\u015e|\u015f/g, 's').replace(/\u011e|\u011f/g, 'g').replace(/\u00dc|\u00fc/g, 'u').replace(/\u00d6|\u00f6/g, 'o').replace(/\u00c7|\u00e7/g, 'c').toLowerCase();
const mono = (n) => { const w = String(n).replace(/[^a-zA-Z0-9 ]/g, '').split(' ').filter(Boolean); return (w.length > 1 ? w[0][0] + w[1][0] : n.slice(0, 2)).toUpperCase(); };
const isFav = (id) => state.favorites.includes(id), isDeadId = (id) => state.dead.includes(id);
const hideDeadActive = () => state.settings.hideDead && channels.some((c) => !isDeadId(c.id));
const isHidden = (id) => hideDeadActive() && isDeadId(id);
const fmt = (sec) => { sec = Math.max(0, Math.round(sec)); return String(Math.floor(sec / 60)).padStart(2, '0') + ':' + String(sec % 60).padStart(2, '0'); };
const proxied = (u, r, o) => `http://127.0.0.1:${proxy.port}/proxy?k=${proxy.token}&url=${encodeURIComponent(u)}&r=${encodeURIComponent(r || '')}&o=${encodeURIComponent(o || '')}`;

function save() { clearTimeout(tSave); tSave = setTimeout(() => { if (api) api.save_state(state).catch(() => {}); }, 300); }
function flash(el, msg, ms, t) { el.textContent = msg; el.classList.add('show'); clearTimeout(t.t); t.t = setTimeout(() => el.classList.remove('show'), ms); }
const T = { toast: {}, osd: {}, notice: {} }, toast = (m) => flash($('#toast'), m, 3200, T.toast), osd = (m) => flash($('#osd'), m, 2200, T.osd), notice = (m) => flash($('#notice'), m, 4500, T.notice);

/* Web Audio API DSP Ekolayzer (Dolby Sinema / Stadyum / Gece Modu) */
function initDSP() {
  if (dsp) return;
  try {
    const AC = window.AudioContext || window.webkitAudioContext; if (!AC) return;
    audioCtx = new AC();
    const src = audioCtx.createMediaElementSource(video);
    const low = audioCtx.createBiquadFilter(); low.type = 'lowshelf'; low.frequency.value = 110;
    const mid = audioCtx.createBiquadFilter(); mid.type = 'peaking'; mid.frequency.value = 2200; mid.Q.value = 1.1;
    const high = audioCtx.createBiquadFilter(); high.type = 'highshelf'; high.frequency.value = 7500;
    const comp = audioCtx.createDynamicsCompressor();
    src.connect(low); low.connect(mid); mid.connect(high); high.connect(comp); comp.connect(audioCtx.destination);
    dsp = { low, mid, high, comp };
  } catch (e) { dsp = null; }
}
function applyDSP(mode) {
  state.settings.dspMode = mode; $('#dspSelect').value = mode;
  if (mode !== 'std') initDSP();
  if (audioCtx && audioCtx.state === 'suspended') audioCtx.resume().catch(() => {});
  if (!dsp) return;
  const presets = {
    std:     { l: 0, m: 0, h: 0, th: -6, r: 1.5, k: 10 },
    dolby:   { l: 5.5, m: 3.5, h: 3, th: -18, r: 3, k: 14 },
    stadium: { l: 3, m: 5, h: 4, th: -14, r: 2.5, k: 12 },
    night:   { l: -2, m: 4, h: 1, th: -32, r: 8, k: 20 },
  };
  const p = presets[mode] || presets.std;
  dsp.low.gain.value = p.l; dsp.mid.gain.value = p.m; dsp.high.gain.value = p.h;
  dsp.comp.threshold.value = p.th; dsp.comp.ratio.value = p.r; dsp.comp.knee.value = p.k;
}

function setChannels(list) {
  channels = list.map((c) => { const sv = state.order[c.id]; const ok = sv && sv.length === c.urls.length && sv.every((u) => c.urls.includes(u)); return { ...c, urls: ok ? sv : c.urls }; });
  byId = Object.fromEntries(channels.map((c) => [c.id, c]));
}
function badgeSVG(c) {
  const pal = CAT_COLORS[c.category] || { bg1: '#1E293B', bg2: '#334155', fg: '#93C5FD' }, t = mono(c.name), gid = 'g_' + c.id.replace(/[^a-zA-Z0-9_]/g, '');
  return `<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg"><defs><linearGradient id="${gid}" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="${pal.bg2}"/><stop offset="100%" stop-color="${pal.bg1}"/></linearGradient></defs><rect width="64" height="64" rx="14" fill="url(#${gid})"/><rect x="1.5" y="1.5" width="61" height="61" rx="12.5" fill="none" stroke="${pal.fg}" stroke-opacity="0.28" stroke-width="1.5"/><text x="32" y="40" text-anchor="middle" font-family="Segoe UI,Arial,sans-serif" font-weight="700" font-size="${t.length > 2 ? 20 : 25}" fill="${pal.fg}">${esc(t)}</text></svg>`;
}
function swapToBadge(img) { const id = img.dataset && img.dataset.id; if (!id) return; failedLogos.add(id); const ch = byId[id]; if (ch && img.parentElement) { img.parentElement.classList.add('badge-only'); img.parentElement.innerHTML = badgeSVG(ch); } }
function logoHTML(c) { return (c.logo && !failedLogos.has(c.id)) ? `<div class="logo"><img src="${esc(c.logo)}" alt="" loading="lazy" referrerpolicy="no-referrer" data-id="${esc(c.id)}"></div>` : `<div class="logo badge-only">${badgeSVG(c)}</div>`; }
document.addEventListener('error', (e) => { if (e.target && e.target.tagName === 'IMG' && e.target.dataset && e.target.dataset.id) swapToBadge(e.target); }, true);
document.addEventListener('load', (e) => { if (e.target && e.target.tagName === 'IMG' && e.target.dataset && e.target.dataset.id && e.target.naturalWidth < 4) swapToBadge(e.target); }, true);

function cardHTML(c) {
  const fav = isFav(c.id), dead = isDeadId(c.id), pillCls = testing ? 'checking' : (dead ? 'dead' : ''), pillText = testing ? 'KONTROL' : (dead ? 'CEVRIMDISI' : 'CANLI');
  return `<div class="card ${dead ? 'is-dead' : ''}" tabindex="0" data-id="${esc(c.id)}">${logoHTML(c)}
    <div class="meta"><div class="name">${esc(c.name)}</div><div class="meta-sub"><span class="cat-tag">${esc(c.category)}</span><span class="live-pill ${pillCls}"><i class="ldot"></i>${pillText}</span></div></div>
    <div class="card-actions"><button class="act-btn play" data-play="${esc(c.id)}" title="Izle">${SVG.play}</button><button class="act-btn cast" data-cast="${esc(c.id)}" title="TV'ye Yansit">${SVG.cast}</button><button class="act-btn star ${fav ? 'on' : ''}" data-star="${esc(c.id)}" title="${fav ? 'Favoriden cikar' : 'Favoriye ekle'}">${fav ? SVG.starOn : SVG.starOff}</button><button class="act-btn edit" data-edit="${esc(c.id)}" title="Duzenle">${SVG.edit}</button></div></div>`;
}

const shown = () => channels.filter((c) => !isHidden(c.id));
function visible() {
  const q = norm(query.trim());
  return shown().filter((c) => (tab !== 'Favoriler' || isFav(c.id)) && (tab === 'Tumu' || tab === 'Favoriler' || c.category === tab) && (!q || norm(c.name).includes(q) || norm(c.category).includes(q))).sort((a, b) => Number(isDeadId(a.id)) - Number(isDeadId(b.id)));
}
function countFor(cat) { const l = shown(); return cat === 'Tumu' ? l.length : (cat === 'Favoriler' ? l.filter((c) => isFav(c.id)).length : l.filter((c) => c.category === cat).length); }
function renderTabs() { $('#tabs').innerHTML = CATS.map((c) => `<button class="tab ${c === tab ? 'active' : ''}" data-tab="${c}">${c}<i>${countFor(c)}</i></button>`).join(''); }
function renderQuick() {
  const box = $('#quick'); if (query.trim() || tab !== 'Tumu') { box.innerHTML = ''; return; }
  const ok = (id) => byId[id] && !isHidden(id), rec = state.recent.filter(ok).map((id) => byId[id]).slice(0, 8), favs = state.favorites.filter(ok).map((id) => byId[id]), pop = shown().filter((c) => ['trt1', 'trthaber', 'atv', 'kanald', 'startv', 'ntv', 'halktv', 'aspor', 'trtspor'].includes(c.id));
  const row = (t, l, e) => `<div class="qrow"><h2>${t}</h2>` + (l.length ? `<div class="qlist">${l.map(cardHTML).join('')}</div>` : `<div class="hint">${e}</div>`) + '</div>';
  let h = '<h1>Hizli baslatma</h1>'; if (rec.length) h += row('Son izlenenler', rec, ''); h += row('Favoriler', favs, 'Henuz favori yok.'); if (pop.length) h += row('Populer yayinlar', pop, ''); box.innerHTML = h;
}
function renderGrid() { const l = visible(); $('#grid').innerHTML = l.length ? l.map(cardHTML).join('') : `<div class="empty">${(!query.trim() && tab === 'Favoriler') ? 'Henuz favori kanal yok.' : 'Gosterilecek kanal bulunamadi.'}</div>`; }
function syncQuickCastBtn() {
  const btn = $('#btnQuickCast'), lbl = $('#quickCastLbl'), lastTv = savedTvs.find((d) => d.id === state.settings.lastTvId) || savedTvs[0];
  if (lastTv && !castState.active) { btn.classList.remove('hidden'); lbl.textContent = `Son TV: ${lastTv.name}`; btn.onclick = () => current && castChannelToDevice(lastTv, current); } else btn.classList.add('hidden');
}
function syncHomeCastBanner() {
  const b = $('#homeCastBanner');
  if (castState.active && castState.device) { b.classList.remove('hidden'); $('#homeCastText').textContent = `${castState.device.name}: ${current ? current.name : ''}`; } else b.classList.add('hidden');
}
function renderAll() { renderTabs(); renderQuick(); renderGrid(); updateDeadInfo(); syncQuickCastBtn(); syncHomeCastBanner(); $('#btnOnlyAlive').classList.toggle('on', !!state.settings.hideDead); }
function setQuery(v) { query = v; $('#search').value = v; $('#btnClear').classList.toggle('hidden', !v); renderQuick(); renderGrid(); }
function toggleFav(id) { const i = state.favorites.indexOf(id); if (i >= 0) state.favorites.splice(i, 1); else state.favorites.push(id); save(); renderAll(); syncPlayerStar(); toast(i >= 0 ? 'Favorilerden cikarildi' : 'Favorilere eklendi'); }

function setBadge(text, cls) { const b = $('#pBadge'); b.textContent = text; b.classList.toggle('live', cls === 'live'); b.classList.toggle('behind', cls === 'behind'); b.classList.toggle('cast', cls === 'cast'); }
const errHidden = () => $('#errBox').classList.contains('hidden');
function setBuffering(on) { $('#spinner').classList.toggle('hidden', !(on && errHidden())); }
function syncPlayerStar() { if (!current) return; const b = $('#btnPStar'), f = isFav(current.id); b.innerHTML = f ? SVG.starOn : SVG.starOff; b.classList.toggle('on', f); }
function syncPlayPauseBtn() { $('#btnPlayPause').innerHTML = video.paused ? SVG.play : SVG.pause; }
function liveEdge() { if (hls && hls.liveSyncPosition) return hls.liveSyncPosition; const s = video.seekable; return s.length ? s.end(s.length - 1) : 0; }
function behindSec() { const s = video.seekable; return s.length ? Math.max(0, liveEdge() - video.currentTime) : 0; }

function updateTimeline() {
  const bar = $('#seekBar'), timeEl = $('#seekTime'), s = video.seekable;
  if (!s.length || (liveEdge() - s.start(0)) < 2) { bar.disabled = true; bar.value = 1000; bar.style.setProperty('--pct', '100%'); timeEl.innerHTML = '<span class="live-dot"></span>CANLI'; return; }
  const start = s.start(0), end = liveEdge(), span = end - start; bar.disabled = false;
  if (!isScrubbing) {
    const ratio = Math.max(0, Math.min(1, (video.currentTime - start) / span));
    bar.value = Math.round(ratio * 1000); bar.style.setProperty('--pct', (ratio * 100).toFixed(2) + '%');
    const b = Math.max(0, end - video.currentTime); timeEl.innerHTML = b > 5 ? `-${fmt(b)}` : '<span class="live-dot"></span>CANLI';
  }
}
function updateBadge() {
  if (!current) return; syncPlayPauseBtn(); updateTimeline();
  if (castState.active) { setBadge(`TV: ${castState.device.name} (PC Sessiz)`, 'cast'); $('#btnLive').classList.add('hidden'); return; }
  if (video.readyState < 2) return;
  const h = video.videoHeight, q = h ? ' | ' + h + 'p' : '', b = behindSec();
  if (video.paused || b > 5) { setBadge(video.paused ? 'DURAKLATILDI' + q : '-' + fmt(b) + q, 'behind'); $('#btnLive').classList.remove('hidden'); }
  else { setBadge('CANLI' + q, 'live'); $('#btnLive').classList.add('hidden'); }
}
function seekBy(sec) { const s = video.seekable; if (!s.length) { osd('Geri sarma kullanilamiyor'); return; } video.currentTime = Math.max(s.start(0), Math.min(video.currentTime + sec, liveEdge())); osd((sec < 0 ? '-' : '+') + Math.abs(sec) + ' sn'); if (video.paused) video.play().catch(() => {}); updateBadge(); }
function goLive() { const e = liveEdge(); if (e) video.currentTime = e; video.play().catch(() => {}); $('#btnLive').classList.add('hidden'); osd('Canli yayina donuldu'); updateBadge(); }
function stopLoad() { clearTimeout(tWatch); clearTimeout(tStall); clearTimeout(tReco); if (hls) { hls.destroy(); hls = null; } video.pause(); video.removeAttribute('src'); video.load(); }
function hideErr() { $('#errBox').classList.add('hidden'); }
function showErr(msg) { setBuffering(false); $('#errMsg').textContent = msg; $('#errBox').classList.remove('hidden'); $('#player').classList.remove('idle'); }
function buildQuality() {
  const sel = $('#quality'); sel.innerHTML = '<option value="-1">Otomatik</option>'; if (!hls) return;
  const seen = new Set();
  hls.levels.map((l, i) => ({ l, i })).sort((a, b) => (b.l.height || 0) - (a.l.height || 0) || b.l.bitrate - a.l.bitrate).forEach(({ l, i }) => {
    const lbl = l.height ? l.height + 'p' : Math.round(l.bitrate / 1000) + ' kbps'; if (seen.has(lbl)) return; seen.add(lbl);
    const o = document.createElement('option'); o.value = String(i); o.textContent = lbl; sel.appendChild(o);
  });
  sel.value = '-1';
}
function onFail() {
  if (!current) return; clearTimeout(tWatch); clearTimeout(tStall);
  if (playedOnUrl) { playedOnUrl = false; reconnectIn(1800); return; }
  if (urlIdx + 1 < current.urls.length) { urlIdx += 1; osd(`Yedek kaynak (${urlIdx + 1}/${current.urls.length})...`); startLoad(); return; }
  urlIdx = 0; cycleFails += 1; if (cycleFails >= 2) showErr('Yayin sunucusuna ulasilamiyor. Yedek adresler deneniyor.'); reconnectIn(3000);
}
function reconnectIn(ms) { stopLoad(); setBadge('YENIDEN BAGLANIYOR', null); setBuffering(true); tReco = setTimeout(startLoad, ms); }

function startLoad() {
  if (!current) return;
  stopLoad(); playedOnUrl = false; recoverCount = 0; netRecoverCount = 0;
  setBadge('BAGLANIYOR', null); setBuffering(true); $('#btnLive').classList.add('hidden'); $('#quality').innerHTML = '<option value="-1">Otomatik</option>';
  const src = proxied(current.urls[urlIdx], current.referer, current.origin), s = state.settings;
  if (window.Hls && Hls.isSupported()) {
    hls = new Hls({
      enableWorker: true, lowLatencyMode: true, backBufferLength: s.lowSpecMode ? 45 : 120,
      maxBufferLength: s.lowSpecMode ? 15 : s.buffer, maxMaxBufferLength: s.lowSpecMode ? 30 : Math.max(90, s.buffer * 2),
      manifestLoadingMaxRetry: 1, manifestLoadingTimeOut: 5000, levelLoadingMaxRetry: 1, levelLoadingTimeOut: 5000, fragLoadingMaxRetry: 8, fragLoadingTimeOut: 8000,
    });
    hls.on(Hls.Events.MANIFEST_PARSED, () => { buildQuality(); applyVolume(); video.play().catch(() => {}); });
    hls.on(Hls.Events.LEVEL_SWITCHED, updateBadge);
    hls.on(Hls.Events.ERROR, (_, d) => {
      if (!d.fatal) return;
      if (d.type === Hls.ErrorTypes.MEDIA_ERROR && recoverCount < 3) { recoverCount += 1; if (recoverCount === 2) hls.swapAudioCodec(); hls.recoverMediaError(); return; }
      if (d.type === Hls.ErrorTypes.NETWORK_ERROR && playedOnUrl && netRecoverCount < 2) { netRecoverCount += 1; hls.startLoad(); return; }
      onFail();
    });
    hls.attachMedia(video); hls.loadSource(src);
  } else if (video.canPlayType('application/vnd.apple.mpegurl')) { video.src = src; applyVolume(); video.play().catch(() => {}); }
  else { showErr('HLS desteklenmiyor.'); return; }
  tWatch = setTimeout(onFail, 5000);
}

async function play(ch) {
  current = ch; urlIdx = 0; cycleFails = 0; state.recent = [ch.id, ...state.recent.filter((x) => x !== ch.id)].slice(0, 8); state.lastChannel = ch.id; save();
  $('#settings').classList.add('hidden'); $('#player').classList.remove('hidden'); $('#pName').textContent = ch.name;
  hideErr(); syncPlayerStar(); syncQuickCastBtn(); osd(ch.name); bumpUi();
  if (audioCtx && audioCtx.state === 'suspended') audioCtx.resume().catch(() => {});
  if (castState.active && castState.device) {
    if (castState.device.id === 'browser:tv') startBrowserCast();
    else if (castState.device.id && castState.device.id.startsWith('remote:')) startRemoteCast();
    else castChannelToDevice(castState.device, ch);
  }
  applyVolume();
  if (ch.urls.length > 1) {
    setBadge('HIZLI BAGLANTI...', null); setBuffering(true);
    try {
      const best = await api.pick_best_url(ch.urls, ch.referer || '', ch.origin || '');
      if (current && current.id === ch.id && best) { const idx = ch.urls.indexOf(best); if (idx > 0) { ch.urls = [best, ...ch.urls.filter((u) => u !== best)]; urlIdx = 0; } }
    } catch (e) {}
  }
  if (current && current.id === ch.id) startLoad();
}

function zap(dir) { if (!current) return; let l = visible(); if (!l.some((c) => c.id === current.id)) l = shown(); if (l.length) play(l[(l.findIndex((c) => c.id === current.id) + dir + l.length) % l.length]); }
async function goHome() { if (isMini) await toggleMini(); if (isFull) await toggleFull(); if (!castState.active) { stopLoad(); hideErr(); current = null; } $('#player').classList.add('hidden'); renderAll(); }
async function toggleFull() { try { isFull = await api.toggle_fullscreen(); } catch (e) { return; } if (isFull) { isMini = false; $('#player').classList.remove('mini'); $('#btnMini').classList.remove('on'); } }
async function toggleMini() { try { isMini = await api.set_mini(!isMini, isPinned); } catch (e) { return; } isFull = false; $('#player').classList.toggle('mini', isMini); $('#btnMini').classList.toggle('on', isMini); }
async function togglePin() { isPinned = !isPinned; try { await api.set_on_top(isPinned); } catch (e) { isPinned = !isPinned; return; } $('#btnTop').classList.toggle('on', isPinned); toast(isPinned ? 'Pencere her zaman ustte' : 'Sabitleme kapatildi'); }

/* Cift Ekran Sessiz PC Modu: TV bagliyken PC daima sessiz kalir, kontrol TV'ye yonlenir */
function applyVolume() {
  const s = state.settings;
  video.volume = Math.min(1, Math.max(0, s.volume / 100));
  video.muted = castState.active ? true : !!s.muted;
  $('#vol').value = castState.active ? castState.volume : s.volume;
  const mutedIcon = castState.active ? (castState.muted || castState.volume === 0) : (s.muted || s.volume === 0);
  $('#btnMute').innerHTML = mutedIcon ? SVG.volOff : SVG.volOn;
}
function toggleMute() {
  if (castState.active) { toggleCastMute(); osd('TV Sesi: ' + (castState.muted ? 'Kapali' : 'Acik')); return; }
  state.settings.muted = !state.settings.muted; applyVolume(); save(); osd(state.settings.muted ? 'Sessiz' : 'Ses acik');
}
function togglePlayPause() {
  if (castState.active) { toggleCastPause(); return; }
  if (video.paused) video.play().catch(() => {}); else video.pause();
  updateBadge(); bumpUi();
}
function bumpUi() { const p = $('#player'); p.classList.remove('idle'); clearTimeout(tUi); tUi = setTimeout(() => { if (errHidden() && !castState.active && !isScrubbing) p.classList.add('idle'); }, 2500); }

function setSleepTimer(mins) {
  clearInterval(tSleep); if (!mins) { sleepEnd = 0; $('#sleepLeft').classList.add('hidden'); return; }
  sleepEnd = Date.now() + mins * 60000;
  const tick = async () => {
    const rem = Math.max(0, Math.ceil((sleepEnd - Date.now()) / 1000));
    if (rem <= 0) { clearInterval(tSleep); sleepEnd = 0; $('#sleepSelect').value = '0'; $('#sleepLeft').classList.add('hidden'); if (castState.active) await stopCast(false); stopLoad(); current = null; $('#player').classList.add('hidden'); renderAll(); toast('Uyku zamanlayicisi yayini kapatti.'); return; }
    $('#sleepLeft').textContent = fmt(rem); $('#sleepLeft').classList.remove('hidden');
  };
  tick(); tSleep = setInterval(tick, 1000); toast(`Uyku zamanlayicisi: ${mins} dakika`);
}

function switchCastTab(name) {
  document.querySelectorAll('.ctab').forEach((b) => b.classList.toggle('active', b.dataset.ctab === name));
  ['saved', 'auto', 'pair', 'manual', 'browser', 'remote'].forEach((n) => $('#pane' + n[0].toUpperCase() + n.slice(1)).classList.toggle('hidden', n !== name));
  if (name === 'browser') loadBrowserInfo(); if (name === 'remote') loadRemoteInfo(); if (name === 'saved') refreshSavedTvs();
  if (name === 'auto' && !$('#castDevices').children.length) scanCastDevices();
}
function syncCastUI() {
  const on = castState.active;
  $('#player').classList.toggle('casting', on); $('#castBar').classList.toggle('hidden', !on); $('#btnCast').classList.toggle('on', on);
  syncQuickCastBtn(); syncHomeCastBanner(); applyVolume(); updateBadge();
  clearInterval(tCastVol);
  if (on && castState.device) {
    $('#castDevName').textContent = `${castState.device.name} (${castState.device.type})`; $('#castChSub').textContent = current ? `Yayin: ${current.name} - Goruntu PC'de sessiz devam ediyor` : '';
    $('#btnCastPause').textContent = castState.paused ? 'Devam Ettir' : 'Duraklat';
    $('#castVol').value = castState.volume; $('#castVolPct').textContent = castState.volume + '%';
    $('#btnCastMute').innerHTML = (castState.muted || castState.volume === 0) ? SVG.volOff : SVG.volOn;
    tCastVol = setInterval(async () => {
      if (!castState.active) return;
      const r = await api.cast_get_volume().catch(() => null);
      if (r && r.ok && (r.volume !== castState.volume || r.muted !== castState.muted)) {
        castState.volume = r.volume; castState.muted = !!r.muted;
        $('#castVol').value = castState.volume; $('#castVolPct').textContent = castState.volume + '%';
        $('#btnCastMute').innerHTML = (castState.muted || castState.volume === 0) ? SVG.volOff : SVG.volOn; applyVolume();
      }
    }, 2500);
  }
}
async function openCastModal(ch = null) { current = ch || current; if (!current) { toast('Once bir kanal secin.'); return; } $('#castModal').classList.remove('hidden'); $('#netBox').classList.add('hidden'); $('#brandHelpBox').classList.add('hidden'); await refreshSavedTvs(); switchCastTab(savedTvs.length ? 'saved' : 'auto'); }
async function refreshSavedTvs() { try { savedTvs = await api.cast_saved_list(); } catch (e) { return; } renderSavedTvs(savedTvs); syncQuickCastBtn(); }
function renderSavedTvs(list) {
  const el = $('#savedTvList');
  if (!list || !list.length) { el.innerHTML = '<div class="muted" style="padding:1rem 0;text-align:center">Henuz kayitli cihaz yok. Tarama sekmesinden TV bagladiginizda buraya kaydedilir.</div>'; return; }
  el.innerHTML = list.map((d) => `<div class="dev-row"><button class="dev-item" data-saved-id="${esc(d.id)}"><div class="dev-ico">${SVG.tv}</div><div class="dev-meta"><div class="dev-name"><i class="status-dot ${d.online ? 'on' : 'off'}"></i><span>${esc(d.name)}</span></div><div class="dev-sub">${esc(d.manufacturer || 'TV')} | ${esc(d.ip)} | ${d.online ? 'Cevrimici' : 'Cevrimdisi'}</div></div><span class="dev-tag ${d.type === 'DLNA' ? 'dlna' : ''}">${esc(d.type)}</span></button><button class="icon-btn" data-ren-saved="${esc(d.id)}" title="Isim duzenle">${SVG.edit}</button><button class="icon-btn" data-del-saved="${esc(d.id)}" title="Unut">${SVG.trash}</button></div>`).join('');
  el.querySelectorAll('[data-saved-id]').forEach((b) => { const d = list.find((x) => x.id === b.dataset.savedId); b.onclick = () => d && castChannelToDevice(d, current); });
  el.querySelectorAll('[data-ren-saved]').forEach((b) => { b.onclick = async () => { const d = list.find((x) => x.id === b.dataset.renSaved); const nn = window.prompt('Yeni TV adi:', d ? d.name : ''); if (nn && nn.trim()) { const r = await api.cast_rename_paired(b.dataset.renSaved, nn.trim()).catch(() => null); if (r && r.ok) { savedTvs = r.saved; renderSavedTvs(savedTvs); syncQuickCastBtn(); } } }; });
  el.querySelectorAll('[data-del-saved]').forEach((b) => { b.onclick = async () => { const r = await api.cast_remove_paired(b.dataset.delSaved).catch(() => null); if (r && r.ok) { savedTvs = r.saved; renderSavedTvs(savedTvs); syncQuickCastBtn(); } }; });
}
async function scanCastDevices() {
  const el = $('#castDevices'); $('#castScanning').classList.remove('hidden'); el.innerHTML = '';
  let res; try { res = await api.cast_discover(); } catch (e) { res = { devices: [], saved: [] }; }
  $('#castScanning').classList.add('hidden');
  if (res.saved) { savedTvs = res.saved; renderSavedTvs(savedTvs); syncQuickCastBtn(); }
  const devs = res.devices || [];
  if (!devs.length) { el.innerHTML = '<div class="muted" style="padding:.8rem 0;text-align:center">Otomatik taramada TV bulunamadi. TV Marka Yardimi, PIN/Onay veya Manuel IP sekmelerini kullanin.</div>'; return; }
  el.innerHTML = devs.map((d) => `<button class="dev-item" data-dev-id="${esc(d.id)}"><div class="dev-ico">${SVG.tv}</div><div class="dev-meta"><div class="dev-name">${esc(d.name)}</div><div class="dev-sub">${esc(d.manufacturer)} | ${esc(d.model)} | ${esc(d.ip)}</div></div><span class="dev-tag ${d.type === 'DLNA' ? 'dlna' : ''}">${esc(d.type)}</span></button>`).join('');
  el.querySelectorAll('[data-dev-id]').forEach((b) => { const d = devs.find((x) => x.id === b.dataset.devId); b.onclick = () => d && castChannelToDevice(d, current); });
}
async function startPairing(mode) {
  const ip = $('#pairIp').value.trim(), m = $('#pairMsg'); if (!ip) { m.textContent = 'TV IP adresini girin.'; return; }
  $('#pinBox').classList.add('hidden'); m.textContent = 'TV ekraninda onay bekleniyor...';
  const r = await api.cast_pair_start(ip, mode).catch(() => ({ ok: false }));
  if (!r.ok) { m.textContent = r.error || 'Eslestirme basarisiz.'; return; }
  if (r.needsPin) { $('#pinBox').classList.remove('hidden'); m.textContent = r.message; $('#pairPinInput').focus(); return; }
  if (r.paired && r.device) { await refreshSavedTvs(); await castChannelToDevice(r.device, current); }
}
async function submitPairingPin() { const pin = $('#pairPinInput').value.trim(), m = $('#pairMsg'); if (!pin) return; const r = await api.cast_pair_pin(pin).catch(() => ({ ok: false })); if (!r.ok) { m.textContent = r.error || 'PIN hatali.'; return; } $('#pinBox').classList.add('hidden'); await refreshSavedTvs(); await castChannelToDevice(r.device, current); }
async function connectManualIp() { const ip = $('#manualIp').value.trim(); if (!ip) { toast('TV IP girin.'); return; } const r = await api.cast_manual(ip).catch(() => ({ ok: false })); if (!r.ok) { toast(r.error || 'Baglanilamadi.'); return; } await castChannelToDevice(r.device, current); }
async function loadBrowserInfo() { try { const i = await api.cast_browser_info(); $('#tvWebUrl').textContent = i.tvUrl; $('#qrBox').innerHTML = i.qrSvg; } catch (e) {} }
async function startBrowserCast() { if (!current) return; const r = await api.cast_browser_activate({ id: current.id, name: current.name, urls: current.urls, logo: current.logo || '', referer: current.referer || '', origin: current.origin || '' }).catch(() => ({ ok: false })); if (!r.ok) { toast(r.error || 'Baslatilamadi.'); return; } castState = { active: true, device: r.device, paused: false, volume: 80, muted: false }; $('#castModal').classList.add('hidden'); $('#player').classList.remove('hidden'); syncCastUI(); if (!video.getAttribute('src')) startLoad(); toast(`TV tarayicisindan ${r.tvUrl} acin.`); }
async function loadRemoteInfo() { try { const i = await api.cast_remote_info(state.settings.roomCode || ''); state.settings.roomCode = i.room; save(); $('#roomCodeDisplay').textContent = i.room; $('#remoteWebUrl').textContent = i.remoteUrl; $('#remoteQrBox').innerHTML = i.qrSvg; } catch (e) {} }
async function startRemoteCast() { if (!current) return; const r = await api.cast_remote_activate(state.settings.roomCode, { id: current.id, name: current.name, urls: current.urls, logo: current.logo || '', referer: current.referer || '', origin: current.origin || '' }).catch(() => ({ ok: false })); if (!r.ok) { toast(r.error || 'Hata'); return; } castState = { active: true, device: r.device, paused: false, volume: 80, muted: false }; $('#castModal').classList.add('hidden'); $('#player').classList.remove('hidden'); syncCastUI(); if (!video.getAttribute('src')) startLoad(); toast(`Oda ${r.room} aktif.`); }
async function castChannelToDevice(dev, ch) {
  if (!ch) return; toast(`${dev.name} baglaniyor...`);
  const r = await api.cast_play(dev.id, { id: ch.id, name: ch.name, urls: ch.urls, logo: ch.logo || '', referer: ch.referer || '', origin: ch.origin || '' }).catch(() => ({ ok: false }));
  if (!r.ok) { toast(r.error || 'TV yayini baslatilamadi.'); return; }
  state.settings.lastTvId = (r.device || dev).id; save(); await refreshSavedTvs();
  castState = { active: true, device: r.device || dev, paused: false, volume: typeof r.volume === 'number' ? r.volume : 50, muted: !!r.muted };
  $('#castModal').classList.add('hidden'); $('#player').classList.remove('hidden'); syncCastUI();
  if (!video.getAttribute('src')) startLoad();
  toast(`${castState.device.name} ekranina aktarildi (PC sesi kapatildi).`);
}
async function toggleCastPause() { if (!castState.active) return; const r = await api.cast_toggle_pause().catch(() => ({ ok: false })); if (r.ok) { castState.paused = !!r.paused; syncCastUI(); } }
async function setCastVolume(val) { if (!castState.active) return; val = Math.max(0, Math.min(100, parseInt(val, 10) || 0)); castState.volume = val; if (val > 0) castState.muted = false; syncCastUI(); await api.cast_volume(val).catch(() => {}); }
async function toggleCastMute() { if (!castState.active) return; const r = await api.cast_toggle_mute().catch(() => ({ ok: false })); if (r.ok) { castState.muted = !!r.muted; syncCastUI(); } }
async function stopCast(resumeSound = true) {
  try { await api.cast_stop(); } catch (e) {}
  castState = { active: false, device: null, paused: false, volume: 50, muted: false };
  syncCastUI();
  if (resumeSound && current) { if (!video.getAttribute('src')) startLoad(); osd('TV kapatildi, ses PCye dondu'); }
}
async function toggleNetStatus() {
  const b = $('#netBox'); if (!b.classList.contains('hidden')) { b.classList.add('hidden'); return; }
  b.innerHTML = 'Denetleniyor...'; b.classList.remove('hidden');
  const st = await api.network_status().catch(() => null); if (!st) { b.innerHTML = 'Alinamadi.'; return; }
  b.innerHTML = `<div><b>Gercek Yerel IP:</b> ${esc(st.lanIp)} | <b>Port:</b> ${st.port} | <b>Proxy:</b> ${st.reachable ? 'Acik' : 'Kapali'} | <b>Chromecast:</b> ${st.pychromecast ? 'Hazir' : 'Eksik'}</div><div style="margin:.45rem 0"><button id="btnAllowFw" class="btn">Ag Erisim Izni Ver (Windows Firewall)</button></div><code>${esc(st.ruleCmd)}</code>`;
  $('#btnAllowFw').onclick = async () => { const r = await api.allow_firewall().catch(() => ({ ok: false, msg: 'Hata' })); toast(r.msg || 'Tamam'); };
}

function openChannelModal(ch = null) {
  $('#chId').value = ch ? ch.id : ''; $('#chName').value = ch ? ch.name : ''; $('#chCat').value = ch ? ch.category : 'Ulusal';
  $('#chUrls').value = ch ? ch.urls.join('\n') : ''; $('#chLogo').value = ch ? (ch.logo || '') : ''; $('#chRef').value = ch ? (ch.referer || '') : '';
  $('#chModalTitle').textContent = ch ? `Duzenle: ${ch.name}` : 'Yeni Kanal / M3U8 Ekle';
  $('#btnChDelete').classList.toggle('hidden', !(ch && ch.custom)); $('#channelModal').classList.remove('hidden'); $('#chName').focus();
}
async function submitChannelForm(e) {
  e.preventDefault();
  const cid = $('#chId').value.trim(), urls = $('#chUrls').value.split(/\r?\n/).map((u) => u.trim()).filter(Boolean);
  const r = await api.save_channel({ id: cid, name: $('#chName').value.trim(), category: $('#chCat').value, urls, logo: $('#chLogo').value.trim(), referer: $('#chRef').value.trim() }).catch(() => ({ ok: false }));
  if (!r.ok) { toast(r.error || 'Kaydedilemedi.'); return; }
  failedLogos.delete(r.id); delete state.order[r.id]; state.dead = state.dead.filter((x) => x !== r.id); save();
  setChannels(r.channels); renderAll(); $('#channelModal').classList.add('hidden');
  if (current && current.id === r.id && byId[r.id]) play(byId[r.id]); toast('Kanal kaydedildi.');
}
async function deleteCustomChannel() { const r = await api.delete_channel($('#chId').value.trim()).catch(() => ({ ok: false })); if (r.ok) { setChannels(r.channels); renderAll(); $('#channelModal').classList.add('hidden'); toast('Kaldirildi.'); } }

function updateDeadInfo() { $('#deadInfo').textContent = state.lastTest ? `${state.dead.length} kanal yanit vermiyor` : 'Otomatik dogrulanir'; }
async function runTest(silent = false) {
  if (testing) return; testing = true; $('#btnTest').disabled = true; $('#probeBanner').classList.remove('hidden');
  const ok = await api.start_test(channels.map((c) => ({ id: c.id, name: c.name, category: c.category, urls: c.urls, logo: c.logo, referer: c.referer, origin: c.origin })), 2.0, state.settings.lowSpecMode ? 12 : 24).catch(() => false);
  if (!ok) { testing = false; $('#btnTest').disabled = false; $('#probeBanner').classList.add('hidden'); return; }
  const poll = async () => {
    const p = await api.test_progress().catch(() => null);
    if (!p) { testing = false; $('#btnTest').disabled = false; $('#probeBanner').classList.add('hidden'); return; }
    $('#probeBanner').textContent = `Tarama: ${p.done}/${p.total}`; $('#testInfo').textContent = p.running ? `Test ediliyor... ${p.done}/${p.total}` : '';
    if (p.running) { setTimeout(poll, 600); return; }
    state.dead = p.dead; state.lastTest = Date.now(); state.order = { ...state.order, ...p.order };
    setChannels(channels); save(); testing = false; $('#btnTest').disabled = false; $('#probeBanner').classList.add('hidden'); renderAll();
    if (!silent) toast(`Test bitti: ${p.total - p.dead.length} aktif, ${p.dead.length} yanitsiz.`);
  };
  poll();
}
async function syncIptvTr(silent = false) {
  $('#btnSyncIptv').disabled = true; $('#btnTopSync').disabled = true; if (!silent) toast('Turksat guncel listesi cekiliyor...');
  const r = await api.sync_iptv_tr().catch(() => ({ ok: false, error: 'Baglanti hatasi.' }));
  $('#btnSyncIptv').disabled = false; $('#btnTopSync').disabled = false;
  if (!r.ok) { if (!silent) toast(r.error || 'Alinamadi.'); return; }
  state.dead = []; setChannels(r.channels); renderAll();
  if (!silent) notice(`Guncellendi: +${r.added} yeni, ${r.updated} yedek eklendi (${r.count} kanal).`);
  runTest(true);
}
async function checkUpdate(silent) {
  if (updating) return;
  const u = (state.settings.channelsUrl || '').trim(); if (!u) { if (!silent) toast('channels.json adresi girin.'); return; }
  updating = true; const r = await api.update_channels(u).catch(() => ({ ok: false })); updating = false;
  if (r.ok && r.updated) { setChannels(r.channels); renderAll(); notice(`Liste guncellendi (${r.count})`); }
}

function applySettings() {
  const s = state.settings;
  document.body.classList.toggle('low-spec', !!s.lowSpecMode);
  document.documentElement.style.fontSize = (16 * s.uiScale / 100) + 'px';
  $('#dim').style.opacity = String(1 - s.brightness / 100);
  $('#setLow').checked = !!s.lowSpecMode; $('#setHw').checked = !!s.hwAccel; $('#setAuto').checked = !!s.autoplayLast;
  $('#setHide').checked = !!s.hideDead; $('#setUpd').checked = !!s.autoUpdate;
  $('#setBuffer').value = s.buffer; $('#bufVal').textContent = s.buffer;
  $('#setScale').value = s.uiScale; $('#scaleVal').textContent = s.uiScale;
  $('#setBright').value = s.brightness; $('#brightVal').textContent = s.brightness;
  $('#setUrl').value = s.channelsUrl || ''; applyVolume(); applyDSP(s.dspMode || 'std');
}
function bindSettings() {
  const s = () => state.settings;
  $('#btnSettings').onclick = () => $('#settings').classList.toggle('hidden');
  $('#btnPSettings').onclick = () => $('#settings').classList.toggle('hidden');
  $('#btnSClose').onclick = () => $('#settings').classList.add('hidden');
  $('#setLow').onchange = (e) => { s().lowSpecMode = e.target.checked; applySettings(); save(); toast(s().lowSpecMode ? 'Hafif mod aktif' : 'Tam mod aktif'); };
  $('#setHw').onchange = (e) => { s().hwAccel = e.target.checked; save(); toast('Yeniden baslatmada gecerli olur.'); };
  $('#setAuto').onchange = (e) => { s().autoplayLast = e.target.checked; save(); };
  $('#setUpd').onchange = (e) => { s().autoUpdate = e.target.checked; save(); };
  $('#setHide').onchange = (e) => { s().hideDead = e.target.checked; save(); renderAll(); };
  $('#setBuffer').oninput = (e) => { s().buffer = parseInt(e.target.value, 10); $('#bufVal').textContent = s().buffer; if (hls) hls.config.maxBufferLength = s().buffer; save(); };
  $('#setScale').oninput = (e) => { s().uiScale = parseInt(e.target.value, 10); applySettings(); save(); };
  $('#setBright').oninput = (e) => { s().brightness = parseInt(e.target.value, 10); applySettings(); save(); };
  $('#setUrl').onchange = (e) => { s().channelsUrl = e.target.value.trim(); save(); };
  $('#btnUpdate').onclick = () => { s().channelsUrl = $('#setUrl').value.trim(); save(); checkUpdate(false); };
  $('#btnTest').onclick = () => runTest(false);
  $('#btnSyncIptv').onclick = () => syncIptvTr(false); $('#btnTopSync').onclick = () => syncIptvTr(false);
}

function bindPlayer() {
  $('#btnBack').onclick = goHome;
  $('#btnRetry').onclick = () => { cycleFails = 0; urlIdx = 0; startLoad(); };
  $('#btnPStar').onclick = () => current && toggleFav(current.id);
  $('#btnPEdit').onclick = () => current && openChannelModal(current);
  $('#btnPlayPause').onclick = togglePlayPause; $('#btnMute').onclick = toggleMute;
  $('#btnFull').onclick = toggleFull; $('#btnMini').onclick = toggleMini; $('#btnTop').onclick = togglePin;
  $('#btnLive').onclick = goLive; $('#btnSeekLiveBadge').onclick = goLive;
  $('#btnBack30').onclick = () => seekBy(-30); $('#btnBack15').onclick = () => seekBy(-15); $('#btnFwd15').onclick = () => seekBy(15);
  $('#btnCast').onclick = () => openCastModal();
  $('#dspSelect').onchange = (e) => { applyDSP(e.target.value); save(); osd(`Ses Modu: ${$('#dspSelect').options[$('#dspSelect').selectedIndex].text}`); };
  $('#sleepSelect').onchange = (e) => setSleepTimer(parseInt(e.target.value, 10));

  const sb = $('#seekBar'), tip = $('#seekTip');
  sb.addEventListener('mousedown', () => { isScrubbing = true; bumpUi(); });
  sb.addEventListener('mousemove', (e) => {
    const s = video.seekable; if (!s.length || sb.disabled) { tip.classList.add('hidden'); return; }
    const rect = sb.getBoundingClientRect(), ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
    const start = s.start(0), end = liveEdge(), b = Math.max(0, end - (start + ratio * (end - start)));
    tip.textContent = b > 5 ? `-${fmt(b)}` : 'CANLI'; tip.style.left = (ratio * 100).toFixed(1) + '%'; tip.classList.remove('hidden');
  });
  sb.addEventListener('mouseleave', () => tip.classList.add('hidden'));
  sb.addEventListener('input', (e) => {
    isScrubbing = true; bumpUi();
    const s = video.seekable; if (!s.length) return;
    const start = s.start(0), end = liveEdge(), ratio = parseInt(e.target.value, 10) / 1000;
    sb.style.setProperty('--pct', (ratio * 100).toFixed(2) + '%');
    const b = Math.max(0, end - (start + ratio * (end - start)));
    $('#seekTime').innerHTML = b > 5 ? `-${fmt(b)}` : '<span class="live-dot"></span>CANLI';
  });
  sb.addEventListener('change', (e) => {
    isScrubbing = false; const s = video.seekable; if (!s.length) return;
    const start = s.start(0), end = liveEdge(), ratio = parseInt(e.target.value, 10) / 1000;
    video.currentTime = Math.max(start, Math.min(start + ratio * (end - start), end)); updateBadge(); bumpUi();
  });
  window.addEventListener('mouseup', () => { if (isScrubbing) { isScrubbing = false; bumpUi(); } });

  $('#btnCastPrev').onclick = () => zap(-1); $('#btnCastNext').onclick = () => zap(1);
  $('#btnCastPause').onclick = toggleCastPause; $('#btnCastMute').onclick = toggleCastMute;
  $('#btnCastVolDown').onclick = () => setCastVolume(castState.volume - 5); $('#btnCastVolUp').onclick = () => setCastVolume(castState.volume + 5);
  $('#castVol').oninput = (e) => { const v = parseInt(e.target.value, 10); $('#castVolPct').textContent = v + '%'; };
  $('#castVol').onchange = (e) => setCastVolume(e.target.value);
  $('#btnCastStop').onclick = () => stopCast(true);

  document.querySelectorAll('.ctab').forEach((b) => { b.onclick = () => switchCastTab(b.dataset.ctab); });
  $('#btnCastClose').onclick = () => $('#castModal').classList.add('hidden');
  $('#btnBrandHelp').onclick = () => $('#brandHelpBox').classList.toggle('hidden');
  $('#btnRefreshSaved').onclick = refreshSavedTvs; $('#btnGoScan').onclick = () => switchCastTab('auto'); $('#btnRescan').onclick = scanCastDevices;
  $('#btnManualConnect').onclick = connectManualIp;
  $('#btnPairPrompt').onclick = () => startPairing('prompt'); $('#btnPairPinMode').onclick = () => startPairing('pin'); $('#btnPairPinSubmit').onclick = submitPairingPin;
  $('#btnCopyTvUrl').onclick = async () => { try { await navigator.clipboard.writeText($('#tvWebUrl').textContent.trim()); toast('Kopyalandi.'); } catch (e) {} };
  $('#btnStartBrowserCast').onclick = startBrowserCast;
  $('#btnNewRoomCode').onclick = async () => { state.settings.roomCode = ''; await loadRemoteInfo(); };
  $('#btnCopyRemoteCode').onclick = async () => { try { await navigator.clipboard.writeText(state.settings.roomCode); toast('Oda kodu kopyalandi.'); } catch (e) {} };
  $('#btnStartRemoteCast').onclick = startRemoteCast; $('#btnNetStatus').onclick = toggleNetStatus;
  $('#castModal').addEventListener('click', (e) => { if (e.target.id === 'castModal') $('#castModal').classList.add('hidden'); });

  $('#vol').oninput = (e) => {
    const v = parseInt(e.target.value, 10);
    if (castState.active) { setCastVolume(v); return; }
    state.settings.volume = v; state.settings.muted = false; applyVolume(); save();
  };
  $('#quality').onchange = (e) => { if (hls) hls.currentLevel = parseInt(e.target.value, 10); e.target.blur(); };
  video.addEventListener('playing', () => { clearTimeout(tWatch); clearTimeout(tStall); playedOnUrl = true; cycleFails = 0; hideErr(); setBuffering(false); updateBadge(); bumpUi(); });
  video.addEventListener('pause', updateBadge); video.addEventListener('play', updateBadge);
  video.addEventListener('waiting', () => { setBuffering(true); clearTimeout(tStall); tStall = setTimeout(onFail, 8000); });
  video.addEventListener('canplay', () => { clearTimeout(tWatch); setBuffering(false); });
  video.addEventListener('timeupdate', updateBadge); video.addEventListener('resize', updateBadge);
  video.addEventListener('error', () => { if (current && video.getAttribute('src')) onFail(); });
  video.addEventListener('dblclick', () => { if (isMini) toggleMini(); else toggleFull(); });
  video.addEventListener('mousedown', async (e) => { if (!isMini || e.button !== 0) return; drag = { sx: e.screenX, sy: e.screenY, busy: false }; try { await api.drag_start(); } catch (err) { drag = null; } });
  window.addEventListener('mousemove', (e) => { if (!drag || drag.busy) return; drag.busy = true; const d = drag; api.drag_move(e.screenX - d.sx, e.screenY - d.sy).catch(() => {}).finally(() => { d.busy = false; }); });
  window.addEventListener('mouseup', () => { drag = null; });
  $('#player').addEventListener('mousemove', bumpUi); $('#player').addEventListener('mousedown', bumpUi);
}

function bindHome() {
  $('#home').addEventListener('click', (e) => {
    const p = e.target.closest('[data-play]'); if (p && byId[p.dataset.play]) { play(byId[p.dataset.play]); return; }
    const ca = e.target.closest('[data-cast]'); if (ca && byId[ca.dataset.cast]) { openCastModal(byId[ca.dataset.cast]); return; }
    const ed = e.target.closest('[data-edit]'); if (ed && byId[ed.dataset.edit]) { openChannelModal(byId[ed.dataset.edit]); return; }
    const st = e.target.closest('[data-star]'); if (st) { toggleFav(st.dataset.star); return; }
    const tb = e.target.closest('[data-tab]'); if (tb) { tab = tb.dataset.tab; renderAll(); return; }
    const cd = e.target.closest('.card'); if (cd && byId[cd.dataset.id]) play(byId[cd.dataset.id]);
  });
  $('#btnOnlyAlive').onclick = () => { state.settings.hideDead = !state.settings.hideDead; $('#setHide').checked = state.settings.hideDead; save(); renderAll(); };
  $('#btnHomeRemote').onclick = () => $('#player').classList.remove('hidden');
  $('#btnHomeCastStop').onclick = () => stopCast(true);
  $('#search').addEventListener('input', (e) => setQuery(e.target.value));
  $('#btnClear').onclick = () => { setQuery(''); $('#search').focus(); };
  $('#btnAddChannel').onclick = () => openChannelModal(null);
  $('#btnChClose').onclick = () => $('#channelModal').classList.add('hidden'); $('#btnChCancel').onclick = () => $('#channelModal').classList.add('hidden');
  $('#chForm').addEventListener('submit', submitChannelForm); $('#btnChDelete').onclick = deleteCustomChannel;
  $('#channelModal').addEventListener('click', (e) => { if (e.target.id === 'channelModal') $('#channelModal').classList.add('hidden'); });
}

function bindKeys() {
  document.addEventListener('keydown', async (e) => {
    const tgt = e.target, typing = tgt && tgt.matches && tgt.matches('input[type=text],input[type=search],textarea,select');
    if ((e.ctrlKey || e.metaKey) && e.code === 'KeyF') { e.preventDefault(); if (current) await goHome(); $('#settings').classList.add('hidden'); $('#search').focus(); return; }
    if (e.key === 'Escape') {
      e.preventDefault();
      if (!$('#castModal').classList.contains('hidden')) { $('#castModal').classList.add('hidden'); return; }
      if (!$('#channelModal').classList.contains('hidden')) { $('#channelModal').classList.add('hidden'); return; }
      if (!$('#settings').classList.contains('hidden')) { $('#settings').classList.add('hidden'); return; }
      if (typing) { if (tgt.id === 'search' && tgt.value) setQuery(''); else tgt.blur(); return; }
      if (current) { if (isFull) await toggleFull(); else if (isMini) await toggleMini(); else await goHome(); } else if (query) setQuery('');
      return;
    }
    if (typing) return;
    if (e.key === 'Enter' && tgt.classList && tgt.classList.contains('card') && byId[tgt.dataset.id]) { play(byId[tgt.dataset.id]); return; }
    if (!current) return;
    bumpUi();
    if (e.key === 'ArrowUp') { e.preventDefault(); zap(-1); }
    else if (e.key === 'ArrowDown') { e.preventDefault(); zap(1); }
    else if (e.key === 'ArrowLeft') { e.preventDefault(); seekBy(-15); }
    else if (e.key === 'ArrowRight') { e.preventDefault(); seekBy(15); }
    else if (e.code === 'KeyF') { e.preventDefault(); toggleFull(); }
    else if (e.code === 'KeyM') { e.preventDefault(); toggleMute(); }
    else if (e.code === 'Space') { e.preventDefault(); togglePlayPause(); }
  });
}

async function boot() {
  if (booted) return; booted = true;
  api = window.pywebview.api;
  const data = await api.boot();
  proxy = data.proxy || proxy; savedTvs = data.savedTvs || [];
  const st = data.state || {};
  state = { favorites: st.favorites || [], recent: st.recent || [], lastChannel: st.lastChannel || null, dead: st.dead || [], lastTest: st.lastTest || 0, order: st.order || {}, settings: { ...DEFAULTS, ...(st.settings || {}) } };
  setChannels(data.channels || []); applySettings(); bindSettings(); bindPlayer(); bindHome(); bindKeys(); renderAll();
  if (state.settings.autoplayLast && byId[state.lastChannel]) play(byId[state.lastChannel]);
  setTimeout(() => runTest(true), 800);
  if (state.settings.autoUpdate && state.settings.channelsUrl) setTimeout(() => checkUpdate(true), 2500);
}
if (window.pywebview && window.pywebview.api) boot();
else window.addEventListener('pywebviewready', boot);
})();
'''[1:],
}


def install():
    print(f"[BILGI] Kurulum klasoru: {ROOT}")

    # Bolum 1: Eski bozuk dosya ve onbellekleri temizle
    print("[1/5] Eski bozuk dosya ve onbellekler temizleniyor...")
    for folder in ("web", "data", "assets", "build", "__pycache__"):
        p = ROOT / folder
        if p.exists():
            shutil.rmtree(p, ignore_errors=True)
    for f in (ROOT / "kur.ps1", ROOT / "SefaCast-TV.spec", ROOT / "SefaCast-TV-Installer.spec"):
        if f.exists():
            try: f.unlink()
            except OSError: pass

    appdata_dir = Path(os.environ.get("APPDATA") or Path.home()) / "SefaCast-TV"
    if appdata_dir.exists():
        shutil.rmtree(appdata_dir, ignore_errors=True)
    print("      Eski dosyalar ve onbellek silindi.")

    # Bolum 2: Tum dosyalari %100 saf ASCII UTF-8 olarak diske yaz
    print("[2/5] Temiz proje dosyalari yaziliyor...")
    for rel_path, content in FILES.items():
        dst = ROOT / rel_path
        dst.parent.mkdir(parents=True, exist_ok=True)
        with open(dst, "w", encoding="utf-8", newline="\n") as fp:
            fp.write(content)
        print(f"      [OK] {rel_path}")

    # Bolum 3: 86 Kanallik data/channels.json dosyasini olustur
    channels_json = {
        "version": 3,
        "channels": [
            {"id": cid, "name": name, "category": cat, "urls": urls, "logo": logo, "referer": ref}
            for cid, name, cat, urls, logo, ref in CHANNELS_DATA
        ]
    }
    channels_path = ROOT / "data" / "channels.json"
    channels_path.parent.mkdir(parents=True, exist_ok=True)
    with open(channels_path, "w", encoding="utf-8", newline="\n") as fp:
        json.dump(channels_json, fp, ensure_ascii=True, indent=2)
    print(f"      [OK] data/channels.json ({len(CHANNELS_DATA)} kanal eklendi)")

    # Bolum 4: Ozel sefacast.ico simgesini saf Python ile uret
    print("[3/5] assets/sefacast.ico simgesi olusturuluyor...")
    write_sefacast_ico(ROOT / "assets" / "sefacast.ico")
    print("      [OK] assets/sefacast.ico hazir.")

    # Bolum 5: web/hls.min.js dosyasini kontrol et / indir
    hls_js = ROOT / "web" / "hls.min.js"
    if not hls_js.exists():
        print("[4/5] web/hls.min.js indiriliyor...")
        try:
            urlrequest.urlretrieve("https://cdn.jsdelivr.net/npm/hls.js@1/dist/hls.min.js", str(hls_js))
            print("      [OK] web/hls.min.js indirildi.")
        except Exception as e:
            print(f"      [UYARI] Indirilemedi ({e}). Mevcut hls.min.js dosyanizi web/ klasorune koyun.")
    else:
        print("      [OK] web/hls.min.js mevcut.")

    # Sanal ortam ve paket kurulumu
    venv_py = ROOT / ".venv" / "Scripts" / "python.exe"
    if not venv_py.exists():
        print("[5/5] .venv sanal ortami olusturuluyor...")
        subprocess.run([sys.executable, "-m", "venv", str(ROOT / ".venv")], check=False)

    py_exec = str(venv_py) if venv_py.exists() else sys.executable
    print(f"[BILGI] Bagimliliklar kuruluyor ({py_exec})...")
    subprocess.run([py_exec, "-m", "pip", "install", "--upgrade", "-r", str(ROOT / "requirements.txt")])

    print("\n" + "=" * 65)
    print(" [TAMAM] SefaCast-TV v1.0 Final Kurulumu Eksiksiz Basarildi!")
    print("=" * 65)
    print("\n1. Uygulamayi dogrudan baslatmak icin:")
    print(f"   {py_exec} main.py\n")
    print("2. Tek tikla SefaCast-TV.exe ve SefaCast-TV-Installer.exe derlemek icin:")
    print(f"   {py_exec} build_release.py\n")


if __name__ == "__main__":
    install()
