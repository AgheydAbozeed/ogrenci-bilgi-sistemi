"""Öğrenci ve akademisyen giriş penceresi."""

from __future__ import annotations

import os
from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.cekirdek import Veritabani
from app.tema import aktif_palet, svg_ikon

ROL_ADLARI = {
    "rol_ogrenci": "Öğrenci",
    "rol_danisman": "Akademik Danışman",
    "rol_ogretim_uyesi": "Öğretim Üyesi",
    "rol_sekreter": "Bölüm Sekreteri",
    "rol_yonetici": "Sistem Yöneticisi",
}


class GirisPenceresi(QDialog):
    """
    Öğrenci / Akademisyen seçmeli, 5 haneli numara + şifre ('123456') doğrulamalı
    kurumsal giriş ekranı.
    """

    def __init__(self, db: Veritabani):
        super().__init__()
        self.db = db
        self.giris_turu = "ogrenci"  # 'ogrenci' veya 'akademisyen'
        self.demo_modu = os.getenv("OBS_DEMO", "1") == "1"
        self.kullanicilar = self.db.demo_kullanicilar() if self.demo_modu else []

        self.setWindowTitle("OBS - Giriş")
        self.setFixedSize(500, 495)

        ana = QVBoxLayout(self)
        ana.setContentsMargins(0, 0, 0, 0)
        ana.setSpacing(0)

        ust_bant = QFrame()
        ust_bant.setObjectName("GirisUstBant")
        ust_bant.setStyleSheet(
            "QFrame#GirisUstBant { background-color: #0F172A; border: none; }"
        )
        ub_lay = QHBoxLayout(ust_bant)
        ub_lay.setContentsMargins(24, 18, 24, 18)
        ub_lay.setSpacing(14)

        lbl_arma = QLabel("OBS")
        lbl_arma.setFixedSize(44, 44)
        lbl_arma.setAlignment(Qt.AlignCenter)
        lbl_arma.setStyleSheet(
            "background-color: #2563EB; color: #FFFFFF; font-size: 11pt; "
            "font-weight: 800; border-radius: 10px; border: none;"
        )
        ub_lay.addWidget(lbl_arma)

        ub_metin = QVBoxLayout()
        ub_metin.setSpacing(3)
        lbl_b = QLabel("ÖĞRENCİ BİLGİ SİSTEMİ PORTALI")
        lbl_b.setStyleSheet(
            "color: #FFFFFF; font-size: 13pt; font-weight: 800; "
            "letter-spacing: 0.4px; border: none; background: transparent;"
        )
        lbl_a = QLabel("Öğrenci ve Akademisyen Merkezi Kimlik Doğrulama Sistemi")
        lbl_a.setStyleSheet(
            "color: #94A3B8; font-size: 9pt; font-weight: 500; "
            "border: none; background: transparent;"
        )
        ub_metin.addWidget(lbl_b)
        ub_metin.addWidget(lbl_a)
        ub_lay.addLayout(ub_metin, 1)
        ana.addWidget(ust_bant)

        govde_kap = QWidget()
        govde_lay = QVBoxLayout(govde_kap)
        govde_lay.setContentsMargins(20, 18, 20, 20)
        govde_lay.setSpacing(0)

        p = aktif_palet()
        kart = QFrame()
        kart.setObjectName("PortalKart")
        lay = QVBoxLayout(kart)
        lay.setContentsMargins(22, 20, 22, 20)
        lay.setSpacing(12)

        tur_cerceve = QFrame()
        tur_cerceve.setObjectName("GirisTurSecici")
        tur_cerceve.setStyleSheet(
            f"QFrame#GirisTurSecici {{ background-color: {p['zebra_zemin']}; "
            f"border: 1px solid {p['kenarlik']}; border-radius: 8px; }}"
        )
        tur_lay = QHBoxLayout(tur_cerceve)
        tur_lay.setContentsMargins(4, 4, 4, 4)
        tur_lay.setSpacing(6)
        self.btn_tur_ogr = QPushButton("Öğrenci Girişi")
        self.btn_tur_ogr.setMinimumHeight(34)
        self.btn_tur_ogr.setCursor(Qt.PointingHandCursor)
        self.btn_tur_ogr.clicked.connect(lambda: self._tur_sec("ogrenci"))

        self.btn_tur_aka = QPushButton("Akademisyen / Personel Girişi")
        self.btn_tur_aka.setMinimumHeight(34)
        self.btn_tur_aka.setCursor(Qt.PointingHandCursor)
        self.btn_tur_aka.clicked.connect(lambda: self._tur_sec("akademisyen"))

        tur_lay.addWidget(self.btn_tur_ogr, 1)
        tur_lay.addWidget(self.btn_tur_aka, 1)
        lay.addWidget(tur_cerceve)

        self.lbl_no_baslik = QLabel("Öğrenci Numarası (5 Haneli — [Yıl][Bölüm][Sıra])")
        self.lbl_no_baslik.setStyleSheet(
            f"color: {p['metin']}; font-size: 9.5pt; font-weight: 700; border: none;"
        )
        lay.addWidget(self.lbl_no_baslik)

        self.txt_no = QLineEdit()
        self.txt_no.setMinimumHeight(36)
        self.txt_no.setMaxLength(12)
        self.txt_no.textChanged.connect(self._numara_degisti)
        lay.addWidget(self.txt_no)

        lbl_sifre_baslik = QLabel("Şifre")
        lbl_sifre_baslik.setStyleSheet(
            f"color: {p['metin']}; font-size: 9.5pt; font-weight: 700; border: none;"
        )
        lay.addWidget(lbl_sifre_baslik)
        sifre_lay = QHBoxLayout()
        sifre_lay.setSpacing(8)
        self.txt_sifre = QLineEdit()
        self.txt_sifre.setMinimumHeight(36)
        self.txt_sifre.setEchoMode(QLineEdit.Password)
        self.txt_sifre.setPlaceholderText("Şifrenizi girin (Varsayılan: 123456)")
        self.txt_sifre.returnPressed.connect(self.kabul)
        sifre_lay.addWidget(self.txt_sifre, 1)

        self.btn_goz = QPushButton("Göster")
        self.btn_goz.setObjectName("IkincilBtn")
        self.btn_goz.setMinimumSize(76, 36)
        self.btn_goz.setCursor(Qt.PointingHandCursor)
        self.btn_goz.setToolTip("Şifreyi Göster / Gizle")
        self.btn_goz.clicked.connect(self._sifre_gorunurluk_degistir)
        sifre_lay.addWidget(self.btn_goz)
        lay.addLayout(sifre_lay)

        self.rol_kap = QWidget()
        rol_v = QVBoxLayout(self.rol_kap)
        rol_v.setContentsMargins(0, 2, 0, 2)
        rol_v.setSpacing(6)
        lbl_rol_b = QLabel("Oturum Rolü")
        lbl_rol_b.setStyleSheet(
            f"color: {p['metin']}; font-size: 9.5pt; font-weight: 700; border: none;"
        )
        rol_v.addWidget(lbl_rol_b)
        self.cmb_rol = QComboBox()
        self.cmb_rol.setMinimumHeight(36)
        rol_v.addWidget(self.cmb_rol)
        lay.addWidget(self.rol_kap)

        self.rehber_kutu = QFrame()
        self.rehber_kutu.setObjectName("GirisDemoKutu")
        self.rehber_kutu.setStyleSheet(
            f"QFrame#GirisDemoKutu {{ background-color: {p['zebra_zemin']}; "
            f"border: 1px solid {p['kenarlik']}; border-radius: 8px; }}"
        )
        rehber_lay = QHBoxLayout(self.rehber_kutu)
        rehber_lay.setContentsMargins(10, 8, 10, 8)
        rehber_lay.setSpacing(8)
        lbl_rehber = QLabel("Hızlı Hesap:")
        lbl_rehber.setStyleSheet(
            f"color: {p['ikincil_metin']}; font-size: 9pt; font-weight: 700; border: none; background: transparent;"
        )
        rehber_lay.addWidget(lbl_rehber)
        self.cmb_hizli = QComboBox()
        self.cmb_hizli.setMinimumHeight(34)
        self.cmb_hizli.currentIndexChanged.connect(self._hizli_hesap_secildi)
        rehber_lay.addWidget(self.cmb_hizli, 1)
        self.rehber_kutu.setVisible(self.demo_modu)
        lay.addWidget(self.rehber_kutu)

        self.lbl_hata = QLabel("")
        self.lbl_hata.setStyleSheet(
            f"background-color: {p['hata_zemin']}; color: {p['hata_metin']}; "
            f"border: 1px solid {p['hata_metin']}; "
            "border-radius: 6px; padding: 6px 10px; font-weight: 600; font-size: 9pt;"
        )
        self.lbl_hata.setVisible(False)
        lay.addWidget(self.lbl_hata)

        lay.addStretch()
        btn_giris = QPushButton("Sisteme Giriş Yap")
        btn_giris.setObjectName("BirincilBtn")
        btn_giris.setMinimumHeight(40)
        btn_giris.setCursor(Qt.PointingHandCursor)
        btn_giris.clicked.connect(self.kabul)
        lay.addWidget(btn_giris)

        govde_lay.addWidget(kart, 1)
        ana.addWidget(govde_kap, 1)
        self._tur_sec("ogrenci")

    def _sifre_gorunurluk_degistir(self):
        if self.txt_sifre.echoMode() == QLineEdit.Password:
            self.txt_sifre.setEchoMode(QLineEdit.Normal)
            self.btn_goz.setText("Gizle")
        else:
            self.txt_sifre.setEchoMode(QLineEdit.Password)
            self.btn_goz.setText("Göster")

    def _tur_sec(self, tur: str):
        self.giris_turu = tur
        self.lbl_hata.setVisible(False)
        p = aktif_palet()
        secili_stil = (
            f"background-color: {p['vurgu']}; color: #FFFFFF; font-weight: 700; "
            "border: none; border-radius: 6px; font-size: 9.5pt;"
        )
        pasif_stil = (
            f"background-color: transparent; color: {p['ikincil_metin']}; font-weight: 600; "
            "border: none; border-radius: 6px; font-size: 9.5pt;"
        )
        if tur == "ogrenci":
            self.btn_tur_ogr.setStyleSheet(secili_stil)
            self.btn_tur_ogr.setIcon(svg_ikon("mezuniyet", "#FFFFFF", 16))
            self.btn_tur_ogr.setIconSize(QSize(16, 16))
            self.btn_tur_aka.setStyleSheet(pasif_stil)
            self.btn_tur_aka.setIcon(svg_ikon("ogretim_uyesi", p["ikincil_metin"], 16))
            self.btn_tur_aka.setIconSize(QSize(16, 16))
            self.lbl_no_baslik.setText("Öğrenci Numarası (5 Haneli — [Yıl][Bölüm][Sıra])")
            self.txt_no.setPlaceholderText("Örn: 23101, 24101, 25102")
            self.cmb_rol.setEnabled(False)
        else:
            self.btn_tur_aka.setStyleSheet(secili_stil)
            self.btn_tur_aka.setIcon(svg_ikon("ogretim_uyesi", "#FFFFFF", 16))
            self.btn_tur_aka.setIconSize(QSize(16, 16))
            self.btn_tur_ogr.setStyleSheet(pasif_stil)
            self.btn_tur_ogr.setIcon(svg_ikon("mezuniyet", p["ikincil_metin"], 16))
            self.btn_tur_ogr.setIconSize(QSize(16, 16))
            self.lbl_no_baslik.setText("Akademisyen / Personel Numarası (5 Haneli)")
            self.txt_no.setPlaceholderText("Örn: 10101 (Danışman/Hoca), 10001 (Sekreter), 10000 (Yönetici)")
            self.cmb_rol.setEnabled(True)

        self.cmb_hizli.blockSignals(True)
        self.cmb_hizli.clear()
        self.cmb_hizli.addItem("- Numarayı yazın veya listeden seçin -", None)
        uygunlar = [u for u in self.kullanicilar if u.get("giris_turu") == tur]
        for u in uygunlar:
            no = u.get("kullanici_no", "")
            ad = u.get("ad_soyad", "")
            if tur == "ogrenci":
                prog = (u.get("program_ad") or "").replace(" (Lisans)", "")
                etiket = f"{no} - {ad}" + (f" ({prog})" if prog else "")
            else:
                roller_str = ", ".join(ROL_ADLARI.get(r, r) for r in (u.get("roller") or []))
                etiket = f"{no} - {ad} [{roller_str}]"
            self.cmb_hizli.addItem(etiket, u)
        self.cmb_hizli.blockSignals(False)

        if self.demo_modu and uygunlar:
            self.cmb_hizli.setCurrentIndex(1)
            self._hizli_hesap_secildi()
        else:
            self.txt_no.clear()
            self.txt_sifre.setText("123456" if self.demo_modu else "")
            self._numara_degisti("")

    def _hizli_hesap_secildi(self):
        u = self.cmb_hizli.currentData()
        if not u:
            return
        self.txt_no.setText(str(u.get("kullanici_no") or ""))
        self.txt_sifre.setText("123456")
        self._numara_degisti(self.txt_no.text())

    def _numara_degisti(self, metin: str):
        self.lbl_hata.setVisible(False)
        k_no = metin.strip()
        self.cmb_rol.clear()
        eslesen = next(
            (
                u for u in self.kullanicilar
                if str(u.get("kullanici_no")) == k_no and u.get("giris_turu") == self.giris_turu
            ),
            None,
        )
        if eslesen:
            for r in (eslesen.get("roller") or []):
                self.cmb_rol.addItem(ROL_ADLARI.get(r, r), r)
        elif self.giris_turu == "ogrenci":
            self.cmb_rol.addItem(ROL_ADLARI["rol_ogrenci"], "rol_ogrenci")
        elif self.giris_turu == "akademisyen":
            for r_kod in ("rol_danisman", "rol_ogretim_uyesi", "rol_sekreter", "rol_yonetici"):
                self.cmb_rol.addItem(ROL_ADLARI[r_kod], r_kod)

    def kabul(self):
        try:
            kullanici = self.db.kimlik_dogrula(
                self.giris_turu,
                self.txt_no.text(),
                self.txt_sifre.text(),
            )
        except ValueError as e:
            self.lbl_hata.setText(f"✖  {e}")
            self.lbl_hata.setVisible(True)
            return

        roller = kullanici.get("roller") or []
        if self.giris_turu == "ogrenci":
            secili_rol = "rol_ogrenci"
        else:
            secili_rol = self.cmb_rol.currentData()
            if not secili_rol or secili_rol not in roller:
                secili_rol = roller[0] if roller else "rol_ogretim_uyesi"

        self.db.oturum_ayarla(
            kullanici["kisi_id"],
            kullanici["ad_soyad"],
            roller,
            secili_rol,
            str(kullanici.get("kullanici_no") or ""),
        )
        self.accept()
