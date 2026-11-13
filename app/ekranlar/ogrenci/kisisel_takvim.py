"""Öğrenci kişisel bilgileri, akademik danışman bilgisi ve dönem takvimi ekranı."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.cekirdek import Veritabani
from app.tema import OLCULER, aktif_palet


class OgrenciKisiselVeTakvim(QWidget):
    def __init__(self, db: Veritabani):
        super().__init__()
        self.db = db
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(20, 18, 20, 20)
        self.lay.setSpacing(14)
        self.yenile()

    def yenile(self):
        pal = aktif_palet()
        while self.lay.count():
            item = self.lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                while item.layout().count():
                    sub = item.layout().takeAt(0)
                    if sub.widget():
                        sub.widget().deleteLater()

        baslik = QLabel("Kişisel Bilgiler, Akademik Danışman ve Dönem Takvimi")
        baslik.setObjectName("SayfaBaslik")
        self.lay.addWidget(baslik)

        profil = self.db.tek_satir(
            """SELECT o.ogrenci_no, o.giris_yili, k.ad || ' ' || k.soyad AS ad_soyad,
                      k.eposta, p.ad AS program_ad, b.ad AS bolum_ad
                 FROM ogrenci o
                 JOIN kisi k ON k.kisi_id = o.kisi_id
                 LEFT JOIN mufredat m ON m.mufredat_id = o.mufredat_id
                 LEFT JOIN program p ON p.program_id = m.program_id
                 LEFT JOIN bolum b ON b.bolum_id = p.bolum_id
                WHERE o.kisi_id = fn_oturum_kisi_id()"""
        ) or {}

        danisman = self.db.tek_satir(
            """SELECT ou.unvan || ' ' || k.ad || ' ' || k.soyad AS ad_soyad,
                      k.eposta, d.gecerlilik::text AS aralik
                 FROM danismanlik d
                 JOIN kisi k ON k.kisi_id = d.danisman_id
                 LEFT JOIN ogretim_uyesi ou ON ou.kisi_id = d.danisman_id
                WHERE d.ogrenci_id = fn_oturum_kisi_id()
                  AND d.gecerlilik @> current_date
                LIMIT 1"""
        ) or {}

        ust_lay = QHBoxLayout()
        ust_lay.setSpacing(16)

        k_kart = QFrame()
        k_kart.setObjectName("PortalKart")
        k_lay = QVBoxLayout(k_kart)
        k_lay.setContentsMargins(18, 16, 18, 16)
        lbl_kb = QLabel("Öğrenci Kimlik ve Bölüm Bilgileri")
        lbl_kb.setStyleSheet(f"color: {pal['vurgu']}; font-size: 12pt; font-weight: 700;")
        k_lay.addWidget(lbl_kb)

        satirlar_k = [
            ("Ad Soyad", profil.get("ad_soyad") or self.db.ad_soyad),
            ("Öğrenci Numarası", str(profil.get("ogrenci_no") or "-")),
            ("Fakülte / Bölüm", str(profil.get("bolum_ad") or "Bilgisayar ve Bilişim Fakültesi")),
            ("Program", str(profil.get("program_ad") or "Bilgisayar Mühendisliği")),
            ("Giriş Yılı", str(profil.get("giris_yili") or "-")),
            ("Kurumsal E-Posta", str(profil.get("eposta") or "-")),
        ]
        g1 = QGridLayout()
        g1.setSpacing(0)
        for i, (k, v) in enumerate(satirlar_k):
            bg = pal["zebra_zemin"] if i % 2 == 0 else pal["kart_zemin"]
            lk = QLabel(k)
            lk.setStyleSheet(
                f"background:{bg}; color:{pal['ikincil_metin']}; font-weight:600; "
                f"padding:7px 10px; border:1px solid {pal['kenarlik']};"
            )
            lv = QLabel(v)
            lv.setStyleSheet(
                f"background:{bg}; color:{pal['metin']}; font-weight:600; "
                f"padding:7px 10px; border:1px solid {pal['kenarlik']};"
            )
            g1.addWidget(lk, i, 0)
            g1.addWidget(lv, i, 1)
        k_lay.addLayout(g1)
        ust_lay.addWidget(k_kart, 1)

        d_kart = QFrame()
        d_kart.setObjectName("PortalKart")
        d_lay = QVBoxLayout(d_kart)
        d_lay.setContentsMargins(18, 16, 18, 16)
        lbl_db = QLabel("Akademik Danışman Bilgileri")
        lbl_db.setStyleSheet(f"color: {pal['vurgu']}; font-size: 12pt; font-weight: 700;")
        d_lay.addWidget(lbl_db)

        satirlar_d = [
            ("Danışman Ad Soyad", danisman.get("ad_soyad") or "Atanmamış"),
            ("Danışman E-Posta", danisman.get("eposta") or "-"),
            ("Görev Geçerlilik Aralığı", danisman.get("aralik") or "-"),
            ("Onay Yetkisi", "Ders Seçimi Kesinleştirme ve Ekle-Bırak Onayı"),
        ]
        g2 = QGridLayout()
        g2.setSpacing(0)
        for i, (k, v) in enumerate(satirlar_d):
            bg = pal["zebra_zemin"] if i % 2 == 0 else pal["kart_zemin"]
            lk = QLabel(k)
            lk.setStyleSheet(
                f"background:{bg}; color:{pal['ikincil_metin']}; font-weight:600; "
                f"padding:7px 10px; border:1px solid {pal['kenarlik']};"
            )
            lv = QLabel(v)
            lv.setStyleSheet(
                f"background:{bg}; color:{pal['metin']}; font-weight:600; "
                f"padding:7px 10px; border:1px solid {pal['kenarlik']};"
            )
            g2.addWidget(lk, i, 0)
            g2.addWidget(lv, i, 1)
        d_lay.addLayout(g2)
        ust_lay.addWidget(d_kart, 1)

        self.lay.addLayout(ust_lay)

        t_kart = QFrame()
        t_kart.setObjectName("PortalKart")
        t_lay = QVBoxLayout(t_kart)
        t_lay.setContentsMargins(18, 14, 18, 16)
        lbl_tb = QLabel("Akademik Dönem ve Kayıt / Ekle-Bırak Takvimi")
        lbl_tb.setStyleSheet(f"color: {pal['vurgu']}; font-size: 12pt; font-weight: 700;")
        t_lay.addWidget(lbl_tb)

        tbl = QTableWidget(0, 5)
        tbl.setHorizontalHeaderLabels(["Yıl", "Dönem", "Kayıt Başlangıç", "Kayıt Bitiş", "Ekle-Bırak Bitiş"])
        tbl.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        tbl.verticalHeader().setDefaultSectionSize(OLCULER["tablo_satir_yukseklik"])
        tbl.setEditTriggers(QTableWidget.NoEditTriggers)

        for r in self.db.sorgula("SELECT yil, tur, kayit_baslangic, kayit_bitis, ekle_birak_bitis FROM donem ORDER BY yil DESC, donem_id DESC"):
            row = tbl.rowCount()
            tbl.insertRow(row)
            tbl.setItem(row, 0, QTableWidgetItem(str(r["yil"])))
            tbl.setItem(row, 1, QTableWidgetItem(str(r["tur"]).upper()))
            tbl.setItem(row, 2, QTableWidgetItem(str(r["kayit_baslangic"])[:16]))
            tbl.setItem(row, 3, QTableWidgetItem(str(r["kayit_bitis"])[:16]))
            tbl.setItem(row, 4, QTableWidgetItem(str(r["ekle_birak_bitis"])[:16]))
        t_lay.addWidget(tbl)
        self.lay.addWidget(t_kart, 1)
