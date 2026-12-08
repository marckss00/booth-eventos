# -*- coding: utf-8 -*-
"""
Booth Eventos - modo "Preparar evento" (para cualquier PC).
Crea el diseño (generador o JPG propio), muestra la vista previa y guarda un archivo .booth
que se manda por WhatsApp / correo / microSD a la Surface.
"""
import os
import subprocess
import sys
import uuid

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QDialog,
                               QFileDialog, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem,
                               QMainWindow, QMessageBox, QPushButton,
                               QRadioButton, QSizePolicy, QVBoxLayout, QWidget)
from PIL import Image, ImageDraw, ImageOps

import core
import diseno
import eventos
from ui_comun import DLG_CSS, CalibrateDialog, pil2pix

CSS = DLG_CSS + """
QMainWindow, QWidget#root { background:#1c1c22; }
QListWidget { background:#24242c; color:#eee; border:none; border-radius:10px; font-size:15px; }
QListWidget::item { padding:8px; border-radius:8px; }
QListWidget::item:selected { background:#33406a; }
QRadioButton { color:#eee; font-size:16px; spacing:8px; }
QLabel#h { font-size:20px; font-weight:700; color:#fff; }
QLabel#muted { color:#9a9aa6; font-size:13px; }
"""


def sample_photos():
    """Fotos de ejemplo neutras (siluetas) para la vista previa."""
    out = []
    for n, (bg, fg) in enumerate([((150, 160, 175), (95, 105, 120)), ((175, 160, 150), (120, 105, 95))]):
        img = Image.new("RGB", (1000, 1200), bg)
        d = ImageDraw.Draw(img)
        xs = [250, 500, 750] if n == 0 else [330, 670]
        for x in xs:
            d.ellipse([x - 90, 330, x + 90, 520], fill=fg)
            d.rounded_rectangle([x - 150, 540, x + 150, 1200], radius=120, fill=fg)
        out.append(img)
    return out


def swatch_icon(hexes, w=64, h=20):
    pm = QPixmap(w, h)
    pm.fill(QColor(0, 0, 0, 0))
    from PySide6.QtGui import QPainter
    p = QPainter(pm)
    cw = w // len(hexes)
    for i, c in enumerate(hexes):
        p.fillRect(i * cw, 0, cw, h, QColor(c))
    p.end()
    return QIcon(pm)


