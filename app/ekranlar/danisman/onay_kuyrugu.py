"""Danışman ders kayıt onay kuyruğu ekranı."""

from __future__ import annotations

from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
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
from app.tema import aktif_palet


class DanismanOnayKuyrugu(QWidget):
    def __init__(self, db: Veritabani):
        super().__init__()
        self.db = db
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(18, 16, 18, 16)
        self.lay.setSpacing(12)

        ust = QHBoxLayout()
        baslik = QLabel("Danışman Ders Kayıt Onay Kuyruğu")
        baslik.setObjectName("SayfaBaslik")
        ust.addWidget(baslik)
        ust.addStretch()
        self.btn_toplu_onay = QPushButton("✔  Tüm Bekleyenleri Onayla")
        self.btn_toplu_onay.setObjectName("BirincilBtn")
        self.btn_toplu_onay.clicked.connect(self.tumunu_onayla)
        ust.addWidget(self.btn_toplu_onay)
        btn_yenile = QPushButton("↻  Listeyi Yenile (F5)")
        btn_yenile.setObjectName("IkincilBtn")
        btn_yenile.clicked.connect(self.yenile)
        ust.addWidget(btn_yenile)
        self.lay.addLayout(ust)

        self.kart_lay = QHBoxLayout()
        self.kart_lay.setSpacing(12)
        self.lay.addLayout(self.kart_lay)

        kutu = QFrame()
        kutu.setObjectName("PortalKart")
        k_lay = QVBoxLayout(kutu)
        k_lay.setContentsMargins(14, 12, 14, 12)
        k_lay.addWidget(QLabel("<b>Onay Bekleyen Ders Seçimleri (Ret durumunda gerekçe girilmesi zorunludur)</b>"))

        self.tbl = QTableWidget(0, 7)
        self.tbl.setHorizontalHeaderLabels(
            ["Kayıt #", "Öğrenci No", "Ad Soyad", "Ders", "AKTS", "GNO", "Karar İşlemi"]
        )
        hdr = self.tbl.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.Stretch)
        hdr.setSectionResizeMode(3, QHeaderView.Stretch)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(5, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(6, QHeaderView.Fixed)
        self.tbl.setColumnWidth(6, 200)
        self.tbl.verticalHeader().setDefaultSectionSize(44)
        self.tbl.setEditTriggers(QTableWidget.NoEditTriggers)
        k_lay.addWidget(self.tbl, 1)
        self.lay.addWidget(kutu, 1)
        self.yenile()

    def yenile(self):
        while self.kart_lay.count():
            item = self.kart_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        kuyruk = self.db.sorgula("SELECT * FROM v_onay_kuyrugu ORDER BY olusturma")
        self._bekleyen_kayitlar = list(kuyruk)
        self.btn_toplu_onay.setEnabled(bool(kuyruk))
        danisan_sayisi = int((self.db.tek_satir("SELECT count(*)::int AS c FROM v_danisanlarim") or {}).get("c", 0))
        toplam_akts = sum(int(r["akts"] or 0) for r in kuyruk)

        p = aktif_palet()
        self.kart_lay.addWidget(bilgi_karti("Bekleyen Onay Talebi", f"{len(kuyruk)} Kayıt", "ONY", p["uyari_metin"]))
        self.kart_lay.addWidget(bilgi_karti("Onay Bekleyen AKTS", f"{toplam_akts} AKTS", "AKTS", p["vurgu"]))
        self.kart_lay.addWidget(bilgi_karti("Aktif Danışan Öğrenci", f"{danisan_sayisi} Öğrenci", "ÖĞR", p["basari_metin"]))
        self.tbl.setUpdatesEnabled(False)
        self.tbl.setRowCount(0)
        for r in kuyruk:
            row = self.tbl.rowCount()
            self.tbl.insertRow(row)
            self.tbl.setItem(row, 0, QTableWidgetItem(str(r["kayit_id"])))
            self.tbl.setItem(row, 1, QTableWidgetItem(str(r["ogrenci_no"])))
            self.tbl.setItem(row, 2, QTableWidgetItem(str(r["ad_soyad"])))
            self.tbl.setItem(row, 3, QTableWidgetItem(f"{r['ders_kod']} - {r['ders_ad']}"))
            self.tbl.setItem(row, 4, QTableWidgetItem(str(r["akts"])))
            gno_deger = r.get("gno")
            gno_item = QTableWidgetItem(str(gno_deger if gno_deger is not None else "-"))
            if gno_deger is not None and float(gno_deger) < 2.0:
                gno_item.setBackground(QBrush(QColor(p["hata_zemin"])))
                gno_item.setForeground(QBrush(QColor(p["hata_metin"])))
            self.tbl.setItem(row, 5, gno_item)

            w = QWidget()
            h = QHBoxLayout(w)
            h.setContentsMargins(6, 4, 6, 4)
            h.setSpacing(6)
            kid = r["kayit_id"]
            btn_onay = QPushButton("✔ Onayla")
            btn_onay.setObjectName("BirincilBtn")
            btn_onay.setMinimumWidth(84)
            btn_onay.clicked.connect(lambda _, x=kid: self.karar_ver(x, "onay"))
            btn_ret = QPushButton("✖ Reddet")
            btn_ret.setObjectName("TehlikeBtn")
            btn_ret.setMinimumWidth(84)
            btn_ret.clicked.connect(lambda _, x=kid: self.karar_ver(x, "red"))
            h.addWidget(btn_onay)
            h.addWidget(btn_ret)
            self.tbl.setCellWidget(row, 6, w)
        self.tbl.setUpdatesEnabled(True)

    def tumunu_onayla(self):
        kayitlar = getattr(self, "_bekleyen_kayitlar", [])
        if not kayitlar:
            return
        try:
            # Tüm onaylar tek transaction içinde: biri hata verirse hiçbiri kaydedilmez.
            with self.db.atomik() as cur:
                for r in kayitlar:
                    cur.execute("SELECT fn_danisman_karar_ben(%s, %s, %s)", (r["kayit_id"], "onay", None))
            QMessageBox.information(
                self,
                "Toplu Onay Tamamlandı",
                f"Bekleyen {len(kayitlar)} ders kayıt talebi başarıyla onaylandı.",
            )
            self.yenile()
        except Exception as e:
            hata_goster(self, "İşlem Engeli", e)
            self.yenile()

    def karar_ver(self, kayit_id: int, karar: str):
        gerekce = None
        if karar == "red":
            metin, ok = QInputDialog.getText(self, "Ret Gerekçesi", "Lütfen ret gerekçesini girin (zorunlu):")
            if not ok:
                return
            gerekce = metin.strip()
            if not gerekce:
                QMessageBox.warning(self, "Gerekçe Gerekli", "Ret kararı için gerekçe yazmalısınız.")
                return
        try:
            self.db.calistir("SELECT fn_danisman_karar_ben(%s, %s, %s)", (kayit_id, karar, gerekce))
            self.yenile()
        except Exception as e:
            hata_goster(self, "İşlem Engeli", e)
