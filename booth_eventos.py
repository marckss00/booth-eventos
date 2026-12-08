# -*- coding: utf-8 -*-
"""
Booth Eventos - photobooth sencillo para Windows (Surface)
Portada con el diseño del evento -> 2 fotos con cuenta regresiva -> hoja 4x6 (foto 1 x2, foto 2 x2)
-> impresión repartida entre 2 Selphy -> respaldo en microSD. Opcional: TV y descarga por QR en red local.
"""
import os
import shutil
import sys
import time
import traceback

from PySide6.QtCore import (QObject, QPointF, QRectF, QRunnable, Qt, QThread,
                            QThreadPool, QTimer, Signal)
from PySide6.QtGui import (QBrush, QColor, QFont, QImage, QLinearGradient,
                           QPainter, QPainterPath, QPen, QPixmap)
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog,
                               QFileDialog, QFormLayout, QGraphicsRectItem,
                               QGraphicsScene, QGraphicsView, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QMainWindow,
                               QMessageBox, QPushButton, QScrollArea,
                               QSpinBox, QStackedWidget, QVBoxLayout, QWidget)

import core
from core import T

APP_NAME = "Booth Eventos"
SHOTS = 2


# ----------------------------------------------------------------------------
# utilidades
# ----------------------------------------------------------------------------
def pil2qimage(img):
    img = img.convert("RGB")
    data = img.tobytes("raw", "RGB")
    return QImage(data, img.width, img.height, 3 * img.width, QImage.Format_RGB888).copy()


def pil2pix(img):
    return QPixmap.fromImage(pil2qimage(img))


def cover_rect(src_w, src_h, dst: QRectF):
    sc = max(dst.width() / src_w, dst.height() / src_h)
    w, h = src_w * sc, src_h * sc
    return QRectF(dst.center().x() - w / 2, dst.center().y() - h / 2, w, h)


def contain_rect(src_w, src_h, dst: QRectF):
    sc = min(dst.width() / src_w, dst.height() / src_h)
    w, h = src_w * sc, src_h * sc
    return QRectF(dst.center().x() - w / 2, dst.center().y() - h / 2, w, h)


BTN_CSS = """
QPushButton {{ background:{bg}; color:{fg}; border:none; border-radius:{r}px;
  font-size:{fs}px; font-weight:600; padding:14px 34px; }}
QPushButton:pressed {{ background:{bgp}; }}
"""


def style_btn(btn, bg="#ffffff", fg="#111111", fs=26, r=34, bgp="#dddddd"):
    btn.setStyleSheet(BTN_CSS.format(bg=bg, fg=fg, fs=fs, r=r, bgp=bgp))
    btn.setCursor(Qt.PointingHandCursor)


class WorkerSignals(QObject):
    done = Signal(object)
    error = Signal(str)


class Worker(QRunnable):
    def __init__(self, fn, *a, **kw):
        super().__init__()
        self.fn, self.a, self.kw = fn, a, kw
        self.s = WorkerSignals()

    def run(self):
        try:
            r = self.fn(*self.a, **self.kw)
            self.s.done.emit(r)
        except Exception as e:
            traceback.print_exc()
            self.s.error.emit(str(e))


# ----------------------------------------------------------------------------
# Live view (digiCamControl)
# ----------------------------------------------------------------------------
class LiveView(QThread):
    frame = Signal(QImage)

    def __init__(self, cam):
        super().__init__()
        self.cam = cam
        self.active = False
        self.paused = False
        self._stop = False

    def run(self):
        while not self._stop:
            if self.active and not self.paused and self.cam is not None:
                try:
                    data = self.cam.liveview_frame()
                    img = QImage.fromData(data)
                    if not img.isNull():
                        self.frame.emit(img)
                    time.sleep(0.05)
                except Exception:
                    time.sleep(0.5)
            else:
                time.sleep(0.1)

    def stop(self):
        self._stop = True
        self.wait(1500)


