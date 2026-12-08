# -*- coding: utf-8 -*-
"""
Booth Eventos - generador de diseños 4x6 (1200x1800, 300 dpi) sin internet.
Estilos: elegante, brillos, floral, minimalista, graduacion.
Los cuadros de las fotos salen ya colocados (no hay que calibrar).
"""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import core

W, H = 1200, 1800

ESTILOS = {
    "elegante": "Elegante",
    "brillos": "Brillos",
    "floral": "Floral",
    "minimalista": "Minimalista",
    "graduacion": "Graduación",
}

# fondo1, fondo2, acento, texto
PALETAS = {
    "Azul rey y dorado": ("#0b1f6b", "#1e3fae", "#d9b45a", "#ffffff"),
    "Rosa y oro": ("#f4c9d4", "#e79ab0", "#c9a14a", "#5a1f33"),
    "Negro y plata": ("#0d0d0f", "#2a2a30", "#c9ccd3", "#ffffff"),
    "Blanco y dorado": ("#fbf7ef", "#efe5d2", "#b8913f", "#4a3a1e"),
    "Lila y plata": ("#cdb8e8", "#9c7fd0", "#eceaf2", "#ffffff"),
    "Verde esmeralda y oro": ("#0d3b2e", "#1d6b52", "#d4b062", "#ffffff"),
    "Rojo vino y oro": ("#4a0d1a", "#7d1a2e", "#d8b25c", "#ffffff"),
    "Azul cielo y blanco": ("#cfe6f7", "#9ccbee", "#ffffff", "#1d3d5c"),
    "Durazno y crema": ("#fbe1cf", "#f5bf9c", "#fffaf2", "#6b3a1e"),
    "Graduación negro y oro": ("#111214", "#24262b", "#d6b35a", "#ffffff"),
}

FUENTES = {
    "Great Vibes (manuscrita)": ("GreatVibes-Regular.ttf", None),
    "Dancing Script (manuscrita)": ("DancingScript.ttf", "Bold"),
    "Playfair (elegante)": ("PlayfairDisplay.ttf", "Italic") ,
    "Cinzel (clásica)": ("Cinzel.ttf", "Bold"),
    "Montserrat (moderna)": ("Montserrat.ttf", "SemiBold"),
}

# 2x2: foto 1 arriba (x2), foto 2 abajo (x2); debajo de cada cuadro va el nombre
SLOTS = [
    {"r": [0.065, 0.045, 0.41, 0.335], "foto": 0},
    {"r": [0.525, 0.045, 0.41, 0.335], "foto": 0},
    {"r": [0.065, 0.525, 0.41, 0.335], "foto": 1},
    {"r": [0.525, 0.525, 0.41, 0.335], "foto": 1},
]


def fuentes_dir():
    return os.path.join(core.RES_DIR, "fuentes")


def font(nombre, size):
    fname, var = FUENTES.get(nombre, FUENTES["Great Vibes (manuscrita)"])
    path = os.path.join(fuentes_dir(), fname)
    try:
        f = ImageFont.truetype(path, size)
        if var:
            try:
                f.set_variation_by_name(var)
            except Exception:
                pass
        return f
    except Exception:
        return ImageFont.load_default()


def font_sans(size, weight="Medium"):
    try:
        f = ImageFont.truetype(os.path.join(fuentes_dir(), "Montserrat.ttf"), size)
        try:
            f.set_variation_by_name(weight)
        except Exception:
            pass
        return f
    except Exception:
        return ImageFont.load_default()


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def lum(c):
    return 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]


def gradient(c1, c2, diagonal=True):
    """Degradado suave (se calcula chico y se amplía)."""
    sw, sh = 60, 90
    g = Image.new("RGB", (sw, sh))
    px = g.load()
    for y in range(sh):
        for x in range(sw):
            t = ((x / sw) * 0.35 + (y / sh) * 0.65) if diagonal else y / sh
            px[x, y] = mix(c1, c2, t)
    return g.resize((W, H), Image.BICUBIC)


def slot_boxes():
    out = []
    for s in SLOTS:
        x, y, w, h = s["r"]
        out.append((int(x * W), int(y * H), int((x + w) * W), int((y + h) * H)))
    return out


def fit_text(draw, text, font_name, max_w, start):
    size = start
    while size > 20:
        f = font(font_name, size)
        if draw.textlength(text, font=f) <= max_w:
            return f
        size -= 4
    return font(font_name, size)


# ---------------------------------------------------------------- adornos
def _libre(x, y, pad=0):
    """True si el punto no cae sobre un cuadro de foto ni sobre los textos."""
    for (x0, y0, x1, y1) in slot_boxes():
        if x0 - 20 - pad <= x <= x1 + 20 + pad and y0 - 20 - pad <= y <= y1 + 150 + pad:
            return False
    return True


