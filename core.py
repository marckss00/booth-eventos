# -*- coding: utf-8 -*-
"""
Booth Eventos - núcleo (sin interfaz)
Configuración, idiomas, armado de hoja, cámara, impresión, respaldo y servidor web local.
"""
import json
import os
import re
import shutil
import socket
import sys
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from version import VERSION, GITHUB_REPO

IS_WIN = sys.platform.startswith("win")
FROZEN = getattr(sys, "frozen", False)
# carpeta del programa (se reemplaza en cada actualización)
APP_DIR = os.path.dirname(os.path.abspath(sys.executable if FROZEN else __file__))
# recursos incluidos en el programa (diseño de ejemplo)
RES_DIR = getattr(sys, "_MEIPASS", APP_DIR)
# datos de ESTA Surface: configuración y diseños (las actualizaciones nunca los tocan)
if IS_WIN:
    DATA_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "BoothEventos")
else:
    DATA_DIR = os.path.join(os.path.expanduser("~"), ".booth-eventos")
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
PLANTILLAS_DIR = os.path.join(DATA_DIR, "plantillas")


def init_data_dir():
    """Primera vez: crea la carpeta de datos, copia el diseño de ejemplo y migra config vieja."""
    os.makedirs(PLANTILLAS_DIR, exist_ok=True)
    src = os.path.join(RES_DIR, "plantillas")
    if os.path.isdir(src):
        for f in os.listdir(src):
            dst = os.path.join(PLANTILLAS_DIR, f)
            if not os.path.exists(dst):
                try:
                    shutil.copy2(os.path.join(src, f), dst)
                except Exception:
                    pass
    old = os.path.join(APP_DIR, "config.json")
    if not os.path.exists(CONFIG_PATH) and os.path.exists(old):
        try:
            shutil.copy2(old, CONFIG_PATH)
        except Exception:
            pass

# ----------------------------------------------------------------------------
# Configuración
# ----------------------------------------------------------------------------
DEFAULT_CONFIG = {
    "idioma": "es",                 # es | en
    "pin": "1234",
    "evento": "Mi Evento",
    "subtitulo": "",
    "plantilla": "ejemplo.jpg",           # relativo a la carpeta de diseños, o ruta completa
    "impresoras": ["", ""],         # nombres de impresora de Windows (Selphy 1, Selphy 2)
    "carpeta_salida": "",           # raíz en la microSD, ej. E:\\BoothEventos
    "camara_modo": "digicam",       # digicam | carpeta | prueba
    "digicam_url": "http://localhost:5513",
    "carpeta_camara": "",           # modo carpeta: donde EOS Utility guarda las fotos
    "cuenta": 3,                    # segundos de cuenta regresiva
    "segs_preview": 15,             # segundos que se muestra la hoja antes de volver a portada
    "espejo": True,                 # live view tipo espejo
    "copias": 1,
    "tv": False,
    "qr": False,
    "puerto": 8080,
    "wifi_ssid": "",
    "wifi_pass": "",
}


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg.update(json.load(f))
        except Exception:
            pass
    while len(cfg["impresoras"]) < 2:
        cfg["impresoras"].append("")
    return cfg


def save_config(cfg):
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = CONFIG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.replace(tmp, CONFIG_PATH)


def abs_path(p):
    if not p:
        return ""
    if os.path.isabs(p):
        return p
    p = p.replace("\\", "/")
    if p.startswith("plantillas/"):
        p = p[len("plantillas/"):]
    return os.path.join(PLANTILLAS_DIR, p)