class Preparar(QMainWindow):
    def __init__(self):
        super().__init__()
        core.init_data_dir()
        self.setWindowTitle(f"Booth Eventos {core.VERSION} — Preparar evento")
        self.setStyleSheet(CSS)
        self.samples = sample_photos()
        self.current_path = None
        self.custom_img = None
        self.custom_slots = None
        self.semilla = 7
        self.event_id = uuid.uuid4().hex[:12]

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        lay = QHBoxLayout(root)

        # ---- izquierda: lista de eventos preparados
        left = QVBoxLayout()
        t = QLabel("Mis eventos")
        t.setObjectName("h")
        left.addWidget(t)
        b_new = QPushButton("+  Nuevo evento")
        b_new.setObjectName("primary")
        b_new.clicked.connect(self.new_event)
        left.addWidget(b_new)
        self.lst = QListWidget()
        self.lst.setIconSize(QSize(54, 80))
        self.lst.itemClicked.connect(self.open_item)
        left.addWidget(self.lst, 1)
        hb = QHBoxLayout()
        b_open = QPushButton("Abrir .booth…")
        b_open.clicked.connect(self.open_file)
        b_dir = QPushButton("Ver carpeta")
        b_dir.clicked.connect(lambda: self.reveal(eventos.preparados_dir()))
        hb.addWidget(b_open)
        hb.addWidget(b_dir)
        left.addLayout(hb)
        lw = QWidget()
        lw.setLayout(left)
        lw.setFixedWidth(280)
        lay.addWidget(lw)

        # ---- centro: formulario
        form = QFormLayout()
        form.setVerticalSpacing(10)
        self.nombre = QLineEdit()
        self.nombre.setPlaceholderText("Dayra XV")
        self.fecha = QLineEdit()
        self.fecha.setPlaceholderText("Dec.05.2026")
        self.frase = QLineEdit()
        self.frase.setPlaceholderText("(opcional)  Mis XV años")
        self.idioma = QComboBox()
        self.idioma.addItem("Español", "es")
        self.idioma.addItem("English", "en")
        form.addRow("Nombre", self.nombre)
        form.addRow("Fecha", self.fecha)
        form.addRow("Frase", self.frase)
        form.addRow("Idioma del booth", self.idioma)

        self.r_gen = QRadioButton("Crear diseño aquí")
        self.r_own = QRadioButton("Usar mi diseño (JPG de Canva)")
        self.r_gen.setChecked(True)
        grp = QButtonGroup(self)
        grp.addButton(self.r_gen)
        grp.addButton(self.r_own)
        hr = QVBoxLayout()
        hr.addWidget(self.r_gen)
        hr.addWidget(self.r_own)
        form.addRow("Diseño", hr)

        self.estilo = QComboBox()
        for k, v in diseno.ESTILOS.items():
            self.estilo.addItem(v, k)
        self.paleta = QComboBox()
        self.paleta.setIconSize(QSize(64, 20))
        for k, cols in diseno.PALETAS.items():
            self.paleta.addItem(swatch_icon(cols), k, k)
        self.fuente = QComboBox()
        for k in diseno.FUENTES:
            self.fuente.addItem(k, k)
        b_var = QPushButton("Otra variación")
        b_var.clicked.connect(self.next_variation)
        self.gen_rows = [("Estilo", self.estilo), ("Colores", self.paleta), ("Letra del nombre", self.fuente), ("", b_var)]
        self.gen_labels = []
        for lbl, w in self.gen_rows:
            form.addRow(lbl, w)

        ho = QHBoxLayout()
        self.b_jpg = QPushButton("Elegir JPG…")
        self.b_jpg.clicked.connect(self.pick_jpg)
        self.b_cal = QPushButton("Acomodar cuadros")
        self.b_cal.clicked.connect(self.calibrate)
        ho.addWidget(self.b_jpg)
        ho.addWidget(self.b_cal)
        self.own_row = QWidget()
        self.own_row.setLayout(ho)
        form.addRow("", self.own_row)

        self.msg = QLabel("")
        self.msg.setObjectName("muted")
        self.msg.setWordWrap(True)
        form.addRow("", self.msg)

        hs = QHBoxLayout()
        b_save = QPushButton("Guardar evento")
        b_save.setObjectName("primary")
        b_save.clicked.connect(self.save)
        b_saveas = QPushButton("Guardar en microSD…")
        b_saveas.clicked.connect(lambda: self.save(ask=True))
        hs.addWidget(b_save)
        hs.addWidget(b_saveas)
        form.addRow("", hs)
        self.b_send = QPushButton("Mostrar archivo (para WhatsApp)")
        self.b_send.clicked.connect(lambda: self.reveal(self.current_path, select=True))
        self.b_send.setEnabled(False)
        form.addRow("", self.b_send)

        fw = QWidget()
        fw.setLayout(form)
        fw.setFixedWidth(560)
        lay.addWidget(fw)

        # ---- derecha: vista previa
        self.preview = QLabel()
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumSize(360, 540)
        self.preview.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.preview.setStyleSheet("background:#111;border-radius:12px;")
        lay.addWidget(self.preview, 1)

        self._deb = QTimer(self)
        self._deb.setSingleShot(True)
        self._deb.timeout.connect(self.render_preview)
        for w in (self.nombre, self.fecha, self.frase):
            w.textChanged.connect(self.schedule)
        for w in (self.estilo, self.paleta, self.fuente):
            w.currentIndexChanged.connect(self.schedule)
        self.r_gen.toggled.connect(self.mode_changed)

        self.mode_changed()
        self.refresh_list()
        self.resize(1360, 840)

    # ------------------------------------------------------------ helpers
    def reveal(self, path, select=False):
        if not path:
            return
        if sys.platform.startswith("win"):
            if select and os.path.isfile(path):
                subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
            else:
                os.startfile(path if os.path.isdir(path) else os.path.dirname(path))

    def schedule(self):
        self._deb.start(250)

    def mode_changed(self):
        gen = self.r_gen.isChecked()
        for _, w in self.gen_rows:
            w.setEnabled(gen)
        self.own_row.setEnabled(not gen)
        self.schedule()

    def next_variation(self):
        self.semilla += 1
        self.schedule()

    def spec(self):
        return {
            "estilo": self.estilo.currentData(), "paleta": self.paleta.currentData(),
            "fuente": self.fuente.currentData(), "nombre": self.nombre.text().strip(),
            "fecha": self.fecha.text().strip(), "frase": self.frase.text().strip(),
            "semilla": self.semilla,
        }

    def design(self):
        """Regresa (imagen_diseño, cuadros) o (None, None)."""
        if self.r_gen.isChecked():
            return diseno.render(self.spec()), [dict(s) for s in diseno.SLOTS]
        if self.custom_img is None:
            return None, None
        return self.custom_img, self.custom_slots or core.default_slots()

    def render_preview(self):
        img, slots = self.design()
        if img is None:
            self.preview.setText("Elige tu JPG")
            self.preview.setStyleSheet("background:#111;border-radius:12px;color:#888;font-size:18px;")
            self._sheet = None
            return
        sheet = core.compose_sheet(img, slots, self.samples)
        self._sheet = sheet
        pm = pil2pix(sheet)
        self.preview.setPixmap(pm.scaled(self.preview.size() * 0.96, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.schedule()

    # ------------------------------------------------------------ JPG propio
    def pick_jpg(self):
        f, _ = QFileDialog.getOpenFileName(self, "Diseño", os.path.expanduser("~"), "Imágenes (*.jpg *.jpeg *.png)")
        if not f:
            return
        img = ImageOps.exif_transpose(Image.open(f)).convert("RGB")
        self.custom_img = img
        if not self.custom_slots:
            self.custom_slots = core.default_slots()
        self.r_own.setChecked(True)
        self.msg.setText("Ahora toca «Acomodar cuadros» y pon 1A/1B (foto 1) y 2A/2B (foto 2) sobre tu diseño.")
        self.schedule()

    def calibrate(self):
        if self.custom_img is None:
            self.pick_jpg()
            if self.custom_img is None:
                return
        dlg = CalibrateDialog(self.custom_img, self.custom_slots, self)
        if dlg.exec() == QDialog.Accepted and dlg.result_slots:
            self.custom_slots = dlg.result_slots
            self.msg.setText("Cuadros listos.")
            self.schedule()

    # ------------------------------------------------------------ lista / abrir
    def refresh_list(self):
        self.lst.clear()
        d = eventos.preparados_dir()
        files = sorted((f for f in os.listdir(d) if f.lower().endswith(eventos.EXT)),
                       key=lambda f: os.path.getmtime(os.path.join(d, f)), reverse=True)
        for f in files:
            p = os.path.join(d, f)
            try:
                info, prev = eventos.read_info(p)
            except Exception:
                continue
            it = QListWidgetItem(f"{info.get('nombre', f)}\n{info.get('fecha', '')}")
            if prev:
                pm = QPixmap()
                pm.loadFromData(prev)
                it.setIcon(QIcon(pm))
            it.setData(Qt.UserRole, p)
            self.lst.addItem(it)

    def open_item(self, it):
        self.load(it.data(Qt.UserRole))

    def open_file(self):
        f, _ = QFileDialog.getOpenFileName(self, "Abrir evento", eventos.preparados_dir(), "Evento (*.booth)")
        if f:
            self.load(f)

    def load(self, path):
        try:
            info, _ = eventos.read_info(path)
        except Exception as e:
            QMessageBox.warning(self, "Booth Eventos", f"No se pudo abrir:\n{e}")
            return
        self.current_path = path
        self.event_id = info.get("id") or uuid.uuid4().hex[:12]
        self.nombre.setText(info.get("nombre", ""))
        self.fecha.setText(info.get("fecha", ""))
        self.frase.setText(info.get("frase", ""))
        self.idioma.setCurrentIndex(0 if info.get("idioma", "es") == "es" else 1)
        sp = info.get("spec")
        if sp:
            self.r_gen.setChecked(True)
            self.estilo.setCurrentIndex(max(0, self.estilo.findData(sp.get("estilo"))))
            self.paleta.setCurrentIndex(max(0, self.paleta.findData(sp.get("paleta"))))
            self.fuente.setCurrentIndex(max(0, self.fuente.findData(sp.get("fuente"))))
            self.semilla = int(sp.get("semilla", 7))
            self.custom_img = None
        else:
            self.r_own.setChecked(True)
            self.custom_img = eventos.read_design(path)
            self.custom_slots = info.get("slots")
        self.b_send.setEnabled(True)
        self.msg.setText(f"Abierto: {os.path.basename(path)}")
        self.schedule()

    def new_event(self):
        self.current_path = None
        self.event_id = uuid.uuid4().hex[:12]
        for w in (self.nombre, self.fecha, self.frase):
            w.clear()
        self.custom_img = None
        self.custom_slots = None
        self.semilla = 7
        self.r_gen.setChecked(True)
        self.b_send.setEnabled(False)
        self.msg.setText("")
        self.nombre.setFocus()
        self.schedule()

    # ------------------------------------------------------------ guardar
    def save(self, ask=False):
        nombre = self.nombre.text().strip()
        if not nombre:
            self.msg.setText("Escribe el nombre del evento.")
            self.nombre.setFocus()
            return
        img, slots = self.design()
        if img is None:
            self.msg.setText("Elige tu JPG o cambia a «Crear diseño aquí».")
            return
        default = os.path.join(eventos.preparados_dir(), eventos.safe_name(nombre) + eventos.EXT)
        if ask:
            path, _ = QFileDialog.getSaveFileName(self, "Guardar evento", default, "Evento (*.booth)")
            if not path:
                return
            if not path.lower().endswith(eventos.EXT):
                path += eventos.EXT
        else:
            path = self.current_path if self.current_path and os.path.dirname(self.current_path) == eventos.preparados_dir() else default
        info = {
            "id": self.event_id, "nombre": nombre, "fecha": self.fecha.text().strip(),
            "frase": self.frase.text().strip(), "idioma": self.idioma.currentData(), "slots": slots,
        }
        if self.r_gen.isChecked():
            info["spec"] = self.spec()
        sheet = core.compose_sheet(img, slots, self.samples)
        try:
            eventos.pack(path, info, img, sheet)
        except Exception as e:
            QMessageBox.warning(self, "Booth Eventos", f"No se pudo guardar:\n{e}")
            return
        self.current_path = path
        self.b_send.setEnabled(True)
        self.msg.setText(f"Guardado: {path}\nMándalo por WhatsApp o cópialo a la microSD; la Surface lo detecta sola.")
        self.refresh_list()


def main_preparar():
    app = QApplication.instance() or QApplication(sys.argv)
    w = Preparar()
    w.show()
    return app.exec()