def rand_pt(rnd, pad=0, tries=30):
    for _ in range(tries):
        x, y = rnd.uniform(0, W), rnd.uniform(0, H)
        if _libre(x, y, pad):
            return x, y
    return -100, -100


def sparkle(d, cx, cy, r, color, width=2):
    """Destello de 4 puntas."""
    pts = [(cx, cy - r), (cx + r * 0.18, cy - r * 0.18), (cx + r, cy), (cx + r * 0.18, cy + r * 0.18),
           (cx, cy + r), (cx - r * 0.18, cy + r * 0.18), (cx - r, cy), (cx - r * 0.18, cy - r * 0.18)]
    d.polygon(pts, fill=color)


def veins(layer, color, rnd, n=7):
    d = ImageDraw.Draw(layer)
    for _ in range(n):
        x, y = rnd.uniform(-100, W), rnd.uniform(0, H)
        ang = rnd.uniform(0, math.tau)
        pts = []
        for _ in range(40):
            pts.append((x, y))
            ang += rnd.uniform(-0.35, 0.35)
            step = rnd.uniform(15, 40)
            x += math.cos(ang) * step
            y += math.sin(ang) * step
        d.line(pts, fill=color + (200,), width=rnd.choice([2, 3, 4]), joint="curve")


def flower(d, cx, cy, r, petal, center, rnd, petals=6):
    rot = rnd.uniform(0, math.tau)
    for i in range(petals):
        a = rot + i * math.tau / petals
        px, py = cx + math.cos(a) * r * 0.55, cy + math.sin(a) * r * 0.55
        d.ellipse([px - r * 0.48, py - r * 0.48, px + r * 0.48, py + r * 0.48], fill=petal)
    d.ellipse([cx - r * 0.28, cy - r * 0.28, cx + r * 0.28, cy + r * 0.28], fill=center)