# ----------------------------------------------------------------------------
# Idiomas
# ----------------------------------------------------------------------------
TEXTOS = {
    "es": {
        "iniciar": "INICIAR",
        "toca": "Toca para tomarte tu foto",
        "foto_de": "Foto {n} de {t}",
        "sonrie": "¡Sonríe!",
        "preparando": "Preparando tu foto…",
        "imprimiendo": "Imprimiendo…",
        "lista": "¡Tu foto está lista!",
        "recoge": "Recógela en la impresora",
        "reimprimir": "Reimprimir",
        "listo": "Listo",
        "volviendo": "Volviendo en {s}s",
        "error_camara": "No se pudo tomar la foto. Revisa la cámara.",
        "reintentar": "Reintentar",
        "cancelar": "Cancelar",
        "fotografo_dispara": "El fotógrafo dispara",
        "qr_wifi": "1. Conéctate al WiFi",
        "qr_foto": "2. Descarga tu foto",
        "pin": "PIN de configuración",
        "pin_mal": "PIN incorrecto",
        "sin_salida": "Configura la carpeta de la microSD",
        "poco_espacio": "Poco espacio en la microSD: {mb} MB",
        "sin_impresora": "No hay impresoras configuradas",
        "descargar": "Descargar foto",
        "tv_espera": "Las fotos aparecerán aquí",
    },
    "en": {
        "iniciar": "START",
        "toca": "Tap to take your photo",
        "foto_de": "Photo {n} of {t}",
        "sonrie": "Smile!",
        "preparando": "Preparing your photo…",
        "imprimiendo": "Printing…",
        "lista": "Your photo is ready!",
        "recoge": "Pick it up at the printer",
        "reimprimir": "Reprint",
        "listo": "Done",
        "volviendo": "Back in {s}s",
        "error_camara": "Couldn't take the photo. Check the camera.",
        "reintentar": "Retry",
        "cancelar": "Cancel",
        "fotografo_dispara": "Photographer takes the shot",
        "qr_wifi": "1. Join the WiFi",
        "qr_foto": "2. Download your photo",
        "pin": "Settings PIN",
        "pin_mal": "Wrong PIN",
        "sin_salida": "Set the microSD folder",
        "poco_espacio": "Low space on microSD: {mb} MB",
        "sin_impresora": "No printers configured",
        "descargar": "Download photo",
        "tv_espera": "Photos will appear here",
    },
}


def T(cfg, key, **kw):
    lang = cfg.get("idioma", "es")
    s = TEXTOS.get(lang, TEXTOS["es"]).get(key) or TEXTOS["es"].get(key, key)
    return s.format(**kw) if kw else s


# ----------------------------------------------------------------------------
# Plantilla y cuadros (los cuadros se guardan junto al diseño: diseño.jpg.json)
# ----------------------------------------------------------------------------
def default_slots():
    """Cuadrícula 2x2 genérica en coordenadas relativas (x, y, w, h)."""
    return [
        {"r": [0.06, 0.05, 0.42, 0.38], "foto": 0},
        {"r": [0.52, 0.05, 0.42, 0.38], "foto": 0},
        {"r": [0.06, 0.53, 0.42, 0.38], "foto": 1},
        {"r": [0.52, 0.53, 0.42, 0.38], "foto": 1},
    ]


def slots_path(template_path):
    return template_path + ".json"


def load_slots(template_path):
    p = slots_path(template_path)
    if os.path.exists(p):
        try:
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list) and len(data) >= 1:
                return data
        except Exception:
            pass
    return default_slots()


def save_slots(template_path, slots):
    with open(slots_path(template_path), "w", encoding="utf-8") as f:
        json.dump(slots, f, indent=2)


def has_saved_slots(template_path):
    return os.path.exists(slots_path(template_path))


def load_template(cfg):
    p = abs_path(cfg.get("plantilla", ""))
    if p and os.path.exists(p):
        img = Image.open(p)
        img = ImageOps.exif_transpose(img).convert("RGB")
        return img, p
    # sin diseño: hoja neutra 4x6 vertical
    return Image.new("RGB", (1200, 1800), (30, 30, 40)), ""


