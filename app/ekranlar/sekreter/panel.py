"""Bölüm sekreterliği danışman atama paneli."""

from __future__ import annotations

from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.bilesenler import bilgi_karti
from app.cekirdek import Veritabani
from app.pencere.hata_kutusu import hata_goster
from app.tema import OLCULER, aktif_palet


def _kartlari_temizle(lay: QHBoxLayout):
    while lay.count():
        it = lay.takeAt(0)
        if it.widget():
            it.widget().deleteLater()


class SekreterPaneli(QWidget):
    def __init__(self, db: Veritabani):
        super().__init__()
        self.db = db
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(18, 16, 18, 16)
        self.lay.setSpacing(12)

        ust = QHBoxLayout()
        baslik = QLabel("Bölüm Sekreterliği - Danışman Atama")
        baslik.setObjectName("SayfaBaslik")
        ust.addWidget(baslik)
        ust.addStretch()
        self.lay.addLayout(ust)

        self.kart_lay = QHBoxLayout()
        self.kart_lay.setSpacing(12)
        self.lay.addLayout(self.kart_lay)

        atama_kart = QFrame()
        atama_kart.setObjectName("PortalKart")
        a_lay = QHBoxLayout(atama_kart)
        a_lay.addWidget(QLabel("<b>Öğrenci:</b>"))
        self.cmb_ogr = QComboBox()
        a_lay.addWidget(self.cmb_ogr, 1)
        a_lay.addWidget(QLabel("<b>Yeni Danışman:</b>"))
        self.cmb_hoca = QComboBox()
        a_lay.addWidget(self.cmb_hoca, 1)
        btn_ata = QPushButton("Danışman Ata (EXCLUDE Korumalı)")
        btn_ata.setObjectName("BirincilBtn")
        btn_ata.clicked.connect(self.danisman_ata)
        a_lay.addWidget(btn_ata)
        self.lay.addWidget(atama_kart)

        self.tbl = QTableWidget(0, 4)
        self.tbl.setHorizontalHeaderLabels(
            ["Öğrenci (No - Ad Soyad)", "Danışman", "Geçerlilik Aralığı (daterange)", "Aktif mi?"]
        )
        self.tbl.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl.verticalHeader().setDefaultSectionSize(OLCULER["tablo_satir_yukseklik"])
        self.tbl.setEditTriggers(QTableWidget.NoEditTriggers)
        self.lay.addWidget(self.tbl, 1)
        self.yenile()

    def yenile(self):
        self.cmb_ogr.clear()
        for o in self.db.sorgula(
            "SELECT o.kisi_id, o.ogrenci_no, k.ad || ' ' || k.soyad AS ad "
            "FROM ogrenci o JOIN kisi k ON k.kisi_id = o.kisi_id ORDER BY o.ogrenci_no"
        ):
            self.cmb_ogr.addItem(f"{o['ogrenci_no']} - {o['ad']}", o["kisi_id"])

        self.cmb_hoca.clear()
        for h in self.db.sorgula(
            "SELECT ou.kisi_id, ou.unvan || ' ' || k.ad || ' ' || k.soyad AS ad "
            "FROM ogretim_uyesi ou JOIN kisi k ON k.kisi_id = ou.kisi_id ORDER BY ou.kisi_id"
        ):
            self.cmb_hoca.addItem(h["ad"], h["kisi_id"])

        self.tbl.setUpdatesEnabled(False)
        self.tbl.setRowCount(0)
        sorgu_dan = """
            SELECT o.ogrenci_no || ' — ' || ko.ad || ' ' || ko.soyad AS ogrenci_bilgi,
                   ou.unvan || ' ' || kd.ad || ' ' || kd.soyad AS danisman_bilgi,
                   d.gecerlilik::text AS aralik,
                   (d.gecerlilik @> current_date) AS aktif
              FROM danismanlik d
              JOIN ogrenci o ON o.kisi_id = d.ogrenci_id
              JOIN kisi ko ON ko.kisi_id = o.kisi_id
              JOIN ogretim_uyesi ou ON ou.kisi_id = d.danisman_id
              JOIN kisi kd ON kd.kisi_id = ou.kisi_id
             ORDER BY o.ogrenci_no, d.gecerlilik DESC
        """
        pal = aktif_palet()
        for d in self.db.sorgula(sorgu_dan):
            r = self.tbl.rowCount()
            self.tbl.insertRow(r)
            self.tbl.setItem(r, 0, QTableWidgetItem(str(d["ogrenci_bilgi"])))
            self.tbl.setItem(r, 1, QTableWidgetItem(str(d["danisman_bilgi"])))
            self.tbl.setItem(r, 2, QTableWidgetItem(str(d["aralik"])))
            a_it = QTableWidgetItem("✔ Aktif Atama" if d["aktif"] else "— Geçmiş Kayıt")
            a_it.setBackground(QBrush(QColor(pal["basari_zemin"] if d["aktif"] else pal["zebra_zemin"])))
            a_it.setForeground(QBrush(QColor(pal["basari_metin"] if d["aktif"] else pal["ikincil_metin"])))
            self.tbl.setItem(r, 3, a_it)
        self.tbl.setUpdatesEnabled(True)

        _kartlari_temizle(self.kart_lay)
        self.kart_lay.addWidget(bilgi_karti("Bölüm Öğrencileri", f"{self.cmb_ogr.count()} Öğrenci", "ÖĞR", pal["vurgu"]))
        self.kart_lay.addWidget(bilgi_karti("Bölüm Danışmanları", f"{self.cmb_hoca.count()} Hoca", "DNŞ", pal["basari_metin"]))
        self.kart_lay.addWidget(bilgi_karti("Atama Kayıtları", f"{self.tbl.rowCount()} Kayıt", "KYT", pal["vurgu"]))

    def danisman_ata(self):
        ogr_id = self.cmb_ogr.currentData()
        hoca_id = self.cmb_hoca.currentData()
        try:
            self.db.calistir("SELECT fn_danisman_ata(%s, %s, current_date)", (ogr_id, hoca_id))
            QMessageBox.information(self, "Atandı ✔", "Eski danışmanlık aralığı kapatıldı ve yeni danışman atandı.")
            self.yenile()
        except Exception as e:
            hata_goster(self, "Kural Engeli", e)