def leaf(d, cx, cy, length, ang, color):
    pts = []
    for i in range(21):
        t = i / 20
        w = math.sin(t * math.pi) * length * 0.22
        pts.append((t * length, w))
    for i in range(20, -1, -1):
        t = i / 20
        w = math.sin(t * math.pi) * length * 0.22
        pts.append((t * length, -w))
    ca, sa = math.cos(ang), math.sin(ang)
    d.polygon([(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts], fill=color)


def mortarboard(d, cx, cy, s, color, tassel):
    top = [(cx, cy - s * 0.35), (cx + s, cy), (cx, cy + s * 0.35), (cx - s, cy)]
    d.polygon(top, fill=color)
    d.polygon([(cx - s * 0.55, cy + s * 0.18), (cx + s * 0.55, cy + s * 0.18),
               (cx + s * 0.5, cy + s * 0.62), (cx - s * 0.5, cy + s * 0.62)], fill=color)
    d.line([(cx, cy), (cx + s * 0.75, cy + s * 0.1), (cx + s * 0.75, cy + s * 0.75)], fill=tassel, width=max(2, int(s * 0.06)))
    d.ellipse([cx + s * 0.68, cy + s * 0.7, cx + s * 0.82, cy + s * 0.95], fill=tassel)


# ---------------------------------------------------------------- render
def render(spec):
    """spec: estilo, paleta, nombre, fecha, frase, fuente. Regresa PIL Image 1200x1800."""
    estilo = spec.get("estilo", "elegante")
    bg1, bg2, acc, txt = (hex2rgb(c) for c in PALETAS.get(spec.get("paleta"), PALETAS["Azul rey y dorado"]))
    if spec.get("colores"):  # colores personalizados opcionales
        try:
            bg1, bg2, acc, txt = (hex2rgb(c) for c in spec["colores"])
        except Exception:
            pass
    nombre = spec.get("nombre", "").strip() or "Mi Evento"
    fecha = spec.get("fecha", "").strip()
    frase = spec.get("frase", "").strip()
    fname = spec.get("fuente", "Great Vibes (manuscrita)")
    rnd = random.Random(spec.get("semilla", 7))

    img = gradient(bg1, bg2)
    over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    boxes = slot_boxes()

    if estilo == "brillos":
        veins(over, acc, rnd, n=9)
        for _ in range(900):
            x, y = rnd.uniform(0, W), rnd.uniform(0, H)
            r = rnd.choice([1, 1, 1, 2, 2, 3])
            a = rnd.randint(80, 230)
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, a) if rnd.random() < 0.5 else acc + (a,))
        for _ in range(26):
            x, y = rand_pt(rnd, 20)
            sparkle(d, x, y, rnd.uniform(10, 30), (255, 255, 255, 230))
    elif estilo == "elegante":
        m = 26
        d.rectangle([m, m, W - m, H - m], outline=acc + (255,), width=3)
        d.rectangle([m + 12, m + 12, W - m - 12, H - m - 12], outline=acc + (150,), width=1)
        for (cx, cy) in [(m, m), (W - m, m), (m, H - m), (W - m, H - m)]:
            d.ellipse([cx - 9, cy - 9, cx + 9, cy + 9], fill=acc + (255,))
        for _ in range(40):
            x, y = rand_pt(rnd)
            sparkle(d, x, y, rnd.uniform(4, 10), acc + (180,))
    elif estilo == "floral":
        petal = mix(bg1, (255, 255, 255), 0.55) + (230,)
        petal2 = mix(bg2, acc, 0.35) + (230,)
        green = mix((70, 120, 80), bg2, 0.25) + (220,)
        corners = [(0, 0), (W, 0), (0, H), (W, H), (0, H * 0.48), (W, H * 0.48)]
        for (cx, cy) in corners:
            for _ in range(5):
                leaf(d, cx + rnd.uniform(-60, 60), cy + rnd.uniform(-60, 60), rnd.uniform(110, 170),
                     rnd.uniform(0, math.tau), green)
            for _ in range(4):
                flower(d, cx + rnd.uniform(-90, 90), cy + rnd.uniform(-90, 90), rnd.uniform(45, 80),
                       rnd.choice([petal, petal2]), acc + (255,), rnd, petals=rnd.choice([5, 6]))
    elif estilo == "minimalista":
        img = Image.new("RGB", (W, H), mix(bg1, (255, 255, 255), 0.0))
        d.line([(80, H * 0.475), (W - 80, H * 0.475)], fill=acc + (160,), width=2)
        d.line([(80, H * 0.955), (W - 80, H * 0.955)], fill=acc + (160,), width=2)
    elif estilo == "graduacion":
        for _ in range(60):
            x, y = rand_pt(rnd)
            sparkle(d, x, y, rnd.uniform(4, 14), acc + (rnd.randint(120, 230),))
        d.rectangle([20, 20, W - 20, H - 20], outline=acc + (200,), width=4)

    # marcos de los cuadros
    for (x0, y0, x1, y1) in boxes:
        if estilo == "minimalista":
            d.rectangle([x0 - 6, y0 - 6, x1 + 6, y1 + 6], outline=acc + (200,), width=2)
        else:
            d.rectangle([x0 - 10, y0 - 10, x1 + 10, y1 + 10], outline=acc + (255,), width=4)
            d.rectangle([x0 - 4, y0 - 4, x1 + 4, y1 + 4], fill=(255, 255, 255, 40))
        d.rectangle([x0, y0, x1, y1], fill=mix(bg1, (0, 0, 0), 0.3) + (255,))

    if estilo == "graduacion":
        for yb in (boxes[0][3], boxes[2][3]):
            mortarboard(d, W / 2, yb + 50, 24, acc + (255,), acc + (255,))
    img = Image.alpha_composite(img.convert("RGBA"), over)
    d = ImageDraw.Draw(img)

    # textos debajo de cada cuadro
    for (x0, y0, x1, y1) in boxes:
        cw = x1 - x0
        cx = (x0 + x1) / 2
        f1 = fit_text(d, nombre, fname, cw - 10, 74)
        ty = y1 + 22
        shadow = (0, 0, 0, 90) if lum(txt) > 140 else (255, 255, 255, 90)
        d.text((cx + 2, ty + 3), nombre, font=f1, fill=shadow, anchor="ma")
        d.text((cx, ty), nombre, font=f1, fill=txt + (255,), anchor="ma")
        nb = d.textbbox((cx, ty), nombre, font=f1, anchor="ma")
        y2 = nb[3] + 8
        if fecha:
            f2 = font_sans(28, "SemiBold")
            sp = " ".join(fecha.upper()) if len(fecha) <= 14 else fecha.upper()
            d.text((cx, y2), sp, font=f2, fill=txt + (235,), anchor="ma")
            y2 = d.textbbox((cx, y2), sp, font=f2, anchor="ma")[3] + 6
        if frase:
            f3 = font_sans(22, "Medium")
            d.text((cx, y2), frase, font=f3, fill=txt + (210,), anchor="ma")

    return img.convert("RGB")


def default_spec():
    return {"estilo": "brillos", "paleta": "Azul rey y dorado", "nombre": "", "fecha": "",
            "frase": "", "fuente": "Great Vibes (manuscrita)", "semilla": 7}
