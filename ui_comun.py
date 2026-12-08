# -*- coding: utf-8 -*-
"""Piezas de interfaz compartidas entre el booth y el modo Preparar."""
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QDialog, QGraphicsRectItem, QGraphicsScene,
                               QGraphicsView, QHBoxLayout, QLabel, QPushButton,
                               QVBoxLayout)

import core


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

    def __init__(self, template_img, slots, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Cuadros de fotos / Photo boxes")
        self.setStyleSheet(DLG_CSS)
        self.result_slots = None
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
        self._load(slots or core.default_slots())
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
        self.result_slots = slots
        self.accept()


