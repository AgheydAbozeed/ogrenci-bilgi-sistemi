"""Öğrenci mezuniyet denetimi, önkoşul DAG haritası ve ACID simülatörü ekranı."""

from __future__ import annotations

from PySide6.QtCore import QSize
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.bilesenler import bilgi_karti
from app.cekirdek import Veritabani
from app.ekranlar.laboratuvar import AcidDeneGeriAlDialog
from app.ekranlar.ogrenci.onkosul_haritasi import OnkosulHaritasiWidget
from app.tema import OLCULER, aktif_palet, svg_ikon


class OgrenciMezuniyetSimulasyon(QWidget):
    def __init__(self, db: Veritabani):
        super().__init__()
        self.db = db
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(18, 16, 18, 16)
        self.lay.setSpacing(12)

        pal_ilk = aktif_palet()
        ust = QHBoxLayout()
        baslik = QLabel("Mezuniyetime Ne Kaldı? - Önkoşul DAG Haritası, Müfredat Denetimi ve ACID Simülasyonu")
        baslik.setObjectName("SayfaBaslik")
        ust.addWidget(baslik)
        ust.addStretch()

        btn_acid = QPushButton("  ACID 'Dene ve Geri Al' (ROLLBACK) Simülatörü")
        btn_acid.setIcon(svg_ikon("laboratuvar", "#FFFFFF", 16))
        btn_acid.setIconSize(QSize(16, 16))
        btn_acid.setObjectName("BirincilBtn")
        btn_acid.clicked.connect(lambda: AcidDeneGeriAlDialog(self.db, self).exec())
        ust.addWidget(btn_acid)

        btn_yenile = QPushButton("↻  Yenile (F5)")
        btn_yenile.setObjectName("IkincilBtn")
        btn_yenile.clicked.connect(self.yenile)
        ust.addWidget(btn_yenile)
        self.lay.addLayout(ust)

        self.kart_lay = QHBoxLayout()
        self.kart_lay.setSpacing(12)
        self.lay.addLayout(self.kart_lay)

        self.sekmeler = QTabWidget()

        self.dag_harita = OnkosulHaritasiWidget(self.db)
        self.sekmeler.addTab(
            self.dag_harita,
            svg_ikon("ag_haritasi", pal_ilk["vurgu"], 15),
            "  İnteraktif Önkoşul Haritası (QGraphicsScene)",
        )

        w_tablolar = QWidget()
        l_tab = QVBoxLayout(w_tablolar)
        l_tab.setContentsMargins(10, 10, 10, 10)
        l_tab.setSpacing(12)

        k1 = QFrame()
        k1.setObjectName("PortalKart")
        l1 = QVBoxLayout(k1)
        l1.setContentsMargins(14, 12, 14, 12)
        l1.addWidget(QLabel("<b>Müfredat ve Seçmeli Grup Denetimi (fn_mezuniyet_denetim_ben)</b>"))
        self.tbl_denetim = QTableWidget(0, 7)
        self.tbl_denetim.setHorizontalHeaderLabels(
            ["Grup Adı", "Tür", "Min Ders", "Min AKTS", "Sayılan Ders", "Sayılan AKTS", "Durum / Eksik"]
        )
        self.tbl_denetim.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl_denetim.verticalHeader().setDefaultSectionSize(OLCULER["tablo_satir_yukseklik"])
        self.tbl_denetim.setEditTriggers(QTableWidget.NoEditTriggers)
        l1.addWidget(self.tbl_denetim)
        l_tab.addWidget(k1, 1)

        k2 = QFrame()
        k2.setObjectName("PortalKart")
        l2 = QVBoxLayout(k2)
        l2.setContentsMargins(14, 12, 14, 12)
        l2.addWidget(QLabel("<b>Önkoşul DAG Topolojik Ders Planı (fn_ders_plani_ben)</b>"))
        self.tbl_plan = QTableWidget(0, 4)
        self.tbl_plan.setHorizontalHeaderLabels(["Önerilen Dönem Sırası", "Ders Kodu", "Ders Adı", "AKTS"])
        self.tbl_plan.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl_plan.verticalHeader().setDefaultSectionSize(OLCULER["tablo_satir_yukseklik"])
        self.tbl_plan.setEditTriggers(QTableWidget.NoEditTriggers)
        l2.addWidget(self.tbl_plan)
        l_tab.addWidget(k2, 1)

        self.sekmeler.addTab(
            w_tablolar,
            svg_ikon("notlar", pal_ilk["vurgu"], 15),
            "  Müfredat Grup Denetimi ve Dönemlik Plan Tablosu",
        )
        self.lay.addWidget(self.sekmeler, 1)

        self.yenile()

    def yenile(self):
        while self.kart_lay.count():
            it = self.kart_lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        ozet = self.db.tek_satir("SELECT * FROM fn_mezuniyet_ozet_ben()") or {}
        denetim = self.db.sorgula("SELECT * FROM fn_mezuniyet_denetim_ben()")
        plan = self.db.sorgula("SELECT * FROM fn_ders_plani_ben()")
        akts_lim = int((self.db.tek_satir("SELECT fn_akts_limit(fn_oturum_kisi_id()) AS lim") or {}).get("lim") or 30)

        ga = int(ozet.get("gecilen_akts") or 0)
        hedef_akts = int(ozet.get("gereken_akts") or 240)
        gno = float(ozet.get("gno") or 0.0)
        min_gno = float(ozet.get("min_gno") or 2.00)
        mezun_uygun = bool(ozet.get("mezuniyet_uygun"))
        max_donem = max(
            [int(p.get("donem_sira") or p.get("onerilen_donem") or p.get("donem_no") or 1) for p in plan],
            default=0,
        )

        pal = aktif_palet()
        self.kart_lay.addWidget(
            bilgi_karti(
                "Mezuniyet Durumu",
                "Mezun Olabilir ✔" if mezun_uygun else "Eksikler Var",
                "MZ",
                pal["basari_metin"] if mezun_uygun else pal["hata_metin"],
            )
        )
        self.kart_lay.addWidget(
            bilgi_karti(
                "AKTS (Geçilen / Hedef)",
                f"{ga} / {hedef_akts} (Limit: {akts_lim})",
                "AKTS",
                pal["basari_metin"] if ga >= hedef_akts else pal["vurgu"],
            )
        )
        self.kart_lay.addWidget(
            bilgi_karti(
                "AGNO (Mevcut / Min)",
                f"{gno:.2f} / {min_gno:.2f}",
                "A+",
                pal["basari_metin"] if gno >= min_gno else pal["hata_metin"],
            )
        )
        self.kart_lay.addWidget(bilgi_karti("DAG Kritik Yol", f"{max_donem} Dönem", "DAG", pal["vurgu"]))

        self.dag_harita.yukle()
        self.tbl_denetim.setRowCount(0)
        for d in denetim:
            r = self.tbl_denetim.rowCount()
            self.tbl_denetim.insertRow(r)
            self.tbl_denetim.setItem(r, 0, QTableWidgetItem(str(d.get("grup_ad") or "")))
            self.tbl_denetim.setItem(r, 1, QTableWidgetItem(str(d.get("tur") or "")))
            self.tbl_denetim.setItem(r, 2, QTableWidgetItem(str(d.get("min_ders") or 0)))
            self.tbl_denetim.setItem(r, 3, QTableWidgetItem(str(d.get("min_akts") or 0)))
            self.tbl_denetim.setItem(r, 4, QTableWidgetItem(str(d.get("sayilan_ders") or 0)))
            self.tbl_denetim.setItem(r, 5, QTableWidgetItem(str(d.get("sayilan_akts") or 0)))
            tamam_mi = d.get("durum") == "tamam" or d.get("tamam") is True
            eksik_metin = "✔ Tamam" if tamam_mi else f"✖ Eksik: {d.get('eksik') or d.get('eksik_aciklama') or ''}"
            it = QTableWidgetItem(eksik_metin)
            it.setBackground(QBrush(QColor(pal["basari_zemin"] if tamam_mi else pal["hata_zemin"])))
            it.setForeground(QBrush(QColor(pal["basari_metin"] if tamam_mi else pal["hata_metin"])))
            self.tbl_denetim.setItem(r, 6, it)

        self.tbl_plan.setRowCount(0)
        for p in plan:
            r = self.tbl_plan.rowCount()
            self.tbl_plan.insertRow(r)
            d_no = p.get("donem_sira") or p.get("onerilen_donem") or p.get("donem_no") or 1
            self.tbl_plan.setItem(r, 0, QTableWidgetItem(f"{d_no}. Dönem"))
            self.tbl_plan.setItem(r, 1, QTableWidgetItem(str(p.get("ders_kod") or p.get("kod") or "")))
            self.tbl_plan.setItem(r, 2, QTableWidgetItem(str(p.get("ders_ad") or p.get("ad") or "")))
            self.tbl_plan.setItem(r, 3, QTableWidgetItem(str(p.get("akts") or 0)))
