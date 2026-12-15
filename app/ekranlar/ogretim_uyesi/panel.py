"""Öğretim üyesi şube, değerlendirme bileşeni, not ve yoklama paneli."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QSplitter,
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


class OgretimUyesiPaneli(QWidget):
    def __init__(self, db: Veritabani):
        super().__init__()
        self.db = db
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(18, 16, 18, 16)
        self.lay.setSpacing(10)

        ust = QHBoxLayout()
        baslik = QLabel("Şube Yönetimi, Değerlendirme Bileşenleri, Not ve Yoklama")
        baslik.setObjectName("SayfaBaslik")
        ust.addWidget(baslik)
        ust.addStretch()

        ust.addWidget(QLabel("<b>Şube Seçin:</b>"))
        self.cmb_sube = QComboBox()
        self.cmb_sube.setMinimumWidth(260)
        self.cmb_sube.currentIndexChanged.connect(self.sube_yukle)
        ust.addWidget(self.cmb_sube)

        btn_bilesen = QPushButton("Vize (%40) + Final (%60) Tanımla")
        btn_bilesen.setObjectName("IkincilBtn")
        btn_bilesen.clicked.connect(self.varsayilan_bilesen)
        ust.addWidget(btn_bilesen)

        btn_ilan = QPushButton("Notları İlan Et")
        btn_ilan.setObjectName("BirincilBtn")
        btn_ilan.clicked.connect(self.notlari_ilan_et)
        ust.addWidget(btn_ilan)

        btn_hesapla = QPushButton("Harf Notlarını Hesapla")
        btn_hesapla.setObjectName("BirincilBtn")
        btn_hesapla.clicked.connect(self.harf_hesapla)
        ust.addWidget(btn_hesapla)
        self.lay.addLayout(ust)

        self.kart_lay = QHBoxLayout()
        self.kart_lay.setSpacing(12)
        self.lay.addLayout(self.kart_lay)

        splitter = QSplitter(Qt.Vertical)

        w_ogr = QFrame()
        w_ogr.setObjectName("PortalKart")
        l_ogr = QVBoxLayout(w_ogr)
        l_ogr.setContentsMargins(14, 10, 14, 10)
        l_ogr.addWidget(QLabel("<b>Şubedeki Öğrenciler (v_sube_ogrencileri)</b>"))
        self.tbl_ogr = QTableWidget(0, 6)
        self.tbl_ogr.setHorizontalHeaderLabels(
            ["Kayıt #", "Öğrenci No", "Ad Soyad", "Kayıt Durumu", "Ortalama / Harf", "İşlemler"]
        )
        self.tbl_ogr.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl_ogr.verticalHeader().setDefaultSectionSize(OLCULER["tablo_satir_yukseklik"])
        self.tbl_ogr.setEditTriggers(QTableWidget.NoEditTriggers)
        l_ogr.addWidget(self.tbl_ogr)
        splitter.addWidget(w_ogr)

        w_not = QFrame()
        w_not.setObjectName("PortalKart")
        l_not = QVBoxLayout(w_not)
        l_not.setContentsMargins(14, 10, 14, 10)
        l_not.addWidget(QLabel("<b>Şubedeki Not Kayıtları (Düzeltme ve gerekçeli silme işlemleri denetim loguna yazılır)</b>"))
        self.tbl_not = QTableWidget(0, 6)
        self.tbl_not.setHorizontalHeaderLabels(["Kayıt #", "Ders", "Bileşen", "Ağırlık", "Puan", "İlan Durumu / İşlem"])
        self.tbl_not.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl_not.verticalHeader().setDefaultSectionSize(42)
        self.tbl_not.setEditTriggers(QTableWidget.NoEditTriggers)
        l_not.addWidget(self.tbl_not)
        splitter.addWidget(w_not)

        self.lay.addWidget(splitter, 1)
        self.yenile()

    def yenile(self):
        self.cmb_sube.blockSignals(True)
        self.cmb_sube.clear()
        for s in self.db.sorgula("SELECT * FROM v_sube_listem ORDER BY donem_id DESC, ogrenci_sayisi DESC, ders_kod"):
            self.cmb_sube.addItem(
                f"{s['ders_kod']} - {s['ders_ad']} (Şube {s['sube_no']}) [{s['ogrenci_sayisi']} Öğr.]",
                s["sube_id"],
            )
        self.cmb_sube.blockSignals(False)
        self.sube_yukle()

    def sube_yukle(self):
        sube_id = self.cmb_sube.currentData()
        if not sube_id:
            self.tbl_ogr.setRowCount(0)
            self.tbl_not.setRowCount(0)
            return

        bilesenler = self.db.sorgula("SELECT * FROM v_bilesenler WHERE sube_id = %s ORDER BY bilesen_id", (sube_id,))
        ogrenciler = self.db.sorgula("SELECT * FROM v_sube_ogrencileri WHERE sube_id = %s ORDER BY ogrenci_no", (sube_id,))

        pal = aktif_palet()
        self.tbl_ogr.setUpdatesEnabled(False)
        self.tbl_ogr.setRowCount(0)
        for o in ogrenciler:
            r = self.tbl_ogr.rowCount()
            self.tbl_ogr.insertRow(r)
            self.tbl_ogr.setItem(r, 0, QTableWidgetItem(str(o["kayit_id"])))
            self.tbl_ogr.setItem(r, 1, QTableWidgetItem(str(o["ogrenci_no"])))
            self.tbl_ogr.setItem(r, 2, QTableWidgetItem(str(o["ad_soyad"])))
            self.tbl_ogr.setItem(r, 3, QTableWidgetItem(str(o["durum"])))
            harf = o.get("harf")
            ort = o.get("ortalama_puan")
            if harf:
                sonuc_it = QTableWidgetItem(f"{ort} ({harf})")
                gecti = harf not in ("FD", "FF")
                sonuc_it.setBackground(QBrush(QColor(pal["basari_zemin"] if gecti else pal["hata_zemin"])))
                sonuc_it.setForeground(QBrush(QColor(pal["basari_metin"] if gecti else pal["hata_metin"])))
            else:
                sonuc_it = QTableWidgetItem("—")
            sonuc_it.setTextAlignment(Qt.AlignCenter)
            self.tbl_ogr.setItem(r, 4, sonuc_it)

            w = QWidget()
            h = QHBoxLayout(w)
            h.setContentsMargins(2, 2, 2, 2)
            kid = o["kayit_id"]
            btn_not = QPushButton("Not Gir")
            btn_not.setObjectName("BirincilBtn")
            btn_not.clicked.connect(lambda _, x=kid, b=bilesenler: self.not_gir_dlg(x, b))
            btn_yok = QPushButton("Yoklama (Katılmadı)")
            btn_yok.setObjectName("IkincilBtn")
            btn_yok.clicked.connect(lambda _, x=kid: self.yoklama_gir(x, False))
            h.addWidget(btn_not)
            h.addWidget(btn_yok)
            self.tbl_ogr.setCellWidget(r, 5, w)
        self.tbl_ogr.setUpdatesEnabled(True)

        notlar = self.db.sorgula(
            """SELECT nk.kayit_id, nk.bilesen_id, d.kod AS ders_kod, db.ad AS bilesen,
                      db.agirlik, nk.puan, nk.ilan_edildi
                 FROM not_kaydi nk
                 JOIN kayit k ON k.kayit_id = nk.kayit_id
                 JOIN ders d ON d.ders_id = k.ders_id
                 JOIN degerlendirme_bileseni db ON db.bilesen_id = nk.bilesen_id
                WHERE nk.sube_id = %s ORDER BY nk.kayit_id, nk.bilesen_id""",
            (sube_id,),
        )
        self.tbl_not.setUpdatesEnabled(False)
        self.tbl_not.setRowCount(0)
        for n in notlar:
            r = self.tbl_not.rowCount()
            self.tbl_not.insertRow(r)
            self.tbl_not.setItem(r, 0, QTableWidgetItem(str(n["kayit_id"])))
            self.tbl_not.setItem(r, 1, QTableWidgetItem(str(n["ders_kod"])))
            self.tbl_not.setItem(r, 2, QTableWidgetItem(str(n["bilesen"])))
            self.tbl_not.setItem(r, 3, QTableWidgetItem(str(n["agirlik"])))
            self.tbl_not.setItem(r, 4, QTableWidgetItem(str(n["puan"])))

            pal = aktif_palet()
            kid, bid = n["kayit_id"], n["bilesen_id"]
            w_islem = QWidget()
            h_islem = QHBoxLayout(w_islem)
            h_islem.setContentsMargins(4, 2, 4, 2)
            h_islem.setSpacing(6)
            if n["ilan_edildi"]:
                btn_d = QPushButton("Gerekçeli Düzelt")
                btn_d.setObjectName("IkincilBtn")
                btn_d.clicked.connect(lambda _, k=kid, b=bid: self.not_duzelt_dlg(k, b))
                h_islem.addWidget(btn_d)
            else:
                lbl_t = QLabel("Taslak")
                lbl_t.setStyleSheet(
                    f"background:{pal['uyari_zemin']}; color:{pal['uyari_metin']}; "
                    "padding:2px 6px; border-radius:4px; font-weight:600;"
                )
                h_islem.addWidget(lbl_t)
            btn_sil = QPushButton("Sil")
            btn_sil.setObjectName("TehlikeBtn")
            btn_sil.clicked.connect(lambda _, k=kid, b=bid: self.not_sil_dlg(k, b))
            h_islem.addWidget(btn_sil)
            self.tbl_not.setCellWidget(r, 5, w_islem)
        self.tbl_not.setUpdatesEnabled(True)

        pal = aktif_palet()
        _kartlari_temizle(self.kart_lay)
        self.kart_lay.addWidget(bilgi_karti("Aktif Şubelerim", f"{self.cmb_sube.count()} Şube", "ŞB", pal["vurgu"]))
        self.kart_lay.addWidget(bilgi_karti("Şubedeki Öğrenci", f"{self.tbl_ogr.rowCount()} Öğrenci", "ÖĞR", pal["basari_metin"]))
        self.kart_lay.addWidget(bilgi_karti("Girilen Not Kaydı", f"{self.tbl_not.rowCount()} Not", "NOT", pal["vurgu"]))

    def varsayilan_bilesen(self):
        sube_id = self.cmb_sube.currentData()
        if not sube_id:
            return
        try:
            self.db.calistir(
                "SELECT fn_bilesenleri_belirle(%s, ARRAY['Vize','Final'], ARRAY[40, 60])", (sube_id,)
            )
            QMessageBox.information(self, "Başarılı ✔", "Vize (%40) ve Final (%60) bileşenleri tanımlandı.")
            self.sube_yukle()
        except Exception as e:
            hata_goster(self, "Kural Engeli", e)

    def not_gir_dlg(self, kayit_id: int, bilesenler: list[dict]):
        if not bilesenler:
            QMessageBox.warning(self, "Bileşen Yok", "Önce üstteki 'Vize (%40) + Final (%60) Tanımla' butonuna basın.")
            return
        adlar = [f"{b['ad']} (%{b['agirlik']})" for b in bilesenler]
        secim, ok = QInputDialog.getItem(self, "Bileşen Seç", "Not girilecek bileşen:", adlar, 0, False)
        if not ok:
            return
        gerekce = gerekce.strip()
        if not gerekce:
            QMessageBox.warning(self, "Gerekçe Gerekli", "Not silme işlemi için gerekçe yazmalısınız.")
            return
        bilesen_id = bilesenler[adlar.index(secim)]["bilesen_id"]
        puan, ok2 = QInputDialog.getDouble(self, "Puan Gir", "Puan (0-100):", 80, 0, 100, 1)
        if not ok2:
            return
        try:
            self.db.calistir("SELECT fn_not_gir(%s::int, %s::int, %s::numeric)", (kayit_id, bilesen_id, puan))
            self.sube_yukle()
        except Exception as e:
            hata_goster(self, "Kural Engeli", e)

    def not_duzelt_dlg(self, kayit_id: int, bilesen_id: int):
        puan, ok = QInputDialog.getDouble(self, "Yeni Puan", "Düzeltilmiş Puan (0-100):", 85, 0, 100, 1)
        if not ok:
            return
        gerekce = gerekce.strip()
        if not gerekce:
            QMessageBox.warning(self, "Gerekçe Gerekli", "Not silme işlemi için gerekçe yazmalısınız.")
            return
        gerekce, ok2 = QInputDialog.getText(self, "Zorunlu Gerekçe", "Düzeltme gerekçesi (Denetim loguna yazılır):")
        if not ok2:
            return
        gerekce = gerekce.strip()
        if not gerekce:
            QMessageBox.warning(self, "Gerekçe Gerekli", "Not düzeltmesi için gerekçe yazmalısınız.")
            return
        try:
            self.db.calistir("SELECT fn_not_duzelt(%s::int, %s::int, %s::numeric, %s)", (kayit_id, bilesen_id, puan, gerekce))
            QMessageBox.information(self, "Düzeltildi ✔", "Not güncellendi ve denetim loguna gerekçe işlendi.")
            self.sube_yukle()
        except Exception as e:
            hata_goster(self, "Kural Engeli", e)

    def not_sil_dlg(self, kayit_id: int, bilesen_id: int):
        gerekce, ok = QInputDialog.getText(
            self,
            "Not Silme Gerekçesi",
            "Silme gerekçesini girin (denetim_log tablosuna yazılır ve yönetici tarafından geri alınabilir):",
        )
        if not ok:
            return
        gerekce = gerekce.strip()
        if not gerekce:
            QMessageBox.warning(self, "Gerekçe Gerekli", "Not silme işlemi için gerekçe yazmalısınız.")
            return
        try:
            self.db.calistir("SELECT fn_not_sil(%s::int, %s::int, %s)", (kayit_id, bilesen_id, gerekce))
            QMessageBox.information(
                self,
                "Not Silindi",
                "Not kaydı silindi ve eski görüntüsü denetim loguna kaydedildi.",
            )
            self.sube_yukle()
        except Exception as e:
            hata_goster(self, "Kural Engeli", e)

    def yoklama_gir(self, kayit_id: int, katildi: bool):
        try:
            self.db.calistir("SELECT fn_yoklama_gir(%s, %s, %s)", (kayit_id, date.today(), katildi))
            QMessageBox.information(self, "Yoklama İşlendi", f"Bugün ({date.today()}) için yoklama kaydedildi.")
        except Exception as e:
            hata_goster(self, "Hata", e)

    def notlari_ilan_et(self):
        sube_id = self.cmb_sube.currentData()
        if not sube_id:
            return
        try:
            r = self.db.calistir("SELECT fn_not_ilan_et(%s) AS adet", (sube_id,))
            QMessageBox.information(self, "İlan Edildi ✔", f"{r[0]['adet']} adet taslak not ilan edildi.")
            self.sube_yukle()
        except Exception as e:
            hata_goster(self, "Hata", e)

    def harf_hesapla(self):
        sube_id = self.cmb_sube.currentData()
        if not sube_id:
            return
        try:
            r = self.db.calistir("SELECT * FROM fn_sonuclari_hesapla(%s)", (sube_id,))[0]
            self.sube_yukle()
            QMessageBox.information(
                self,
                "Sonuçlar Hesaplandı ✔",
                f"Hesaplanan Öğrenci: {r['hesaplanan']}\nEksik Bileşenli Öğrenci: {r['eksik']}",
            )
        except Exception as e:
            hata_goster(self, "Hata", e)
