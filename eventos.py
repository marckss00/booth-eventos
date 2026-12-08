# -*- coding: utf-8 -*-
"""
Booth Eventos - archivos de evento (.booth)

Un .booth es un zip con:
  evento.json   nombre, fecha, frase, idioma, cuadros, receta del diseño (si se generó)
  diseno.jpg    la hoja 4x6 sin fotos
  vista.jpg     miniatura con fotos de ejemplo (para listas y avisos)
"""
import hashlib
import io
import json
import os
import shutil
import time
import uuid
import zipfile

from PIL import Image

import core

EXT = ".booth"
FORMATO = 1


def eventos_dir():
    d = os.path.join(core.DATA_DIR, "eventos")
    os.makedirs(d, exist_ok=True)
    return d


def known_folder(name):
    """Documentos / Descargas reales de Windows (aunque estén movidos a OneDrive u otro disco)."""
    fallback = os.path.join(os.path.expanduser("~"), name)
    if not core.IS_WIN:
        return fallback
    try:
        import ctypes
        from ctypes import wintypes
        guids = {"Documents": "{FDD39AD0-238F-46AF-ADB4-6C85480369C7}",
                 "Downloads": "{374DE290-123F-4565-9164-39C4925E467B}"}

        class GUID(ctypes.Structure):
            _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                        ("Data3", wintypes.WORD), ("Data4", wintypes.BYTE * 8)]
        g = GUID()
        ctypes.oledll.ole32.CLSIDFromString(guids[name], ctypes.byref(g))
        p = ctypes.c_wchar_p()
        ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(p))
        path = p.value
        ctypes.windll.ole32.CoTaskMemFree(p)
        return path or fallback
    except Exception:
        return fallback


def preparados_dir():
    """Carpeta donde el modo Preparar guarda los .booth (Documentos\\Booth Eventos)."""
    base = known_folder("Documents")
    if not os.path.isdir(base):
        base = os.path.expanduser("~")
    d = os.path.join(base, "Booth Eventos")
    os.makedirs(d, exist_ok=True)
    return d


def safe_name(s):
    s = "".join(c for c in s if c.isalnum() or c in " -_").strip()
    return s or "evento"


# ---------------------------------------------------------------- escribir / leer
def pack(path, info, design_img, preview_img=None):
    """info: dict con id, nombre, fecha, frase, idioma, slots, spec (opcional)."""
    info = dict(info)
    info.setdefault("id", uuid.uuid4().hex[:12])
    info["formato"] = FORMATO
    info["guardado"] = time.strftime("%Y-%m-%d %H:%M")
    info["app"] = core.VERSION
    tmp = path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("evento.json", json.dumps(info, ensure_ascii=False, indent=2))
        b = io.BytesIO()
        design_img.convert("RGB").save(b, "JPEG", quality=95, dpi=(300, 300))
        z.writestr("diseno.jpg", b.getvalue())
        if preview_img is not None:
            p = preview_img.convert("RGB").copy()
            p.thumbnail((600, 900))
            b = io.BytesIO()
            p.save(b, "JPEG", quality=85)
            z.writestr("vista.jpg", b.getvalue())
    os.replace(tmp, path)
    return info


def read_info(path):
    with zipfile.ZipFile(path) as z:
        info = json.loads(z.read("evento.json").decode("utf-8"))
        prev = z.read("vista.jpg") if "vista.jpg" in z.namelist() else None
    return info, prev


def read_design(path):
    with zipfile.ZipFile(path) as z:
        return Image.open(io.BytesIO(z.read("diseno.jpg"))).convert("RGB")


def file_hash(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------- importar en la Surface
def import_booth(path):
    """Copia el evento a la Surface. Mismo id = se actualiza. Regresa info con 'plantilla_abs'."""
    info, prev = read_info(path)
    eid = safe_name(str(info.get("id", "")))[:24] or uuid.uuid4().hex[:12]
    folder = os.path.join(eventos_dir(), eid)
    os.makedirs(folder, exist_ok=True)
    with zipfile.ZipFile(path) as z:
        with open(os.path.join(folder, "diseno.jpg"), "wb") as f:
            f.write(z.read("diseno.jpg"))
        if prev:
            with open(os.path.join(folder, "vista.jpg"), "wb") as f:
                f.write(prev)
    tpl = os.path.join(folder, "diseno.jpg")
    core.save_slots(tpl, info.get("slots") or core.default_slots())
    with open(os.path.join(folder, "evento.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)
    info["plantilla_abs"] = tpl
    info["carpeta"] = folder
    return info


def list_imported():
    out = []
    root = eventos_dir()
    for d in sorted(os.listdir(root)):
        p = os.path.join(root, d, "evento.json")
        if os.path.isfile(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    info = json.load(f)
                info["plantilla_abs"] = os.path.join(root, d, "diseno.jpg")
                info["carpeta"] = os.path.join(root, d)
                out.append(info)
            except Exception:
                pass
    out.sort(key=lambda i: i.get("guardado", ""), reverse=True)
    return out


def apply_event(cfg, info):
    cfg["plantilla"] = info["plantilla_abs"]
    cfg["evento"] = info.get("nombre", cfg.get("evento", ""))
    cfg["subtitulo"] = info.get("fecha", "")
    if info.get("idioma") in ("es", "en"):
        cfg["idioma"] = info["idioma"]
    cfg["evento_id"] = info.get("id", "")
    return cfg


# ---------------------------------------------------------------- vigilar Descargas y microSD
def watch_dirs(cfg):
    dirs = [known_folder("Downloads")]
    root = cfg.get("carpeta_salida", "")
    if root:
        dirs.append(root)
        drive = os.path.splitdrive(root)[0]
        if drive:
            dirs.append(drive + os.sep)
    seen, out = set(), []
    for d in dirs:
        k = os.path.normcase(os.path.abspath(d))
        if k not in seen and os.path.isdir(d):
            seen.add(k)
            out.append(d)
    return out


def scan_new(cfg):
    """Regresa lista de (ruta, hash) de .booth que esta Surface aún no ha visto."""
    vistos = set(cfg.get("booth_vistos", []))
    found = []
    for d in watch_dirs(cfg):
        try:
            names = os.listdir(d)
        except Exception:
            continue
        for n in names:
            if not n.lower().endswith(EXT):
                continue
            p = os.path.join(d, n)
            try:
                if time.time() - os.path.getmtime(p) < 2:  # todavía se está descargando
                    continue
                h = file_hash(p)
            except Exception:
                continue
            if h not in vistos:
                found.append((p, h))
    return found


def mark_seen(cfg, h):
    v = list(cfg.get("booth_vistos", []))
    if h not in v:
        v.append(h)
    cfg["booth_vistos"] = v[-300:]
