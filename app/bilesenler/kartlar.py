"""Özet bilgi ve hizmet kartı bileşenleri."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout

from app.tema import aktif_palet, ikon_adi_coz, svg_pixmap


def ort_harf_rozeti(deger) -> str:
    try:
        v = float(deger)
    except (TypeError, ValueError):
        return "-"
    if v >= 3.50:
        return "A+"
    if v >= 3.00:
        return "A"
    if v >= 2.50:
        return "B"
    if v >= 2.00:
        return "C"
    if v >= 1.00:
        return "D"
    return "F"


def bilgi_karti(baslik: str, deger: str, ikon: str = "A+", renk: str = "#2563EB") -> QFrame:
    pal = aktif_palet()
    kart = QFrame()
    kart.setObjectName("MetrikKutu")
    lay = QHBoxLayout(kart)
    lay.setContentsMargins(14, 12, 14, 12)
    lay.setSpacing(12)

    lbl_ikon = QLabel()
    lbl_ikon.setMinimumSize(50, 44)
    lbl_ikon.setAlignment(Qt.AlignCenter)
    lbl_ikon.setStyleSheet(
        f"color: {renk}; background-color: {pal['zebra_zemin']}; border: 1px solid {pal['kenarlik']}; "
        f"border-radius: 6px; font-size: 11pt; font-weight: 800; padding: 0 4px;"
    )
    svg_ad = ikon_adi_coz(ikon)
    if svg_ad:
        lbl_ikon.setPixmap(svg_pixmap(svg_ad, renk, 22))
    else:
        lbl_ikon.setText(ikon)
    lay.addWidget(lbl_ikon)

    v = QVBoxLayout()
    v.setSpacing(2)
    lbl_b = QLabel(baslik)
    lbl_b.setStyleSheet(f"color: {pal['ikincil_metin']}; font-size: 9.5pt; font-weight: 500;")
    lbl_d = QLabel(deger)
    lbl_d.setStyleSheet(f"color: {pal['metin']}; font-size: 14pt; font-weight: 700;")
    v.addWidget(lbl_b)
    v.addWidget(lbl_d)
    lay.addLayout(v, 1)
    return kart


class TiklanabilirHizmetKarti(QFrame):
    def __init__(self, ikon: str, renk: str, baslik: str, aciklama: str, callback):
        super().__init__()
        pal = aktif_palet()
        self.setObjectName("HizmetKart")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.callback = callback

        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(12)

        lbl_i = QLabel()
        lbl_i.setFixedSize(46, 46)
        lbl_i.setAlignment(Qt.AlignCenter)
        lbl_i.setStyleSheet(
            f"color: {renk}; font-size: 14pt; font-weight: 800; "
            f"border: 1.5px solid {renk}; border-radius: 8px; background-color: {pal['kart_zemin']};"
        )
        svg_ad = ikon_adi_coz(ikon)
        if svg_ad:
            lbl_i.setPixmap(svg_pixmap(svg_ad, renk, 22))
        else:
            lbl_i.setText(ikon)
        lay.addWidget(lbl_i, 0, Qt.AlignTop)

        v = QVBoxLayout()
        v.setSpacing(4)
        lbl_b = QLabel(baslik)
        lbl_b.setStyleSheet(f"color: {renk}; font-size: 11pt; font-weight: 700;")
        lbl_a = QLabel(aciklama)
        lbl_a.setWordWrap(True)
        lbl_a.setStyleSheet(f"color: {pal['ikincil_metin']}; font-size: 9.5pt;")
        v.addWidget(lbl_b)
        v.addWidget(lbl_a)
        lay.addLayout(v, 1)

    def mousePressEvent(self, event):
        if self.callback:
            self.callback()
        super().mousePressEvent(event)