# ----------------------------------------------------------------------------
# Pantallas
# ----------------------------------------------------------------------------
class Portada(QWidget):
    start = Signal()
    secret = Signal()

    def __init__(self, app):
        super().__init__()
        self.app = app
        self._bg = None
        self._bg_size = None
        self._taps = []
        self.btn = QPushButton(self)
        self.btn.clicked.connect(self.start.emit)
        self.status = ""

    def refresh(self):
        self._bg = None
        cfg = self.app.cfg
        r, g, b = self.app.accent
        lum = 0.3 * r + 0.59 * g + 0.11 * b
        fg = "#111111" if lum > 150 else "#ffffff"
        bgp = QColor(r, g, b).darker(130).name()
        style_btn(self.btn, bg=QColor(r, g, b).name(), fg=fg, fs=40, r=48, bgp=bgp)
        self.btn.setText("  " + T(cfg, "iniciar") + "  ")
        self.btn.adjustSize()
        self._place_btn()
        self.update()

    def _place_btn(self):
        w, h = self.width(), self.height()
        bw = max(self.btn.sizeHint().width(), 320)
        bh = 96
        if w >= h:  # horizontal: diseño a la izquierda, texto/botón a la derecha
            cx = int(w * 0.70)
            self.btn.setGeometry(cx - bw // 2, int(h * 0.66), bw, bh)
        else:
            self.btn.setGeometry(w // 2 - bw // 2, int(h * 0.84), bw, bh)

    def resizeEvent(self, e):
        self._place_btn()
        self._bg = None

    def mousePressEvent(self, e):
        # 5 toques en la esquina superior derecha = configuración
        if e.position().x() > self.width() - 120 and e.position().y() < 120:
            now = time.time()
            self._taps = [t for t in self._taps if now - t < 3] + [now]
            if len(self._taps) >= 5:
                self._taps = []
                self.secret.emit()
            return
        self.start.emit()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        tpl = self.app.template
        if self._bg is None or self._bg_size != (w, h):
            self._bg = pil2pix(core.portada_background(tpl, (max(w, 64), max(h, 64))))
            self._bg_size = (w, h)
        p.drawPixmap(0, 0, self._bg)

        cfg = self.app.cfg
        tpix = self.app.template_pix
        if w >= h:
            card_area = QRectF(w * 0.06, h * 0.08, w * 0.40, h * 0.84)
            text_cx = w * 0.70
            title_y = h * 0.30
        else:
            card_area = QRectF(w * 0.15, h * 0.32, w * 0.70, h * 0.44)
            text_cx = w * 0.5
            title_y = h * 0.08
        r = contain_rect(tpix.width(), tpix.height(), card_area)
        # sombra
        p.setPen(Qt.NoPen)
        for i in range(12, 0, -2):
            p.setBrush(QColor(0, 0, 0, 14))
            p.drawRoundedRect(r.adjusted(-i, -i + 8, i, i + 8), 10, 10)
        path = QPainterPath()
        path.addRoundedRect(r, 6, 6)
        p.setClipPath(path)
        p.drawPixmap(r, tpix, QRectF(tpix.rect()))
        p.setClipping(False)

        # títulos
        p.setPen(QColor(255, 255, 255))
        f = QFont("Segoe Script", int(min(w, h) * 0.075))
        f.setItalic(True)
        p.setFont(f)
        tw = w * 0.48 if w >= h else w * 0.9
        p.drawText(QRectF(text_cx - tw / 2, title_y, tw, h * 0.18), Qt.AlignCenter | Qt.TextWordWrap,
                   cfg.get("evento", ""))
        f2 = QFont("Segoe UI", int(min(w, h) * 0.028))
        f2.setLetterSpacing(QFont.PercentageSpacing, 130)
        p.setFont(f2)
        p.drawText(QRectF(text_cx - tw / 2, title_y + h * 0.17, tw, h * 0.06), Qt.AlignCenter,
                   cfg.get("subtitulo", ""))
        f3 = QFont("Segoe UI", int(min(w, h) * 0.024))
        p.setFont(f3)
        p.setPen(QColor(255, 255, 255, 200))
        ty = (h * 0.56) if w >= h else (h * 0.79)
        p.drawText(QRectF(text_cx - tw / 2, ty, tw, h * 0.06), Qt.AlignCenter, T(cfg, "toca"))

        if self.status:
            p.setFont(QFont("Segoe UI", 11))
            p.setPen(QColor(255, 210, 120))
            p.drawText(QRectF(12, h - 32, w - 24, 24), Qt.AlignLeft | Qt.AlignVCenter, self.status)
        p.end()


class Captura(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.frame = None
        self.big = ""        # número de cuenta regresiva o texto grande
        self.top = ""        # "Foto 1 de 2"
        self.msg = ""
        self.flash = 0
        self.thumb = None
        self._ft = QTimer(self)
        self._ft.timeout.connect(self._fade)

        self.btn_retry = QPushButton(self)
        self.btn_cancel = QPushButton(self)
        style_btn(self.btn_retry, fs=28)
        style_btn(self.btn_cancel, bg="#333333", fg="#ffffff", fs=28, bgp="#222222")
        self.btn_retry.hide()
        self.btn_cancel.hide()

    def set_frame(self, img):
        self.frame = img
        self.update()

    def do_flash(self):
        self.flash = 255
        self._ft.start(30)

    def _fade(self):
        self.flash = max(0, self.flash - 28)
        if self.flash == 0:
            self._ft.stop()
        self.update()

    def show_error(self, text):
        self.msg = text
        self.big = ""
        cfg = self.app.cfg
        self.btn_retry.setText(T(cfg, "reintentar"))
        self.btn_cancel.setText(T(cfg, "cancelar"))
        w, h = self.width(), self.height()
        self.btn_retry.setGeometry(w // 2 - 330, int(h * 0.65), 300, 90)
        self.btn_cancel.setGeometry(w // 2 + 30, int(h * 0.65), 300, 90)
        self.btn_retry.show()
        self.btn_cancel.show()
        self.update()

    def clear_error(self):
        self.msg = ""
        self.btn_retry.hide()
        self.btn_cancel.hide()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor(0, 0, 0))
        if self.frame is not None and not self.frame.isNull():
            img = self.frame.mirrored(True, False) if self.app.cfg.get("espejo", True) else self.frame
            r = cover_rect(img.width(), img.height(), QRectF(0, 0, w, h))
            p.drawImage(r, img)
        else:
            g = QLinearGradient(0, 0, 0, h)
            r_, g_, b_ = self.app.accent
            g.setColorAt(0, QColor(r_, g_, b_).darker(250))
            g.setColorAt(1, QColor(0, 0, 0))
            p.fillRect(self.rect(), g)

        if self.thumb is not None:
            tr = contain_rect(self.thumb.width(), self.thumb.height(), QRectF(w * 0.2, h * 0.15, w * 0.6, h * 0.7))
            p.drawPixmap(tr, self.thumb, QRectF(self.thumb.rect()))

        if self.top:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 120))
            p.drawRoundedRect(QRectF(w / 2 - 170, 24, 340, 64), 32, 32)
            p.setPen(QColor(255, 255, 255))
            p.setFont(QFont("Segoe UI", 24, QFont.DemiBold))
            p.drawText(QRectF(w / 2 - 170, 24, 340, 64), Qt.AlignCenter, self.top)

        if self.big:
            f = QFont("Segoe UI", int(h * (0.42 if len(self.big) <= 2 else 0.09)), QFont.Bold)
            p.setFont(f)
            p.setPen(QColor(0, 0, 0, 110))
            p.drawText(QRectF(4, 6, w, h), Qt.AlignCenter, self.big)
            p.setPen(QColor(255, 255, 255))
            p.drawText(QRectF(0, 0, w, h), Qt.AlignCenter, self.big)

        if self.msg:
            p.fillRect(self.rect(), QColor(0, 0, 0, 160))
            p.setPen(QColor(255, 255, 255))
            p.setFont(QFont("Segoe UI", 30))
            p.drawText(QRectF(w * 0.1, h * 0.25, w * 0.8, h * 0.35), Qt.AlignCenter | Qt.TextWordWrap, self.msg)

        if self.flash:
            p.fillRect(self.rect(), QColor(255, 255, 255, self.flash))
        p.end()


class Vista(QWidget):
    """Vista previa de la hoja final, con reimprimir / listo y QR opcional."""
    reprint = Signal()
    done = Signal()

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.sheet = None
        self.title = ""
        self.sub = ""
        self.qr_wifi = None
        self.qr_foto = None
        self.left = 0
        self.b_re = QPushButton(self)
        self.b_ok = QPushButton(self)
        self.b_re.clicked.connect(self.reprint.emit)
        self.b_ok.clicked.connect(self.done.emit)

    def setup(self, sheet_pix, qr_wifi=None, qr_foto=None):
        cfg = self.app.cfg
        self.sheet = sheet_pix
        self.qr_wifi, self.qr_foto = qr_wifi, qr_foto
        self.b_re.setText(T(cfg, "reimprimir"))
        self.b_ok.setText(T(cfg, "listo"))
        r, g, b = self.app.accent
        lum = 0.3 * r + 0.59 * g + 0.11 * b
        style_btn(self.b_ok, bg=QColor(r, g, b).name(), fg="#111111" if lum > 150 else "#ffffff",
                  fs=28, bgp=QColor(r, g, b).darker(130).name())
        style_btn(self.b_re, bg="rgba(255,255,255,40)", fg="#ffffff", fs=24, bgp="rgba(255,255,255,80)")
        self._layout()
        self.update()

    def _layout(self):
        w, h = self.width(), self.height()
        if w >= h:
            x = int(w * 0.58)
            bw = int(w * 0.34)
            self.b_ok.setGeometry(x, int(h * 0.80), bw, 86)
            self.b_re.setGeometry(x, int(h * 0.80) - 100, bw, 76)
        else:
            bw = int(w * 0.40)
            self.b_re.setGeometry(int(w * 0.07), int(h * 0.89), bw, 80)
            self.b_ok.setGeometry(int(w * 0.53), int(h * 0.89), bw, 80)

    def resizeEvent(self, e):
        self._layout()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        bg = self.app.portada._bg
        if bg is not None:
            p.drawPixmap(QRectF(self.rect()), bg, QRectF(bg.rect()))
        else:
            p.fillRect(self.rect(), QColor(15, 15, 20))
        land = w >= h
        if self.sheet is not None:
            area = QRectF(w * 0.04, h * 0.05, w * 0.48, h * 0.90) if land else QRectF(w * 0.08, h * 0.04, w * 0.84, h * 0.58)
            r = contain_rect(self.sheet.width(), self.sheet.height(), area)
            p.setPen(Qt.NoPen)
            for i in range(14, 0, -2):
                p.setBrush(QColor(0, 0, 0, 14))
                p.drawRoundedRect(r.adjusted(-i, -i + 10, i, i + 10), 8, 8)
            p.drawPixmap(r, self.sheet, QRectF(self.sheet.rect()))

        tx = QRectF(w * 0.54, h * 0.06, w * 0.44, h * 0.13) if land else QRectF(w * 0.05, h * 0.625, w * 0.9, h * 0.05)
        sx = QRectF(tx.x(), tx.bottom(), tx.width(), h * (0.06 if land else 0.035))
        p.setPen(QColor(255, 255, 255))
        p.setFont(QFont("Segoe UI", int(min(w, h) * 0.045), QFont.DemiBold))
        p.drawText(tx, Qt.AlignCenter | Qt.TextWordWrap, self.title)
        p.setFont(QFont("Segoe UI", int(min(w, h) * 0.024)))
        p.setPen(QColor(255, 255, 255, 210))
        sub = self.sub + (("   ·   " + T(self.app.cfg, "volviendo", s=self.left)) if self.left > 0 else "")
        p.drawText(sx, Qt.AlignCenter, sub)

        qrs = [(self.qr_wifi, T(self.app.cfg, "qr_wifi")), (self.qr_foto, T(self.app.cfg, "qr_foto"))]
        qrs = [q for q in qrs if q[0] is not None]
        if qrs:
            if land:
                size = min(w * 0.17, h * 0.30)
                y = h * 0.33
                total = len(qrs) * size + (len(qrs) - 1) * 30
                x = w * 0.76 - total / 2
            else:
                size = min(w * 0.28, h * 0.11)
                y = h * 0.715
                total = len(qrs) * size + (len(qrs) - 1) * 40
                x = w / 2 - total / 2
            p.setFont(QFont("Segoe UI", int(min(w, h) * 0.018)))
            for pix, label in qrs:
                rr = QRectF(x, y, size, size)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(255, 255, 255))
                p.drawRoundedRect(rr.adjusted(-8, -8, 8, 8), 10, 10)
                p.drawPixmap(rr, pix, QRectF(pix.rect()))
                p.setPen(QColor(255, 255, 255))
                p.drawText(QRectF(x - 40, y + size + 12, size + 80, 34), Qt.AlignCenter, label)
                x += size + (30 if land else 40)
        p.end()


# ----------------------------------------------------------------------------
# Diálogos de operador
# ----------------------------------------------------------------------------
DLG_CSS = """
QDialog, QWidget#cfg { background:#1c1c22; color:#eee; }
QLabel { color:#eee; font-size:16px; }
QLineEdit, QComboBox, QSpinBox { background:#2b2b33; color:#fff; border:1px solid #444; border-radius:8px;
  padding:8px; font-size:16px; min-height:30px; }
QCheckBox { color:#eee; font-size:16px; spacing:10px; }
QCheckBox::indicator { width:26px; height:26px; }
QPushButton { background:#3a3a46; color:#fff; border:none; border-radius:10px; padding:10px 18px; font-size:16px; }
QPushButton:pressed { background:#55556a; }
QPushButton#primary { background:#4f8cff; font-weight:600; }
QPushButton#danger { background:#b3383b; }
"""


class PinDialog(QDialog):
    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.setWindowTitle(T(cfg, "pin"))
        self.setStyleSheet(DLG_CSS)
        self.setModal(True)
        v = QVBoxLayout(self)
        self.lbl = QLabel(T(cfg, "pin"))
        self.lbl.setAlignment(Qt.AlignCenter)
        self.ed = QLineEdit()
        self.ed.setEchoMode(QLineEdit.Password)
        self.ed.setAlignment(Qt.AlignCenter)
        self.ed.setStyleSheet("font-size:30px;")
        v.addWidget(self.lbl)
        v.addWidget(self.ed)
        g = QGridLayout()
        keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "⌫", "0", "OK"]
        for i, k in enumerate(keys):
            b = QPushButton(k)
            b.setMinimumSize(96, 76)
            b.setStyleSheet("font-size:26px;")
            if k == "OK":
                b.setObjectName("primary")
            b.clicked.connect(lambda _=False, k=k: self._key(k))
            g.addWidget(b, i // 3, i % 3)
        v.addLayout(g)
        c = QPushButton(T(cfg, "cancelar"))
        c.clicked.connect(self.reject)
        v.addWidget(c)

    def _key(self, k):
        if k == "⌫":
            self.ed.setText(self.ed.text()[:-1])
        elif k == "OK":
            if self.ed.text() == str(self.cfg.get("pin", "1234")):
                self.accept()
            else:
                self.lbl.setText(T(self.cfg, "pin_mal"))
                self.ed.clear()
        else:
            self.ed.setText(self.ed.text() + k)


class SlotItem(QGraphicsRectItem):
    HANDLE = 0.05  # fracción del ancho de la plantilla

    def __init__(self, x, y, w, h, label, scene_w):
        super().__init__(0, 0, w, h)
        self.setPos(x, y)
        self.label = label
        self.hs = scene_w * self.HANDLE
        self.resizing = False
        self.setFlags(QGraphicsRectItem.ItemIsMovable | QGraphicsRectItem.ItemIsSelectable)
        self.setAcceptHoverEvents(True)

    def paint(self, p, opt, widget=None):
        r = self.rect()
        sel = self.isSelected()
        p.setPen(QPen(QColor("#4f8cff" if sel else "#ffcc00"), self.hs * 0.08))
        p.setBrush(QColor(255, 204, 0, 70) if not sel else QColor(79, 140, 255, 80))
        p.drawRect(r)
        p.setPen(QColor(0, 0, 0))
        f = QFont("Segoe UI")
        f.setPixelSize(int(self.hs * 1.1))
        f.setBold(True)
        p.setFont(f)
        p.drawText(r, Qt.AlignCenter, self.label)
        p.setBrush(QColor("#4f8cff"))
        p.setPen(Qt.NoPen)
        p.drawRect(QRectF(r.right() - self.hs, r.bottom() - self.hs, self.hs, self.hs))

    def mousePressEvent(self, e):
        r = self.rect()
        pt = e.pos()
        if pt.x() > r.right() - self.hs * 1.6 and pt.y() > r.bottom() - self.hs * 1.6:
            self.resizing = True
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self.resizing:
            pt = e.pos()
            self.setRect(0, 0, max(self.hs * 2, pt.x()), max(self.hs * 2, pt.y()))
            e.accept()
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self.resizing = False
        super().mouseReleaseEvent(e)


class CalibrateDialog(QDialog):
    LABELS = ["1A", "1B", "2A", "2B"]

    def __init__(self, template_img, template_path, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Cuadros de fotos / Photo boxes")
        self.setStyleSheet(DLG_CSS)
        self.tpl_path = template_path
        self.W, self.H = template_img.size
        v = QVBoxLayout(self)
        info = QLabel("Arrastra cada cuadro a su lugar; el cuadrito azul cambia el tamaño.  1A/1B = foto 1 · 2A/2B = foto 2")
        info.setWordWrap(True)
        v.addWidget(info)
        self.scene = QGraphicsScene(0, 0, self.W, self.H)
        self.scene.addPixmap(pil2pix(template_img))
        self.view = QGraphicsView(self.scene)
        self.view.setRenderHint(QPainter.Antialiasing)
        self.view.setRenderHint(QPainter.SmoothPixmapTransform)
        self.view.setStyleSheet("background:#111;border:none;")
        v.addWidget(self.view, 1)
        self.items = []
        self._load(core.load_slots(template_path))
        h = QHBoxLayout()
        b_grid = QPushButton("Cuadrícula 2x2")
        b_grid.clicked.connect(lambda: self._load(core.default_slots()))
        b_eq = QPushButton("Igualar al tamaño de 1A")
        b_eq.clicked.connect(self._equalize)
        b_cancel = QPushButton("Cancelar")
        b_cancel.clicked.connect(self.reject)
        b_save = QPushButton("Guardar")
        b_save.setObjectName("primary")
        b_save.clicked.connect(self._save)
        for b in (b_grid, b_eq):
            h.addWidget(b)
        h.addStretch(1)
        h.addWidget(b_cancel)
        h.addWidget(b_save)
        v.addLayout(h)
        self.resize(1100, 820)

    def _load(self, slots):
        for it in self.items:
            self.scene.removeItem(it)
        self.items = []
        for i, s in enumerate(slots[:4]):
            x, y, w, h = s["r"]
            it = SlotItem(x * self.W, y * self.H, w * self.W, h * self.H, self.LABELS[i], self.W)
            self.scene.addItem(it)
            self.items.append(it)

    def _equalize(self):
        if not self.items:
            return
        r0 = self.items[0].rect()
        for it in self.items[1:]:
            it.setRect(0, 0, r0.width(), r0.height())
        self.scene.update()

    def showEvent(self, e):
        self.view.fitInView(self.scene.sceneRect(), Qt.KeepAspectRatio)

    def resizeEvent(self, e):
        self.view.fitInView(self.scene.sceneRect(), Qt.KeepAspectRatio)

    def _save(self):
        slots = []
        for i, it in enumerate(self.items):
            r = it.rect()
            x, y = it.pos().x(), it.pos().y()
            slots.append({
                "r": [round(x / self.W, 5), round(y / self.H, 5), round(r.width() / self.W, 5), round(r.height() / self.H, 5)],
                "foto": 0 if i < 2 else 1,
            })
        core.save_slots(self.tpl_path, slots)
        self.accept()


class ConfigDialog(QDialog):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.cfg = dict(app.cfg)
        self.quit_requested = False
        self.setWindowTitle("Configuración / Settings")
        self.setStyleSheet(DLG_CSS)
        outer = QVBoxLayout(self)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        body = QWidget()
        body.setObjectName("cfg")
        form = QFormLayout(body)
        form.setVerticalSpacing(12)
        sc.setWidget(body)
        outer.addWidget(sc, 1)
        c = self.cfg

        def sec(t):
            l = QLabel(t)
            l.setStyleSheet("font-size:19px;font-weight:700;color:#8fb4ff;margin-top:14px;")
            form.addRow(l)

        sec("Evento")
        self.idioma = QComboBox()
        self.idioma.addItem("Español", "es")
        self.idioma.addItem("English", "en")
        self.idioma.setCurrentIndex(0 if c["idioma"] == "es" else 1)
        form.addRow("Idioma / Language", self.idioma)
        self.evento = QLineEdit(c["evento"])
        form.addRow("Nombre del evento", self.evento)
        self.subt = QLineEdit(c["subtitulo"])
        form.addRow("Subtítulo (fecha)", self.subt)
        hp = QHBoxLayout()
        self.plantilla = QLineEdit(c["plantilla"])
        b1 = QPushButton("Buscar…")
        b1.clicked.connect(self._pick_tpl)
        b2 = QPushButton("Calibrar cuadros")
        b2.clicked.connect(self._calibrate)
        hp.addWidget(self.plantilla, 1)
        hp.addWidget(b1)
        hp.addWidget(b2)
        form.addRow("Diseño (JPG)", hp)

        sec("Impresoras")
        printers = core.list_printers()
        self.pr = []
        for i in range(2):
            cb = QComboBox()
            cb.addItem("(ninguna)", "")
            for n in printers:
                cb.addItem(n, n)
            cur = c["impresoras"][i]
            if cur and cur not in printers:
                cb.addItem(cur + "  (no encontrada)", cur)
            idx = cb.findData(cur)
            cb.setCurrentIndex(max(0, idx))
            hb = QHBoxLayout()
            hb.addWidget(cb, 1)
            bt = QPushButton("Probar")
            bt.clicked.connect(lambda _=False, cb=cb: self._test_print(cb.currentData()))
            hb.addWidget(bt)
            form.addRow(f"Selphy {i + 1}", hb)
            self.pr.append(cb)
        self.copias = QSpinBox()
        self.copias.setRange(1, 5)
        self.copias.setValue(int(c["copias"]))
        form.addRow("Copias por sesión", self.copias)

        sec("Respaldo (microSD)")
        hs = QHBoxLayout()
        self.salida = QLineEdit(c["carpeta_salida"])
        bs = QPushButton("Buscar…")
        bs.clicked.connect(lambda: self._pick_dir(self.salida))
        hs.addWidget(self.salida, 1)
        hs.addWidget(bs)
        form.addRow("Carpeta raíz", hs)

        sec("Cámara")
        self.modo = QComboBox()
        self.modo.addItem("digiCamControl (USB, el invitado dispara)", "digicam")
        self.modo.addItem("Carpeta (EOS Utility, el fotógrafo dispara)", "carpeta")
        self.modo.addItem("Prueba (sin cámara)", "prueba")
        self.modo.setCurrentIndex(max(0, self.modo.findData(c["camara_modo"])))
        form.addRow("Modo", self.modo)
        self.dcurl = QLineEdit(c["digicam_url"])
        form.addRow("URL digiCamControl", self.dcurl)
        hc = QHBoxLayout()
        self.camdir = QLineEdit(c["carpeta_camara"])
        bc = QPushButton("Buscar…")
        bc.clicked.connect(lambda: self._pick_dir(self.camdir))
        hc.addWidget(self.camdir, 1)
        hc.addWidget(bc)
        form.addRow("Carpeta (modo carpeta)", hc)
        self.cuenta = QSpinBox()
        self.cuenta.setRange(1, 10)
        self.cuenta.setValue(int(c["cuenta"]))
        form.addRow("Cuenta regresiva (s)", self.cuenta)
        self.prev = QSpinBox()
        self.prev.setRange(5, 120)
        self.prev.setValue(int(c["segs_preview"]))
        form.addRow("Vista previa (s)", self.prev)
        self.espejo = QCheckBox("Live view en espejo")
        self.espejo.setChecked(bool(c["espejo"]))
        form.addRow("", self.espejo)

        sec("Opcionales (red local)")
        self.tv = QCheckBox("TV por WiFi (slideshow)")
        self.tv.setChecked(bool(c["tv"]))
        form.addRow("", self.tv)
        self.qr = QCheckBox("QR para descargar la foto")
        self.qr.setChecked(bool(c["qr"]))
        form.addRow("", self.qr)
        self.puerto = QSpinBox()
        self.puerto.setRange(1024, 65000)
        self.puerto.setValue(int(c["puerto"]))
        form.addRow("Puerto", self.puerto)
        self.ssid = QLineEdit(c["wifi_ssid"])
        form.addRow("WiFi del booth (nombre)", self.ssid)
        self.wpass = QLineEdit(c["wifi_pass"])
        form.addRow("WiFi contraseña", self.wpass)
        ip = core.local_ip()
        self.url_lbl = QLabel(f"En la TV abre:  http://{ip}:{c['puerto']}/tv")
        self.url_lbl.setStyleSheet("color:#9fe39f;font-size:17px;")
        self.url_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        form.addRow("", self.url_lbl)

        sec("Actualizaciones")
        hu = QHBoxLayout()
        self.upd_lbl = QLabel(f"Versión instalada: {core.VERSION}")
        self.upd_btn = QPushButton("Buscar actualización")
        self.upd_btn.clicked.connect(self._check_update)
        hu.addWidget(self.upd_lbl, 1)
        hu.addWidget(self.upd_btn)
        form.addRow("", hu)

        sec("Seguridad")
        self.pin = QLineEdit(str(c["pin"]))
        form.addRow("PIN", self.pin)

        hb = QHBoxLayout()
        bq = QPushButton("Cerrar la app")
        bq.setObjectName("danger")
        bq.clicked.connect(self._quit)
        bx = QPushButton("Cancelar")
        bx.clicked.connect(self.reject)
        bo = QPushButton("Guardar")
        bo.setObjectName("primary")
        bo.clicked.connect(self._save)
        hb.addWidget(bq)
        hb.addStretch(1)
        hb.addWidget(bx)
        hb.addWidget(bo)
        outer.addLayout(hb)
        self.resize(900, 820)

    def _pick_tpl(self):
        f, _ = QFileDialog.getOpenFileName(self, "Diseño", core.PLANTILLAS_DIR, "Imágenes (*.jpg *.jpeg *.png)")
        if f:
            # se copia a la carpeta de diseños de esta Surface (ahí también se guarda su calibración)
            name = os.path.basename(f)
            dst = os.path.join(core.PLANTILLAS_DIR, name)
            try:
                if os.path.abspath(f) != os.path.abspath(dst):
                    shutil.copy2(f, dst)
                self.plantilla.setText(name)
            except Exception:
                self.plantilla.setText(f)

    def _pick_dir(self, ed):
        d = QFileDialog.getExistingDirectory(self, "Carpeta", ed.text() or "")
        if d:
            ed.setText(os.path.normpath(d))

    def _calibrate(self):
        tmp = dict(self.cfg)
        tmp["plantilla"] = self.plantilla.text()
        img, path = core.load_template(tmp)
        if not path:
            QMessageBox.warning(self, APP_NAME, "Primero elige un diseño válido.")
            return
        CalibrateDialog(img, path, self).exec()

    def _test_print(self, name):
        if not name:
            return
        tmp = dict(self.cfg)
        tmp["plantilla"] = self.plantilla.text()
        img, path = core.load_template(tmp)
        slots = core.load_slots(path) if path else core.default_slots()
        sheet = core.compose_sheet(img, slots, [core.fake_photo(0), core.fake_photo(1)])
        try:
            core.print_image(name, sheet, 1, "Booth Eventos - prueba")
            QMessageBox.information(self, APP_NAME, f"Enviado a {name}")
        except Exception as e:
            QMessageBox.warning(self, APP_NAME, f"Error al imprimir:\n{e}")

    def _check_update(self):
        if not core.IS_WIN or not core.FROZEN:
            self.upd_lbl.setText("Las actualizaciones solo funcionan en la versión instalada (.exe)")
            return
        self.upd_btn.setEnabled(False)
        self.upd_lbl.setText("Buscando…")
        w = Worker(core.check_update)
        w.s.done.connect(self._update_found)
        w.s.error.connect(lambda e: (self.upd_lbl.setText("Sin conexión a internet / no se pudo revisar"),
                                     self.upd_btn.setEnabled(True)))
        self.app.pool.start(w)

    def _update_found(self, info):
        self.upd_btn.setEnabled(True)
        if not info:
            self.upd_lbl.setText(f"Ya tienes la última versión ({core.VERSION})")
            return
        r = QMessageBox.question(self, APP_NAME,
                                 f"Hay una versión nueva: {info['version']}\n\n{info['notas']}\n\n"
                                 "¿Descargar e instalar ahora? La app se cerrará y volverá a abrir.")
        if r != QMessageBox.Yes:
            return
        self.upd_btn.setEnabled(False)
        self.upd_lbl.setText("Descargando… 0%")
        sig = WorkerSignals()
        sig.done.connect(lambda p: self.upd_lbl.setText(f"Descargando… {p}%"))
        self._upd_sig = sig
        w = Worker(core.download_update, info["url"], lambda p: sig.done.emit(p))
        w.s.done.connect(self._install)
        w.s.error.connect(lambda e: (self.upd_lbl.setText(f"Error al descargar: {e}"), self.upd_btn.setEnabled(True)))
        self.app.pool.start(w)

    def _install(self, path):
        self.upd_lbl.setText("Instalando…")
        core.run_installer(path)
        QApplication.instance().quit()

    def _quit(self):
        self.quit_requested = True
        self.accept()

    def _save(self):
        c = self.cfg
        c["idioma"] = self.idioma.currentData()
        c["evento"] = self.evento.text().strip()
        c["subtitulo"] = self.subt.text().strip()
        c["plantilla"] = self.plantilla.text().strip()
        c["impresoras"] = [cb.currentData() or "" for cb in self.pr]
        c["copias"] = self.copias.value()
        c["carpeta_salida"] = self.salida.text().strip()
        c["camara_modo"] = self.modo.currentData()
        c["digicam_url"] = self.dcurl.text().strip() or "http://localhost:5513"
        c["carpeta_camara"] = self.camdir.text().strip()
        c["cuenta"] = self.cuenta.value()
        c["segs_preview"] = self.prev.value()
        c["espejo"] = self.espejo.isChecked()
        c["tv"] = self.tv.isChecked()
        c["qr"] = self.qr.isChecked()
        c["puerto"] = self.puerto.value()
        c["wifi_ssid"] = self.ssid.text().strip()
        c["wifi_pass"] = self.wpass.text()
        c["pin"] = self.pin.text().strip() or "1234"
        self.accept()


# ----------------------------------------------------------------------------
# Ventana principal / flujo
# ----------------------------------------------------------------------------
class Booth(QMainWindow):
    sig_frame = Signal(QImage)

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} {core.VERSION}")
        core.init_data_dir()
        self.cfg = core.load_config()
        self.update_msg = ""
        self.pool = QThreadPool.globalInstance()
        self.printers = core.PrinterPool()
        self.web = core.WebServer(lambda: self.cfg, lambda: (self.dirs or {}).get("hojas"))
        self.cam = None
        self.dirs = None
        self.busy = False

        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)
        self.portada = Portada(self)
        self.captura = Captura(self)
        self.vista = Vista(self)
        for wdg in (self.portada, self.captura, self.vista):
            self.stack.addWidget(wdg)

        self.portada.start.connect(self.start_session)
        self.portada.secret.connect(self.open_config)
        self.captura.btn_retry.clicked.connect(self._retry_shot)
        self.captura.btn_cancel.clicked.connect(self.go_portada)
        self.vista.reprint.connect(self.reprint)
        self.vista.done.connect(self.go_portada)

        self.lv = LiveView(None)
        self.lv.frame.connect(self.captura.set_frame)
        self.lv.start()

        self.t_count = QTimer(self)
        self.t_count.timeout.connect(self._tick)
        self.t_back = QTimer(self)
        self.t_back.timeout.connect(self._tick_back)
        self.t_status = QTimer(self)
        self.t_status.timeout.connect(self._update_status)
        self.t_status.start(10000)

        self.apply_config()
        if core.IS_WIN and core.FROZEN:
            QTimer.singleShot(4000, self._bg_update_check)

    def _bg_update_check(self):
        def ok(info):
            if info:
                self.update_msg = f"Versión {info['version']} disponible (Configuración → Actualizaciones)"
                self._update_status()
        w = Worker(core.check_update)
        w.s.done.connect(ok)
        w.s.error.connect(lambda e: None)
        self.pool.start(w)

    # ---- configuración -----------------------------------------------------
    def apply_config(self):
        self.template, self.template_path = core.load_template(self.cfg)
        self.template_pix = pil2pix(self.template)
        self.slots = core.load_slots(self.template_path) if self.template_path else core.default_slots()
        self.accent = core.accent_color(self.template)
        self.dirs = core.event_dirs(self.cfg)
        mode = self.cfg["camara_modo"]
        self.cam = core.DigiCam(self.cfg["digicam_url"]) if mode == "digicam" else None
        self.lv.cam = self.cam
        if self.cam and self.dirs:
            self.pool.start(Worker(self.cam.set_folder, self.dirs["camara"]))
        if self.cfg["tv"] or self.cfg["qr"]:
            if not self.web.start(self.cfg["puerto"]):
                self.portada.status = f"No se pudo abrir el puerto {self.cfg['puerto']}"
        else:
            self.web.stop()
        self.portada.refresh()
        self._update_status()

    def _update_status(self):
        msgs = []
        ok, m = core.storage_status(self.cfg)
        if not ok:
            msgs.append(m)
        if not any(self.cfg["impresoras"]):
            msgs.append(T(self.cfg, "sin_impresora"))
        else:
            for i, n in enumerate(self.cfg["impresoras"]):
                if n:
                    pok, jobs = core.printer_state(n)
                    if core.IS_WIN and not pok:
                        msgs.append(f"Selphy {i + 1}: revisar")
        if self.update_msg:
            msgs.append(self.update_msg)
        self.portada.status = "   ·   ".join(msgs)
        self.portada.update()

    def open_config(self):
        if PinDialog(self.cfg, self).exec() != QDialog.Accepted:
            return
        dlg = ConfigDialog(self)
        if dlg.exec() == QDialog.Accepted:
            if dlg.quit_requested:
                self.close()
                return
            self.cfg = dlg.cfg
            core.save_config(self.cfg)
            self.apply_config()

    # ---- sesión ------------------------------------------------------------
    def start_session(self):
        if self.busy:
            return
        ok, m = core.storage_status(self.cfg)
        self.dirs = core.event_dirs(self.cfg) if ok else None
        if not self.dirs:
            self.portada.status = m or T(self.cfg, "sin_salida")
            self.portada.update()
            return
        self.busy = True
        self.sid = core.new_session_id()
        self.photos = []
        self.captura.thumb = None
        self.captura.frame = None
        self.captura.clear_error()
        self.stack.setCurrentWidget(self.captura)
        if self.cam:
            self.pool.start(Worker(self.cam.start_liveview))
            self.lv.paused = False
            self.lv.active = True
        self._begin_shot()

    def _cam_folder(self):
        if self.cfg["camara_modo"] == "carpeta":
            return self.cfg["carpeta_camara"]
        return self.dirs["camara"]

    def _begin_shot(self):
        n = len(self.photos)
        self.captura.thumb = None
        self.captura.top = T(self.cfg, "foto_de", n=n + 1, t=SHOTS)
        self.count = int(self.cfg["cuenta"])
        self.captura.big = str(self.count)
        self.before = core.list_jpgs(self._cam_folder())
        self.captura.update()
        self.t_count.start(1000)

    def _tick(self):
        self.count -= 1
        if self.count > 0:
            self.captura.big = str(self.count)
            self.captura.update()
            return
        self.t_count.stop()
        self.captura.big = T(self.cfg, "sonrie") if self.cfg["camara_modo"] != "carpeta" else T(self.cfg, "fotografo_dispara")
        self.captura.update()
        QTimer.singleShot(250, self._shoot)

    def _shoot(self):
        mode = self.cfg["camara_modo"]
        n = len(self.photos)
        folder = self._cam_folder()
        before = self.before
        cam = self.cam
        dirs = self.dirs
        sid = self.sid

        def job():
            if mode == "prueba":
                time.sleep(0.4)
                img = core.fake_photo(n)
                dst = os.path.join(dirs["originales"], f"{sid}_{n + 1}.jpg")
                img.save(dst, quality=92)
                return img
            if mode == "digicam":
                self.lv.paused = True
                cam.capture()
                f = core.wait_new_file(folder, before, timeout=20)
            else:
                f = core.wait_new_file(folder, before, timeout=60)
            if not f:
                raise RuntimeError("sin foto")
            dst = os.path.join(dirs["originales"], f"{sid}_{n + 1}{os.path.splitext(f)[1].lower()}")
            try:
                shutil.copy2(f, dst)
            except Exception:
                pass
            return core.open_photo(f)

        if mode != "carpeta":
            self.captura.do_flash()
        w = Worker(job)
        w.s.done.connect(self._shot_ok)
        w.s.error.connect(self._shot_fail)
        self.pool.start(w)

    def _shot_ok(self, img):
        self.lv.paused = False
        self.photos.append(img)
        self.captura.big = ""
        self.captura.thumb = pil2pix(img)
        self.captura.update()
        if len(self.photos) < SHOTS:
            QTimer.singleShot(1300, self._begin_shot)
        else:
            QTimer.singleShot(900, self._compose)

    def _shot_fail(self, err):
        self.lv.paused = False
        self.captura.show_error(T(self.cfg, "error_camara"))

    def _retry_shot(self):
        self.captura.clear_error()
        self._begin_shot()

    def _compose(self):
        self.lv.active = False
        if self.cam:
            self.pool.start(Worker(self.cam.stop_liveview))
        self.captura.thumb = None
        self.captura.top = ""
        self.captura.big = T(self.cfg, "preparando")
        self.captura.update()
        tpl, slots, photos, dirs, sid = self.template, self.slots, list(self.photos), self.dirs, self.sid

        def job():
            sheet = core.compose_sheet(tpl, slots, photos)
            path = os.path.join(dirs["hojas"], f"{sid}.jpg")
            sheet.save(path, quality=95, dpi=(300, 300))
            return sheet, path

        w = Worker(job)
        w.s.done.connect(self._composed)
        w.s.error.connect(lambda e: self.captura.show_error(f"Error: {e}"))
        self.pool.start(w)

    def _composed(self, res):
        self.sheet, self.sheet_path = res
        qr_w = qr_f = None
        if self.cfg["qr"] and self.web.running():
            ip = core.local_ip()
            url = f"http://{ip}:{self.cfg['puerto']}/d/{os.path.basename(self.sheet_path)}"
            qr_f = pil2pix(core.make_qr(url))
            if self.cfg["wifi_ssid"]:
                qr_w = pil2pix(core.make_qr(core.wifi_qr_text(self.cfg["wifi_ssid"], self.cfg["wifi_pass"])))
        self.vista.title = T(self.cfg, "imprimiendo")
        self.vista.sub = ""
        self.vista.left = 0
        self.vista.setup(pil2pix(self.sheet), qr_w, qr_f)
        self.stack.setCurrentWidget(self.vista)
        self._print(self.sheet)
        self.left = int(self.cfg["segs_preview"])
        self.t_back.start(1000)

    def _print(self, sheet):
        names = list(self.cfg["impresoras"])
        copies = int(self.cfg["copias"])
        pool = self.printers

        def job():
            if not core.IS_WIN or not any(names):
                time.sleep(0.8)
                return "(sin impresora)"
            name = pool.pick(names)
            core.print_image(name, sheet, copies)
            return name

        w = Worker(job)
        w.s.done.connect(self._printed)
        w.s.error.connect(lambda e: self._printed(None, e))
        self.pool.start(w)

    def _printed(self, name, err=None):
        if err:
            self.vista.title = "Error de impresión"
            self.vista.sub = str(err)[:80]
        else:
            self.vista.title = T(self.cfg, "lista")
            self.vista.sub = T(self.cfg, "recoge")
        self.vista.update()

    def reprint(self):
        if getattr(self, "sheet", None) is None:
            return
        self.vista.title = T(self.cfg, "imprimiendo")
        self.left = int(self.cfg["segs_preview"])
        self.vista.update()
        self._print(self.sheet)

    def _tick_back(self):
        self.left -= 1
        self.vista.left = self.left
        self.vista.update()
        if self.left <= 0:
            self.go_portada()

    def go_portada(self):
        self.t_count.stop()
        self.t_back.stop()
        self.lv.active = False
        self.captura.clear_error()
        self.busy = False
        self._update_status()
        self.stack.setCurrentWidget(self.portada)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape or e.key() == Qt.Key_F2:
            self.open_config()
        elif e.key() == Qt.Key_F11:
            self.showNormal() if self.isFullScreen() else self.showFullScreen()
        elif e.key() in (Qt.Key_Space, Qt.Key_Return) and self.stack.currentWidget() is self.portada:
            self.start_session()

    def closeEvent(self, e):
        self.lv.stop()
        self.web.stop()
        e.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    w = Booth()
    if "--ventana" in sys.argv:
        w.resize(1280, 800)
        w.show()
    else:
        w.showFullScreen()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
