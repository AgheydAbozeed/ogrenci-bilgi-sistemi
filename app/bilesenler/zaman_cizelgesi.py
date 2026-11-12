"""Dönem ilerleme çizgisi ve ders saati çözümleyici."""

from __future__ import annotations

import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from app.tema import aktif_palet

GUN_KISA_HARITA = {
    "pzt": (0, "Pazartesi"),
    "sal": (1, "Salı"),
    "car": (2, "Çarşamba"),
    "çar": (2, "Çarşamba"),
    "per": (3, "Perşembe"),
    "cum": (4, "Cuma"),
}


def saat_metni_coz(saatler_str: str) -> list[tuple[int, int, str]]:
    """
    'Pzt 1, Pzt 2, Car 3' veya 'Pzt 09:00-11:00' biçimindeki metni
    [(gun_idx_0_4, saat_idx_0_7, gun_tam_ad), ...] listesine çevirir.
    """
    sonuc = []
    if not saatler_str or saatler_str == "-":
        return sonuc
    for parca in saatler_str.split(","):
        p = parca.strip()
        m1 = re.match(r"^([A-Za-zÇĞİÖŞÜçğıöşü]+)\s+(\d{1,2})$", p)
        if m1:
            g_kisa = m1.group(1).lower()[:3]
            saat_no = int(m1.group(2))
            if g_kisa in GUN_KISA_HARITA and 1 <= saat_no <= 8:
                g_idx, g_ad = GUN_KISA_HARITA[g_kisa]
                sonuc.append((g_idx, saat_no - 1, g_ad))
            continue
        m2 = re.search(r"([A-Za-zÇĞİÖŞÜçğıöşü]+)\s+(\d{1,2}):\d{2}\s*[-–]\s*(\d{1,2}):\d{2}", p)
        if m2:
            g_kisa = m2.group(1).lower()[:3]
            bas, bit = int(m2.group(2)), int(m2.group(3))
            if g_kisa in GUN_KISA_HARITA:
                g_idx, g_ad = GUN_KISA_HARITA[g_kisa]
                for h in range(max(9, bas), min(17, bit)):
                    sonuc.append((g_idx, h - 9, g_ad))
    return sonuc


class DonemTimelineWidget(QWidget):
    def __init__(self, donemler):
        super().__init__()
        self.donemler = donemler[:6]
        self.setFixedHeight(78)

    def paintEvent(self, event):
        pal = aktif_palet()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, n = self.width(), 6
        adim = w / n
        xs = [int(adim * i + adim / 2) for i in range(n)]
        y_cizgi = 20
        aktif_sayisi = len(self.donemler)

        p.setPen(QPen(QColor(pal["kenarlik"]), 2))
        p.drawLine(24, y_cizgi, w - 24, y_cizgi)

        if aktif_sayisi > 0:
            son_x = xs[min(aktif_sayisi - 1, n - 1)]
            p.setPen(QPen(QColor("#15803D"), 2))
            p.drawLine(24, y_cizgi, son_x, y_cizgi)

        tur_ad = {"guz": "Güz Dönemi", "bahar": "Bahar Dönemi", "yaz": "Yaz Dönemi"}
        font = self.font()

        for i, x in enumerate(xs):
            p.setPen(Qt.NoPen)
            if i < aktif_sayisi:
                if i == 0:
                    p.setBrush(QColor("#15803D"))
                    p.drawEllipse(x - 7, y_cizgi - 7, 14, 14)
                else:
                    p.setBrush(QColor("#22C55E"))
                    p.drawEllipse(x - 5, y_cizgi - 5, 10, 10)

                d = self.donemler[i]
                yil_str = f"{d['yil']}-{int(d['yil'])+1}"
                tur_str = tur_ad.get(d["tur"], str(d["tur"]))

                p.setPen(QColor(pal["ikincil_metin"]))
                font.setPointSize(9)
                font.setBold(False)
                p.setFont(font)
                p.drawText(int(x - adim / 2), y_cizgi + 14, int(adim), 18, Qt.AlignCenter, yil_str)

                p.setPen(QColor(pal["metin"]))
                font.setPointSize(9)
                p.setFont(font)
                p.drawText(int(x - adim / 2), y_cizgi + 30, int(adim), 18, Qt.AlignCenter, tur_str)
            else:
                p.setBrush(QColor(pal["kenarlik"]))
                p.drawEllipse(x - 5, y_cizgi - 5, 10, 10)