def accent_color(img):
    """Color promedio 'vivo' del diseño para botones de la portada."""
    small = img.resize((32, 32)).convert("RGB")
    px = list(small.getdata())
    # preferir pixeles saturados
    def sat(c):
        mx, mn = max(c), min(c)
        return (mx - mn) / (mx + 1)
    px.sort(key=sat, reverse=True)
    top = px[: max(1, len(px) // 5)]
    r = sum(c[0] for c in top) // len(top)
    g = sum(c[1] for c in top) // len(top)
    b = sum(c[2] for c in top) // len(top)
    lum = 0.3 * r + 0.59 * g + 0.11 * b
    if lum < 90:  # muy oscuro para un botón: aclarar
        k = 90 / max(lum, 1)
        k = min(k, 2.2)
        r, g, b = (min(255, int(c * k + 25)) for c in (r, g, b))
    return (r, g, b)


def portada_background(img, size):
    """Fondo de portada: el diseño ampliado, desenfocado y oscurecido."""
    W, H = size
    bg = ImageOps.fit(img, (W // 4, H // 4), Image.LANCZOS)
    bg = bg.filter(ImageFilter.GaussianBlur(6)).resize((W, H), Image.LANCZOS)
    dark = Image.new("RGB", (W, H), (0, 0, 0))
    return Image.blend(bg, dark, 0.45)


# ----------------------------------------------------------------------------
# Armado de la hoja
# ----------------------------------------------------------------------------
def compose_sheet(template, slots, photos):
    """Pega las fotos sobre el diseño. photos: lista de PIL Images (foto 1, foto 2)."""
    sheet = template.copy()
    W, H = sheet.size
    for s in slots:
        x, y, w, h = s["r"]
        idx = min(int(s.get("foto", 0)), len(photos) - 1)
        box = (int(round(x * W)), int(round(y * H)), int(round(w * W)), int(round(h * H)))
        if box[2] < 4 or box[3] < 4:
            continue
        ph = ImageOps.fit(photos[idx], (box[2], box[3]), Image.LANCZOS, centering=(0.5, 0.45))
        sheet.paste(ph, (box[0], box[1]))
    return sheet


def open_photo(path):
    img = Image.open(path)
    img = ImageOps.exif_transpose(img).convert("RGB")
    # reducir para trabajar rápido (la hoja 4x6 a 300 dpi no necesita más)
    img.thumbnail((2400, 2400), Image.LANCZOS)
    return img


def fake_photo(n):
    """Foto de prueba (modo sin cámara)."""
    img = Image.new("RGB", (1500, 1000), (40 + 60 * n, 90, 160 - 40 * n))
    d = ImageDraw.Draw(img)
    for i in range(0, 1500, 60):
        d.line([(i, 0), (i - 400, 1000)], fill=(255, 255, 255, 40), width=2)
    try:
        f = ImageFont.truetype("arial.ttf", 160)
    except Exception:
        f = ImageFont.load_default()
    d.text((560, 380), f"FOTO {n + 1}", fill="white", font=f)
    d.text((40, 900), datetime.now().strftime("%H:%M:%S"), fill="white")
    return img


# ----------------------------------------------------------------------------
# Respaldo en microSD
# ----------------------------------------------------------------------------
def slug(s):
    s = re.sub(r"[^\w\- ]+", "", s, flags=re.UNICODE).strip()
    return re.sub(r"\s+", "_", s) or "evento"


def event_dirs(cfg):
    root = cfg.get("carpeta_salida", "")
    if not root:
        return None
    base = os.path.join(root, slug(cfg.get("evento", "evento")))
    d = {
        "base": base,
        "originales": os.path.join(base, "originales"),
        "hojas": os.path.join(base, "hojas"),
        "camara": os.path.join(base, "camara"),
    }
    try:
        for p in d.values():
            os.makedirs(p, exist_ok=True)
    except Exception:
        return None
    return d


def free_mb(path):
    try:
        return shutil.disk_usage(path).free // (1024 * 1024)
    except Exception:
        return -1


def storage_status(cfg):
    """Regresa (ok, mensaje)."""
    root = cfg.get("carpeta_salida", "")
    if not root:
        return False, T(cfg, "sin_salida")
    drive = os.path.splitdrive(root)[0] + os.sep if IS_WIN else root
    if not os.path.exists(drive):
        return False, T(cfg, "sin_salida")
    mb = free_mb(drive)
    if 0 <= mb < 500:
        return False, T(cfg, "poco_espacio", mb=mb)
    return True, ""


def new_session_id():
    return datetime.now().strftime("%Y%m%d_%H%M%S")


# ----------------------------------------------------------------------------
# Cámara
# ----------------------------------------------------------------------------
IMG_EXT = (".jpg", ".jpeg")


def list_jpgs(folder):
    try:
        return {
            os.path.join(folder, f)
            for f in os.listdir(folder)
            if f.lower().endswith(IMG_EXT)
        }
    except Exception:
        return set()


def wait_new_file(folder, before, timeout=20.0):
    """Espera un JPG nuevo en la carpeta y que termine de escribirse."""
    t0 = time.time()
    while time.time() - t0 < timeout:
        new = list_jpgs(folder) - before
        if new:
            f = max(new, key=lambda p: os.path.getmtime(p))
            # esperar tamaño estable
            last = -1
            for _ in range(40):
                try:
                    sz = os.path.getsize(f)
                except OSError:
                    sz = -1
                if sz > 0 and sz == last:
                    try:
                        with Image.open(f) as im:
                            im.verify()
                        return f
                    except Exception:
                        pass
                last = sz
                time.sleep(0.15)
            return f
        time.sleep(0.15)
    return None


class DigiCam:
    """Control de cámara vía el servidor web de digiCamControl (Canon/Nikon por USB)."""

    def __init__(self, base_url):
        self.base = base_url.rstrip("/")

    def _get(self, path, timeout=3.0):
        with urllib.request.urlopen(self.base + path, timeout=timeout) as r:
            return r.read()

    def alive(self):
        try:
            self._get("/?slc=get&param1=camera&param2=", timeout=1.5)
            return True
        except Exception:
            return False

    def set_folder(self, folder):
        q = urllib.parse.quote(folder)
        try:
            self._get(f"/?slc=set&param1=session.folder&param2={q}")
        except Exception:
            pass

    def start_liveview(self):
        try:
            self._get("/?CMD=LiveViewWnd_Show")
        except Exception:
            pass

    def stop_liveview(self):
        try:
            self._get("/?CMD=LiveViewWnd_Hide")
        except Exception:
            pass

    def liveview_frame(self):
        return self._get("/liveview.jpg", timeout=1.0)

    def capture(self):
        self._get("/?slc=capture&param1=&param2=", timeout=10.0)


# ----------------------------------------------------------------------------
# Impresión (Windows, Selphy por USB)
# ----------------------------------------------------------------------------
PRINTER_BAD = 0x00000002 | 0x00000008 | 0x00000010 | 0x00000080 | 0x00400000  # error, atasco, sin papel, offline, puerta abierta


def list_printers():
    if not IS_WIN:
        return []
    import win32print
    flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
    return [p[2] for p in win32print.EnumPrinters(flags)]


def printer_state(name):
    """Regresa (ok, trabajos_en_cola)."""
    if not IS_WIN or not name:
        return False, 0
    import win32print
    try:
        h = win32print.OpenPrinter(name)
        try:
            info = win32print.GetPrinter(h, 2)
        finally:
            win32print.ClosePrinter(h)
        bad = (info["Status"] & PRINTER_BAD) or (info["Attributes"] & 0x400)  # WORK_OFFLINE
        return (not bad), int(info.get("cJobs", 0))
    except Exception:
        return False, 0


def print_image(printer, img, copies=1, doc="Booth Eventos"):
    """Imprime la imagen llenando toda el área imprimible (configurar la Selphy sin bordes)."""
    import win32con
    import win32ui
    from PIL import ImageWin

    hdc = win32ui.CreateDC()
    hdc.CreatePrinterDC(printer)
    try:
        pw = hdc.GetDeviceCaps(win32con.HORZRES)
        ph = hdc.GetDeviceCaps(win32con.VERTRES)
        im = img
        # girar si la orientación de la hoja no coincide con la del papel
        if (im.width > im.height) != (pw > ph):
            im = im.rotate(90, expand=True)
        # llenar (cover) el área imprimible
        sc = max(pw / im.width, ph / im.height)
        dw, dh = int(im.width * sc), int(im.height * sc)
        x0, y0 = (pw - dw) // 2, (ph - dh) // 2
        dib = ImageWin.Dib(im)
        for _ in range(max(1, int(copies))):
            hdc.StartDoc(doc)
            hdc.StartPage()
            dib.draw(hdc.GetHandleOutput(), (x0, y0, x0 + dw, y0 + dh))
            hdc.EndPage()
            hdc.EndDoc()
    finally:
        hdc.DeleteDC()


class PrinterPool:
    """Reparte las hojas entre las Selphy: la más desocupada; empate = turno alternado."""

    def __init__(self):
        self._turn = 0
        self._lock = threading.Lock()

    def pick(self, names):
        names = [n for n in names if n]
        if not names:
            return None
        with self._lock:
            states = []
            for i, n in enumerate(names):
                ok, jobs = printer_state(n)
                states.append((ok, jobs, i, n))
            good = [s for s in states if s[0]] or states  # si todas reportan error, intentar igual
            min_jobs = min(s[1] for s in good)
            cands = [s for s in good if s[1] == min_jobs]
            order = sorted(cands, key=lambda s: (s[2] - self._turn) % len(names))
            chosen = order[0]
            self._turn = (chosen[2] + 1) % len(names)
            return chosen[3]


# ----------------------------------------------------------------------------
# Red local: TV y descarga por QR
# ----------------------------------------------------------------------------
def local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))  # no envía nada; solo elige la interfaz
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


TV_HTML = """<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Booth TV</title>
<style>
html,body{margin:0;height:100%;background:#000;overflow:hidden;font-family:Segoe UI,Arial,sans-serif}
#bg{position:fixed;inset:-40px;background-size:cover;background-position:center;filter:blur(30px) brightness(.45);transition:background-image 1s}
#stage{position:fixed;inset:0;display:flex;align-items:center;justify-content:center}
#stage img{max-height:92vh;max-width:92vw;box-shadow:0 20px 60px rgba(0,0,0,.6);border-radius:6px;opacity:0;transform:scale(.97);transition:opacity .9s,transform .9s}
#stage img.on{opacity:1;transform:scale(1)}
#tit{position:fixed;left:0;right:0;bottom:3vh;text-align:center;color:#fff;font-size:3.2vh;letter-spacing:.3em;text-transform:uppercase;opacity:.85}
#wait{color:#fff;font-size:4vh;opacity:.7}
</style></head><body>
<div id="bg"></div><div id="stage"><div id="wait">__WAIT__</div></div><div id="tit">__EVENT__</div>
<script>
let list=[],i=0,shownNewest=null;
const stage=document.getElementById('stage'),bg=document.getElementById('bg');
function show(src){const im=new Image();im.onload=()=>{stage.innerHTML='';stage.appendChild(im);bg.style.backgroundImage='url('+src+')';requestAnimationFrame(()=>im.classList.add('on'));};im.src=src;}
async function poll(){try{const r=await fetch('/api/hojas');const j=await r.json();
 if(j.length&&j[0]!==shownNewest){shownNewest=j[0];list=j;i=0;show('/h/'+j[0]);return;}list=j;}catch(e){}}
function next(){if(!list.length)return;i=(i+1)%Math.min(list.length,30);show('/h/'+list[i]);}
setInterval(poll,2500);setInterval(next,7000);poll();
</script></body></html>"""

DL_HTML = """<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__EVENT__</title>
<style>body{margin:0;background:#111;color:#fff;font-family:-apple-system,Segoe UI,Arial,sans-serif;text-align:center}
h1{font-weight:300;letter-spacing:.15em;margin:22px 10px 6px;font-size:22px}
img{width:92%;max-width:520px;border-radius:8px;margin:14px 0;box-shadow:0 10px 30px rgba(0,0,0,.5)}
a{display:inline-block;background:#fff;color:#111;padding:16px 34px;border-radius:40px;text-decoration:none;font-weight:600;font-size:18px;margin-bottom:30px}</style>
</head><body><h1>__EVENT__</h1><img src="/h/__FILE__"><br><a href="/h/__FILE__" download="__FILE__">__BTN__</a></body></html>"""


class WebServer:
    def __init__(self, cfg_getter, hojas_dir_getter):
        self.cfg = cfg_getter
        self.hojas_dir = hojas_dir_getter
        self.httpd = None
        self.thread = None
        self.port = None

    def running(self):
        return self.httpd is not None

    def start(self, port):
        if self.httpd and self.port == port:
            return True
        self.stop()
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, code, body, ctype):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                cfg = outer.cfg()
                path = urllib.parse.unquote(self.path.split("?")[0])
                d = outer.hojas_dir()
                ev = (cfg.get("evento", "") + "  " + cfg.get("subtitulo", "")).strip()
                if path in ("/", "/tv"):
                    html = TV_HTML.replace("__EVENT__", ev).replace("__WAIT__", T(cfg, "tv_espera"))
                    return self._send(200, html.encode("utf-8"), "text/html; charset=utf-8")
                if path == "/api/hojas":
                    files = []
                    if d and os.path.isdir(d):
                        files = sorted(
                            (f for f in os.listdir(d) if f.lower().endswith(IMG_EXT)),
                            reverse=True,
                        )
                    return self._send(200, json.dumps(files).encode(), "application/json")
                m = re.fullmatch(r"/(h|d)/([\w\-]+\.jpe?g)", path)
                if m and d:
                    f = os.path.join(d, m.group(2))
                    if not os.path.isfile(f):
                        return self._send(404, b"no", "text/plain")
                    if m.group(1) == "d":
                        html = (DL_HTML.replace("__EVENT__", ev)
                                .replace("__FILE__", m.group(2))
                                .replace("__BTN__", T(cfg, "descargar")))
                        return self._send(200, html.encode("utf-8"), "text/html; charset=utf-8")
                    with open(f, "rb") as fh:
                        return self._send(200, fh.read(), "image/jpeg")
                return self._send(404, b"not found", "text/plain")

        try:
            self.httpd = ThreadingHTTPServer(("0.0.0.0", int(port)), H)
        except OSError:
            self.httpd = None
            return False
        self.port = port
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        return True

    def stop(self):
        if self.httpd:
            try:
                self.httpd.shutdown()
                self.httpd.server_close()
            except Exception:
                pass
        self.httpd = None


def make_qr(data, px=360):
    import qrcode
    q = qrcode.QRCode(border=2, box_size=10)
    q.add_data(data)
    q.make(fit=True)
    img = q.make_image(fill_color="black", back_color="white").convert("RGB")
    return img.resize((px, px), Image.NEAREST)


def wifi_qr_text(ssid, password):
    def esc(s):
        return re.sub(r'([\\;,:"])', r"\\\1", s)
    if password:
        return f"WIFI:T:WPA;S:{esc(ssid)};P:{esc(password)};;"
    return f"WIFI:T:nopass;S:{esc(ssid)};;"


# ----------------------------------------------------------------------------
# Actualizaciones (GitHub Releases)
# ----------------------------------------------------------------------------
def _ver_tuple(v):
    nums = re.findall(r"\d+", v or "")
    return tuple(int(n) for n in nums[:3]) + (0,) * (3 - len(nums[:3]))


def check_update(timeout=6.0):
    """Regresa dict {version, url, notas} si hay versión nueva publicada; None si no o sin internet."""
    req = urllib.request.Request(
        f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "BoothEventos"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    tag = data.get("tag_name", "")
    if _ver_tuple(tag) <= _ver_tuple(VERSION):
        return None
    for a in data.get("assets", []):
        if a.get("name", "").lower().endswith(".exe"):
            return {"version": tag.lstrip("vV"), "url": a["browser_download_url"],
                    "notas": (data.get("body") or "")[:400]}
    return None


def download_update(url, progress=None):
    import tempfile
    dst = os.path.join(tempfile.gettempdir(), "BoothEventos-Setup.exe")
    req = urllib.request.Request(url, headers={"User-Agent": "BoothEventos"})
    with urllib.request.urlopen(req, timeout=30) as r, open(dst, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = r.read(256 * 1024)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if progress and total:
                progress(int(done * 100 / total))
    return dst


def run_installer(path):
    """Lanza el instalador en modo silencioso; el instalador cierra y vuelve a abrir la app."""
    import subprocess
    subprocess.Popen([path, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"],
                     close_fds=True)
