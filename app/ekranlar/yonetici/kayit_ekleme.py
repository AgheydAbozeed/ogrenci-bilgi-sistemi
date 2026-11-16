"""Yönetici için öğrenci, akademisyen, ders ve şube ekleme paneli."""

from __future__ import annotations

import logging
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.bilesenler import bilgi_karti
from app.cekirdek import Veritabani
from app.pencere.hata_kutusu import hata_goster
from app.tema import OLCULER, aktif_palet, svg_ikon


def _kartlari_temizle(lay: QHBoxLayout):
    while lay.count():
        it = lay.takeAt(0)
        if it.widget():
            it.widget().deleteLater()


class YoneticiKayitEklemePaneli(QWidget):
    """Öğrenci, akademisyen, ders ve aktif dönem şubesi ekleme ekranı."""

    def __init__(self, db: Veritabani):
        super().__init__()
        self.db = db
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(18, 16, 18, 16)
        self.lay.setSpacing(12)

        pal_ilk = aktif_palet()
        ust = QHBoxLayout()
        baslik = QLabel("Kurumsal Kayıt Yönetimi: Öğrenci, Akademisyen, Ders ve Şube Ekle")
        baslik.setObjectName("SayfaBaslik")
        ust.addWidget(baslik)
        ust.addStretch()

        btn_yenile = QPushButton("↻  Tüm Listeleri Yenile (F5)")
        btn_yenile.setObjectName("IkincilBtn")
        btn_yenile.clicked.connect(self.yenile)
        ust.addWidget(btn_yenile)
        self.lay.addLayout(ust)

        self.kart_lay = QHBoxLayout()
        self.kart_lay.setSpacing(12)
        self.lay.addLayout(self.kart_lay)

        self.sekmeler = QTabWidget()
        self.sekmeler.addTab(
            self._ogrenci_sekmesi_olustur(),
            svg_ikon("mezuniyet", pal_ilk["vurgu"], 15),
            "  Öğrenci Ekle ve Listele",
        )
        self.sekmeler.addTab(
            self._ogretmen_sekmesi_olustur(),
            svg_ikon("ogretim_uyesi", pal_ilk["vurgu"], 15),
            "  Akademisyen / Öğretmen Ekle",
        )
        self.sekmeler.addTab(
            self._ders_sekmesi_olustur(),
            svg_ikon("ders_secimi", pal_ilk["vurgu"], 15),
            "  Ders ve Müfredat Ekle",
        )
        self.sekmeler.addTab(
            self._sube_sekmesi_olustur(),
            svg_ikon("takvim", pal_ilk["vurgu"], 15),
            "  Şube ve Ders Saati Aç",
        )
        self.lay.addWidget(self.sekmeler, 1)

        self.yenile()

    def _ogrenci_sekmesi_olustur(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(12, 12, 12, 12)
        v.setSpacing(10)

        form_kart = QFrame()
        form_kart.setObjectName("PortalKart")
        g = QGridLayout(form_kart)
        g.setContentsMargins(14, 12, 14, 12)
        g.setHorizontalSpacing(12)
        g.setVerticalSpacing(8)

        g.addWidget(QLabel("<b>Ad:</b>"), 0, 0)
        self.txt_ogr_ad = QLineEdit()
        self.txt_ogr_ad.setPlaceholderText("Örn: Kerem")
        g.addWidget(self.txt_ogr_ad, 0, 1)

        g.addWidget(QLabel("<b>Soyad:</b>"), 0, 2)
        self.txt_ogr_soyad = QLineEdit()
        self.txt_ogr_soyad.setPlaceholderText("Örn: Aydın")
        g.addWidget(self.txt_ogr_soyad, 0, 3)

        g.addWidget(QLabel("<b>Program / Bölüm:</b>"), 0, 4)
        self.cmb_ogr_prog = QComboBox()
        self.cmb_ogr_prog.currentIndexChanged.connect(self._otomatik_ogrenci_no_oner)
        g.addWidget(self.cmb_ogr_prog, 0, 5)

        g.addWidget(QLabel("<b>Giriş Yılı:</b>"), 1, 0)
        self.spn_ogr_yil = QSpinBox()
        self.spn_ogr_yil.setRange(2020, 2030)
        self.spn_ogr_yil.setValue(2025)
        self.spn_ogr_yil.valueChanged.connect(self._otomatik_ogrenci_no_oner)
        g.addWidget(self.spn_ogr_yil, 1, 1)

        g.addWidget(QLabel("<b>Öğrenci No (5 Hane):</b>"), 1, 2)
        no_lay = QHBoxLayout()
        no_lay.setSpacing(4)
        self.txt_ogr_no = QLineEdit()
        self.txt_ogr_no.setMaxLength(12)
        self.txt_ogr_no.textChanged.connect(self._ogr_no_degisti)
        no_lay.addWidget(self.txt_ogr_no, 1)
        btn_oto_no = QPushButton("↻")
        btn_oto_no.setObjectName("IkincilBtn")
        btn_oto_no.setFixedWidth(34)
        btn_oto_no.setToolTip("Giriş yılı ve bölüme göre sıradaki 5 haneli numarayı öner")
        btn_oto_no.clicked.connect(self._otomatik_ogrenci_no_oner)
        no_lay.addWidget(btn_oto_no)
        g.addLayout(no_lay, 1, 3)

        g.addWidget(QLabel("<b>Kurumsal E-Posta:</b>"), 1, 4)
        self.txt_ogr_eposta = QLineEdit()
        self.txt_ogr_eposta.setPlaceholderText("Örn: 25106@ogrenci.edu.tr")
        g.addWidget(self.txt_ogr_eposta, 1, 5)

        g.addWidget(QLabel("<b>Akademik Danışman:</b>"), 2, 0)
        self.cmb_ogr_danisman = QComboBox()
        g.addWidget(self.cmb_ogr_danisman, 2, 1, 1, 2)

        g.addWidget(QLabel("<b>Başlangıç Şifresi:</b>"), 2, 3)
        self.txt_ogr_sifre = QLineEdit("123456")
        g.addWidget(self.txt_ogr_sifre, 2, 4)

        btn_ekle = QPushButton("+  Yeni Öğrenciyi Sisteme Kaydet")
        btn_ekle.setObjectName("BirincilBtn")
        btn_ekle.setMinimumHeight(34)
        btn_ekle.clicked.connect(self.ogrenci_ekle)
        g.addWidget(btn_ekle, 2, 5)

        v.addWidget(form_kart)

        ara_lay = QHBoxLayout()
        ara_lay.addWidget(QLabel("<b>Sistemdeki Kayıtlı Öğrenciler (v_yonetici_ogrenciler)</b>"))
        ara_lay.addStretch()
        self.txt_ogr_ara = QLineEdit()
        self.txt_ogr_ara.setPlaceholderText("Öğrenci no, ad soyad veya bölüm ara...")
        self.txt_ogr_ara.setMinimumWidth(260)
        self.txt_ogr_ara.textChanged.connect(lambda m: self._tablo_filtrele(self.tbl_ogrenciler, m))
        ara_lay.addWidget(self.txt_ogr_ara)
        v.addLayout(ara_lay)

        self.tbl_ogrenciler = QTableWidget(0, 8)
        self.tbl_ogrenciler.setHorizontalHeaderLabels([
            "Öğrenci No", "Ad Soyad", "E-Posta", "Program / Bölüm",
            "Giriş Yılı", "Danışman", "GNO / AKTS", "Durum",
        ])
        self.tbl_ogrenciler.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl_ogrenciler.verticalHeader().setDefaultSectionSize(OLCULER["tablo_satir_yukseklik"])
        self.tbl_ogrenciler.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl_ogrenciler.setSelectionBehavior(QTableWidget.SelectRows)
        v.addWidget(self.tbl_ogrenciler, 1)
        return w

    def _ogretmen_sekmesi_olustur(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(12, 12, 12, 12)
        v.setSpacing(10)

        form_kart = QFrame()
        form_kart.setObjectName("PortalKart")
        g = QGridLayout(form_kart)
        g.setContentsMargins(14, 12, 14, 12)
        g.setHorizontalSpacing(12)
        g.setVerticalSpacing(8)

        g.addWidget(QLabel("<b>Unvan:</b>"), 0, 0)
        self.cmb_hoca_unvan = QComboBox()
        for u in ["Dr. Öğr. Üyesi", "Doç. Dr.", "Prof. Dr.", "Öğr. Gör. Dr.", "Arş. Gör."]:
            self.cmb_hoca_unvan.addItem(u, u)
        g.addWidget(self.cmb_hoca_unvan, 0, 1)

        g.addWidget(QLabel("<b>Ad:</b>"), 0, 2)
        self.txt_hoca_ad = QLineEdit()
        self.txt_hoca_ad.setPlaceholderText("Örn: Hakan")
        g.addWidget(self.txt_hoca_ad, 0, 3)

        g.addWidget(QLabel("<b>Soyad:</b>"), 0, 4)
        self.txt_hoca_soyad = QLineEdit()
        self.txt_hoca_soyad.setPlaceholderText("Örn: Tekin")
        g.addWidget(self.txt_hoca_soyad, 0, 5)

        g.addWidget(QLabel("<b>Bölüm:</b>"), 1, 0)
        self.cmb_hoca_bolum = QComboBox()
        self.cmb_hoca_bolum.currentIndexChanged.connect(self._otomatik_akademisyen_no_oner)
        g.addWidget(self.cmb_hoca_bolum, 1, 1)

        g.addWidget(QLabel("<b>Personel No (5 Hane):</b>"), 1, 2)
        no_lay = QHBoxLayout()
        no_lay.setSpacing(4)
        self.txt_hoca_no = QLineEdit()
        self.txt_hoca_no.setMaxLength(12)
        self.txt_hoca_no.textChanged.connect(self._hoca_no_degisti)
        no_lay.addWidget(self.txt_hoca_no, 1)
        btn_oto_hno = QPushButton("↻")
        btn_oto_hno.setObjectName("IkincilBtn")
        btn_oto_hno.setFixedWidth(34)
        btn_oto_hno.clicked.connect(self._otomatik_akademisyen_no_oner)
        no_lay.addWidget(btn_oto_hno)
        g.addLayout(no_lay, 1, 3)

        g.addWidget(QLabel("<b>Kurumsal E-Posta:</b>"), 1, 4)
        self.txt_hoca_eposta = QLineEdit()
        self.txt_hoca_eposta.setPlaceholderText("Örn: 10104@ornek.edu.tr")
        g.addWidget(self.txt_hoca_eposta, 1, 5)

        g.addWidget(QLabel("<b>Ek Yetki Rolü:</b>"), 2, 0)
        self.cmb_hoca_ekrol = QComboBox()
        self.cmb_hoca_ekrol.addItem("Yalnızca Öğretim Üyesi", None)
        self.cmb_hoca_ekrol.addItem("Öğretim Üyesi + Bölüm Sekreteri", "sekreter")
        self.cmb_hoca_ekrol.addItem("Öğretim Üyesi + Sistem Yöneticisi", "yonetici")
        g.addWidget(self.cmb_hoca_ekrol, 2, 1, 1, 2)

        g.addWidget(QLabel("<b>Başlangıç Şifresi:</b>"), 2, 3)
        self.txt_hoca_sifre = QLineEdit("123456")
        g.addWidget(self.txt_hoca_sifre, 2, 4)

        btn_ekle = QPushButton("+  Yeni Akademisyeni Kaydet")
        btn_ekle.setObjectName("BirincilBtn")
        btn_ekle.setMinimumHeight(34)
        btn_ekle.clicked.connect(self.ogretmen_ekle)
        g.addWidget(btn_ekle, 2, 5)

        v.addWidget(form_kart)

        v.addWidget(QLabel("<b>Sistemdeki Akademisyenler / Öğretim Üyeleri (v_yonetici_akademisyenler)</b>"))
        self.tbl_akademisyenler = QTableWidget(0, 7)
        self.tbl_akademisyenler.setHorizontalHeaderLabels([
            "Personel No", "Unvan", "Ad Soyad", "E-Posta", "Bölüm",
            "Aktif Dönem Şube Sayısı", "Danışan Öğrenci Sayısı",
        ])
        self.tbl_akademisyenler.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl_akademisyenler.verticalHeader().setDefaultSectionSize(OLCULER["tablo_satir_yukseklik"])
        self.tbl_akademisyenler.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl_akademisyenler.setSelectionBehavior(QTableWidget.SelectRows)
        v.addWidget(self.tbl_akademisyenler, 1)
        return w

    def _ders_sekmesi_olustur(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(12, 12, 12, 12)
        v.setSpacing(10)

        form_kart = QFrame()
        form_kart.setObjectName("PortalKart")
        g = QGridLayout(form_kart)
        g.setContentsMargins(14, 12, 14, 12)
        g.setHorizontalSpacing(12)
        g.setVerticalSpacing(8)

        g.addWidget(QLabel("<b>Ders Kodu:</b>"), 0, 0)
        self.txt_ders_kod = QLineEdit()
        self.txt_ders_kod.setPlaceholderText("Örn: BIL305")
        self.txt_ders_kod.setMaxLength(12)
        g.addWidget(self.txt_ders_kod, 0, 1)

        g.addWidget(QLabel("<b>Ders Adı:</b>"), 0, 2)
        self.txt_ders_ad = QLineEdit()
        self.txt_ders_ad.setPlaceholderText("Örn: Blokzincir ve Dağıtık Sistemler")
        g.addWidget(self.txt_ders_ad, 0, 3, 1, 3)

        g.addWidget(QLabel("<b>AKTS Kredisi:</b>"), 1, 0)
        self.spn_ders_akts = QSpinBox()
        self.spn_ders_akts.setRange(1, 15)
        self.spn_ders_akts.setValue(6)
        g.addWidget(self.spn_ders_akts, 1, 1)

        g.addWidget(QLabel("<b>Teorik / Uyg. Saat:</b>"), 1, 2)
        saat_lay = QHBoxLayout()
        self.spn_ders_teo = QSpinBox()
        self.spn_ders_teo.setRange(0, 10)
        self.spn_ders_teo.setValue(3)
        self.spn_ders_uyg = QSpinBox()
        self.spn_ders_uyg.setRange(0, 10)
        self.spn_ders_uyg.setValue(2)
        saat_lay.addWidget(self.spn_ders_teo)
        saat_lay.addWidget(QLabel("+"))
        saat_lay.addWidget(self.spn_ders_uyg)
        g.addLayout(saat_lay, 1, 3)

        g.addWidget(QLabel("<b>Yarıyıl / Tür:</b>"), 1, 4)
        yt_lay = QHBoxLayout()
        self.spn_ders_donem = QSpinBox()
        self.spn_ders_donem.setRange(1, 8)
        self.spn_ders_donem.setValue(5)
        self.spn_ders_donem.setSuffix(". Yarıyıl")
        self.cmb_ders_tur = QComboBox()
        self.cmb_ders_tur.addItem("Zorunlu Ders", "zorunlu")
        self.cmb_ders_tur.addItem("Seçmeli Ders", "secmeli")
        yt_lay.addWidget(self.spn_ders_donem)
        yt_lay.addWidget(self.cmb_ders_tur)
        g.addLayout(yt_lay, 1, 5)

        g.addWidget(QLabel("<b>Önkoşul Dersi:</b>"), 2, 0)
        onk_lay = QHBoxLayout()
        self.cmb_ders_onkosul = QComboBox()
        self.cmb_ders_minharf = QComboBox()
        for h in ["DD", "DC", "CC", "CB", "BB"]:
            self.cmb_ders_minharf.addItem(f"Min {h}", h)
        onk_lay.addWidget(self.cmb_ders_onkosul, 1)
        onk_lay.addWidget(self.cmb_ders_minharf)
        g.addLayout(onk_lay, 2, 1, 1, 2)

        g.addWidget(QLabel("<b>Aktif Dönem Şubesi:</b>"), 2, 3)
        sb_lay = QHBoxLayout()
        self.cmb_ders_sube_hoca = QComboBox()
        self.cmb_ders_gun = QComboBox()
        for idx, g_ad in enumerate(["Pzt", "Sal", "Çar", "Per", "Cum"], 1):
            self.cmb_ders_gun.addItem(g_ad, idx)
        self.spn_ders_saat = QSpinBox()
        self.spn_ders_saat.setRange(1, 8)
        self.spn_ders_saat.setValue(3)
        self.spn_ders_saat.setSuffix(". Saat")
        sb_lay.addWidget(self.cmb_ders_sube_hoca, 1)
        sb_lay.addWidget(self.cmb_ders_gun)
        sb_lay.addWidget(self.spn_ders_saat)
        g.addLayout(sb_lay, 2, 4)

        btn_ekle = QPushButton("+  Dersi Müfredata Kaydet")
        btn_ekle.setObjectName("BirincilBtn")
        btn_ekle.setMinimumHeight(34)
        btn_ekle.clicked.connect(self.ders_ekle)
        g.addWidget(btn_ekle, 2, 5)

        v.addWidget(form_kart)

        ara_lay = QHBoxLayout()
        ara_lay.addWidget(QLabel("<b>Müfredattaki Tüm Dersler ve Önkoşul Bağlantıları (v_yonetici_dersler)</b>"))
        ara_lay.addStretch()
        self.txt_ders_ara = QLineEdit()
        self.txt_ders_ara.setPlaceholderText("Ders kodu veya adı ara...")
        self.txt_ders_ara.setMinimumWidth(240)
        self.txt_ders_ara.textChanged.connect(lambda m: self._tablo_filtrele(self.tbl_dersler, m))
        ara_lay.addWidget(self.txt_ders_ara)
        v.addLayout(ara_lay)

        self.tbl_dersler = QTableWidget(0, 8)
        self.tbl_dersler.setHorizontalHeaderLabels([
            "Ders Kodu", "Ders Adı", "AKTS", "Saat (T+U)",
            "Yarıyıl", "Tür", "Önkoşul(lar)", "Aktif Şube",
        ])
        self.tbl_dersler.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl_dersler.verticalHeader().setDefaultSectionSize(OLCULER["tablo_satir_yukseklik"])
        self.tbl_dersler.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl_dersler.setSelectionBehavior(QTableWidget.SelectRows)
        v.addWidget(self.tbl_dersler, 1)
        return w

    def _sube_sekmesi_olustur(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(12, 12, 12, 12)
        v.setSpacing(10)

        form_kart = QFrame()
        form_kart.setObjectName("PortalKart")
        g = QGridLayout(form_kart)
        g.setContentsMargins(14, 12, 14, 12)
        g.setHorizontalSpacing(12)
        g.setVerticalSpacing(8)

        g.addWidget(QLabel("<b>Ders Seçin:</b>"), 0, 0)
        self.cmb_sb_ders = QComboBox()
        g.addWidget(self.cmb_sb_ders, 0, 1, 1, 2)

        g.addWidget(QLabel("<b>Öğretim Üyesi:</b>"), 0, 3)
        self.cmb_sb_hoca = QComboBox()
        g.addWidget(self.cmb_sb_hoca, 0, 4, 1, 2)

        g.addWidget(QLabel("<b>Şube No:</b>"), 1, 0)
        self.spn_sb_no = QSpinBox()
        self.spn_sb_no.setRange(1, 10)
        self.spn_sb_no.setValue(2)
        g.addWidget(self.spn_sb_no, 1, 1)

        g.addWidget(QLabel("<b>Ders Günü:</b>"), 1, 2)
        self.cmb_sb_gun = QComboBox()
        for idx, g_ad in enumerate(["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma"], 1):
            self.cmb_sb_gun.addItem(g_ad, idx)
        g.addWidget(self.cmb_sb_gun, 1, 3)

        g.addWidget(QLabel("<b>Başlangıç Saati:</b>"), 1, 4)
        self.spn_sb_saat = QSpinBox()
        self.spn_sb_saat.setRange(1, 8)
        self.spn_sb_saat.setValue(3)
        self.spn_sb_saat.setSuffix(". Saat")
        g.addWidget(self.spn_sb_saat, 1, 5)

        btn_sb_ac = QPushButton("+  Aktif Dönemde Yeni Şube Aç ve Saat Ekle (fn_sube_ac)")
        btn_sb_ac.setObjectName("BirincilBtn")
        btn_sb_ac.setMinimumHeight(34)
        btn_sb_ac.clicked.connect(self.sube_ac_islem)
        g.addWidget(btn_sb_ac, 2, 0, 1, 6)

        v.addWidget(form_kart)

        v.addWidget(QLabel("<b>Aktif Dönem (2026 Güz) Açık Şubeler ve Öğretim Üyeleri</b>"))
        self.tbl_subeler = QTableWidget(0, 6)
        self.tbl_subeler.setHorizontalHeaderLabels([
            "Şube #", "Ders Kodu", "Ders Adı", "Şube No", "Öğretim Üyesi", "Ders Saatleri",
        ])
        self.tbl_subeler.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl_subeler.verticalHeader().setDefaultSectionSize(OLCULER["tablo_satir_yukseklik"])
        self.tbl_subeler.setEditTriggers(QTableWidget.NoEditTriggers)
        v.addWidget(self.tbl_subeler, 1)
        return w

    def _tablo_filtrele(self, tbl: QTableWidget, metin: str):
        q = metin.strip().lower()
        for r in range(tbl.rowCount()):
            eslesti = any(
                q in (tbl.item(r, c).text().lower() if tbl.item(r, c) else "")
                for c in range(tbl.columnCount())
            )
            tbl.setRowHidden(r, not eslesti)

    def _otomatik_ogrenci_no_oner(self):
        prog_id = self.cmb_ogr_prog.currentData()
        yil = self.spn_ogr_yil.value()
        if not prog_id:
            return
        try:
            r = self.db.tek_satir("SELECT fn_sonraki_ogrenci_no(%s::smallint, %s::int) AS no", (yil, prog_id))
            if r and r.get("no"):
                self.txt_ogr_no.setText(str(r["no"]))
        except Exception as exc:
            logging.getLogger(__name__).debug("Otomatik öğrenci no önerilemedi: %s", exc)

    def _ogr_no_degisti(self, metin: str):
        no = metin.strip()
        if no:
            self.txt_ogr_eposta.setText(f"{no}@ogrenci.edu.tr")

    def _otomatik_akademisyen_no_oner(self):
        bolum_id = self.cmb_hoca_bolum.currentData()
        if not bolum_id:
            return
        try:
            r = self.db.tek_satir("SELECT fn_sonraki_akademisyen_no(%s::int) AS no", (bolum_id,))
            if r and r.get("no"):
                self.txt_hoca_no.setText(str(r["no"]))
        except Exception as exc:
            logging.getLogger(__name__).debug("Otomatik akademisyen no önerilemedi: %s", exc)

    def _hoca_no_degisti(self, metin: str):
        no = metin.strip()
        if no:
            self.txt_hoca_eposta.setText(f"{no}@ornek.edu.tr")

    def yenile(self):
        self.cmb_ogr_prog.blockSignals(True)
        self.cmb_ogr_prog.clear()
        for p in self.db.sorgula("SELECT program_id, ad FROM program ORDER BY program_id"):
            self.cmb_ogr_prog.addItem(p["ad"], p["program_id"])
        self.cmb_ogr_prog.blockSignals(False)

        self.cmb_hoca_bolum.blockSignals(True)
        self.cmb_hoca_bolum.clear()
        for b in self.db.sorgula("SELECT bolum_id, ad FROM bolum ORDER BY bolum_id"):
            self.cmb_hoca_bolum.addItem(b["ad"], b["bolum_id"])
        self.cmb_hoca_bolum.blockSignals(False)

        hocalar = self.db.sorgula(
            "SELECT ou.kisi_id, ou.unvan || ' ' || k.ad || ' ' || k.soyad AS ad_soyad "
            "FROM ogretim_uyesi ou JOIN kisi k ON k.kisi_id = ou.kisi_id ORDER BY ou.kisi_id"
        )
        self.cmb_ogr_danisman.clear()
        self.cmb_sb_hoca.clear()
        self.cmb_ders_sube_hoca.clear()
        self.cmb_ders_sube_hoca.addItem("— Şube Açma —", None)
        for h in hocalar:
            self.cmb_ogr_danisman.addItem(h["ad_soyad"], h["kisi_id"])
            self.cmb_sb_hoca.addItem(h["ad_soyad"], h["kisi_id"])
            self.cmb_ders_sube_hoca.addItem(f"1. Şubeyi Aç: {h['ad_soyad']}", h["kisi_id"])
        if self.cmb_ders_sube_hoca.count() > 1:
            self.cmb_ders_sube_hoca.setCurrentIndex(1)

        dersler_kisa = self.db.sorgula("SELECT ders_id, kod, ad FROM ders ORDER BY kod")
        self.cmb_ders_onkosul.clear()
        self.cmb_ders_onkosul.addItem("— Önkoşul Yok —", None)
        self.cmb_sb_ders.clear()
        for d in dersler_kisa:
            etiket = f"{d['kod']} — {d['ad']}"
            self.cmb_ders_onkosul.addItem(etiket, d["ders_id"])
            self.cmb_sb_ders.addItem(etiket, d["ders_id"])

        self._otomatik_ogrenci_no_oner()
        self._otomatik_akademisyen_no_oner()

        pal = aktif_palet()
        ogrenciler = self.db.sorgula("SELECT * FROM v_yonetici_ogrenciler")
        self.tbl_ogrenciler.setUpdatesEnabled(False)
        self.tbl_ogrenciler.setRowCount(0)
        for o in ogrenciler:
            r = self.tbl_ogrenciler.rowCount()
            self.tbl_ogrenciler.insertRow(r)
            self.tbl_ogrenciler.setItem(r, 0, QTableWidgetItem(str(o["ogrenci_no"])))
            self.tbl_ogrenciler.setItem(r, 1, QTableWidgetItem(str(o["ad_soyad"])))
            self.tbl_ogrenciler.setItem(r, 2, QTableWidgetItem(str(o["eposta"])))
            self.tbl_ogrenciler.setItem(r, 3, QTableWidgetItem(str(o["program_ad"])))
            self.tbl_ogrenciler.setItem(r, 4, QTableWidgetItem(str(o["giris_yili"])))
            self.tbl_ogrenciler.setItem(r, 5, QTableWidgetItem(str(o["danisman_ad"])))
            self.tbl_ogrenciler.setItem(r, 6, QTableWidgetItem(f"{o['gno']} ({o['gecilen_akts']} AKTS)"))
            d_it = QTableWidgetItem(f"✔ {o['durum'].upper()}")
            d_it.setBackground(QBrush(QColor(pal["basari_zemin"])))
            d_it.setForeground(QBrush(QColor(pal["basari_metin"])))
            self.tbl_ogrenciler.setItem(r, 7, d_it)
        self.tbl_ogrenciler.setUpdatesEnabled(True)

        akademisyenler = self.db.sorgula("SELECT * FROM v_yonetici_akademisyenler")
        self.tbl_akademisyenler.setUpdatesEnabled(False)
        self.tbl_akademisyenler.setRowCount(0)
        for a in akademisyenler:
            r = self.tbl_akademisyenler.rowCount()
            self.tbl_akademisyenler.insertRow(r)
            self.tbl_akademisyenler.setItem(r, 0, QTableWidgetItem(str(a["kullanici_no"])))
            self.tbl_akademisyenler.setItem(r, 1, QTableWidgetItem(str(a["unvan"])))
            self.tbl_akademisyenler.setItem(r, 2, QTableWidgetItem(str(a["ad_soyad"])))
            self.tbl_akademisyenler.setItem(r, 3, QTableWidgetItem(str(a["eposta"])))
            self.tbl_akademisyenler.setItem(r, 4, QTableWidgetItem(str(a["bolum_ad"])))
            self.tbl_akademisyenler.setItem(r, 5, QTableWidgetItem(f"{a['aktif_sube_sayisi']} Şube"))
            self.tbl_akademisyenler.setItem(r, 6, QTableWidgetItem(f"{a['danisan_sayisi']} Öğrenci"))
        self.tbl_akademisyenler.setUpdatesEnabled(True)

        dersler = self.db.sorgula("SELECT * FROM v_yonetici_dersler")
        self.tbl_dersler.setUpdatesEnabled(False)
        self.tbl_dersler.setRowCount(0)
        for d in dersler:
            r = self.tbl_dersler.rowCount()
            self.tbl_dersler.insertRow(r)
            self.tbl_dersler.setItem(r, 0, QTableWidgetItem(str(d["kod"])))
            self.tbl_dersler.setItem(r, 1, QTableWidgetItem(str(d["ad"])))
            self.tbl_dersler.setItem(r, 2, QTableWidgetItem(str(d["akts"])))
            self.tbl_dersler.setItem(r, 3, QTableWidgetItem(str(d["saat_bilgi"])))
            self.tbl_dersler.setItem(r, 4, QTableWidgetItem(f"{d['donem_no']}. Yarıyıl"))
            tur_it = QTableWidgetItem("Zorunlu" if d["tur"] == "zorunlu" else "Seçmeli")
            tur_it.setBackground(QBrush(QColor(pal["secili_zemin"] if d["tur"] == "zorunlu" else pal["uyari_zemin"])))
            tur_it.setForeground(QBrush(QColor(pal["vurgu"] if d["tur"] == "zorunlu" else pal["uyari_metin"])))
            self.tbl_dersler.setItem(r, 5, tur_it)
            self.tbl_dersler.setItem(r, 6, QTableWidgetItem(str(d["onkosullar"])))
            self.tbl_dersler.setItem(r, 7, QTableWidgetItem(f"{d['aktif_sube_sayisi']} Şube"))
        self.tbl_dersler.setUpdatesEnabled(True)

        subeler = self.db.sorgula(
            """SELECT s.sube_id, d.kod, d.ad, s.sube_no,
                      ou.unvan || ' ' || k.ad || ' ' || k.soyad AS hoca,
                      coalesce((
                        SELECT string_agg((ARRAY['Pzt','Sal','Çar','Per','Cum','Cmt','Paz'])[ss.gun] || ' ' || ss.ders_saati || '.Saat', ', ' ORDER BY ss.gun, ss.ders_saati)
                          FROM sube_saat ss WHERE ss.sube_id = s.sube_id
                      ), '—') AS saatler
                 FROM sube s
                 JOIN ders d ON d.ders_id = s.ders_id
                 JOIN ogretim_uyesi ou ON ou.kisi_id = s.ogretim_uyesi_id
                 JOIN kisi k ON k.kisi_id = ou.kisi_id
                WHERE s.donem_id = fn_aktif_donem_id()
                ORDER BY d.kod, s.sube_no"""
        )
        self.tbl_subeler.setUpdatesEnabled(False)
        self.tbl_subeler.setRowCount(0)
        for s in subeler:
            r = self.tbl_subeler.rowCount()
            self.tbl_subeler.insertRow(r)
            self.tbl_subeler.setItem(r, 0, QTableWidgetItem(str(s["sube_id"])))
            self.tbl_subeler.setItem(r, 1, QTableWidgetItem(str(s["kod"])))
            self.tbl_subeler.setItem(r, 2, QTableWidgetItem(str(s["ad"])))
            self.tbl_subeler.setItem(r, 3, QTableWidgetItem(f"Şube {s['sube_no']}"))
            self.tbl_subeler.setItem(r, 4, QTableWidgetItem(str(s["hoca"])))
            self.tbl_subeler.setItem(r, 5, QTableWidgetItem(str(s["saatler"])))
        self.tbl_subeler.setUpdatesEnabled(True)

        _kartlari_temizle(self.kart_lay)
        self.kart_lay.addWidget(bilgi_karti("Kayıtlı Öğrenci", f"{len(ogrenciler)} Öğrenci", "ÖĞR", pal["vurgu"]))
        self.kart_lay.addWidget(bilgi_karti("Akademisyen Kadrosu", f"{len(akademisyenler)} Hoca", "AKD", pal["basari_metin"]))
        self.kart_lay.addWidget(bilgi_karti("Müfredat Dersleri", f"{len(dersler)} Ders", "DRS", pal["vurgu"]))
        self.kart_lay.addWidget(bilgi_karti("Aktif Dönem Şubesi", f"{len(subeler)} Şube", "ŞB", pal["uyari_metin"]))

    def ogrenci_ekle(self):
        ad = self.txt_ogr_ad.text().strip()
        soyad = self.txt_ogr_soyad.text().strip()
        eposta = self.txt_ogr_eposta.text().strip()
        ogr_no = self.txt_ogr_no.text().strip()
        prog_id = self.cmb_ogr_prog.currentData()
        yil = self.spn_ogr_yil.value()
        danisman_id = self.cmb_ogr_danisman.currentData()
        sifre = self.txt_ogr_sifre.text().strip() or "123456"

        try:
            sonuc = self.db.calistir(
                "SELECT * FROM fn_yonetici_ogrenci_ekle(%s, %s, %s, %s, %s::int, %s::smallint, %s::int, %s)",
                (ad, soyad, eposta, ogr_no, prog_id, yil, danisman_id, sifre),
            )[0]
            self.txt_ogr_ad.clear()
            self.txt_ogr_soyad.clear()
            self.yenile()
            QMessageBox.information(
                self,
                "Öğrenci Eklendi ✔",
                f"Yeni öğrenci başarıyla kaydedildi ve SHA-256 denetim loguna işlendi!\n\n"
                f"• Ad Soyad: {sonuc['ad_soyad']}\n"
                f"• Öğrenci Numarası: {sonuc['ogrenci_no']}\n"
                f"• Giriş Şifresi: {sifre}\n\n"
                f"Bu numara ve şifre ile giriş ekranından hemen oturum açabilirsiniz.",
            )
        except Exception as e:
            hata_goster(self, "Öğrenci Ekleme Hatası", e)

    def ogretmen_ekle(self):
        unvan = self.cmb_hoca_unvan.currentData()
        ad = self.txt_hoca_ad.text().strip()
        soyad = self.txt_hoca_soyad.text().strip()
        eposta = self.txt_hoca_eposta.text().strip()
        k_no = self.txt_hoca_no.text().strip()
        bolum_id = self.cmb_hoca_bolum.currentData()
        ek_rol = self.cmb_hoca_ekrol.currentData()
        sifre = self.txt_hoca_sifre.text().strip() or "123456"

        try:
            sonuc = self.db.calistir(
                "SELECT * FROM fn_yonetici_ogretmen_ekle(%s, %s, %s, %s, %s::int, %s, %s, %s)",
                (ad, soyad, eposta, k_no, bolum_id, unvan, ek_rol, sifre),
            )[0]
            self.txt_hoca_ad.clear()
            self.txt_hoca_soyad.clear()
            self.yenile()
            QMessageBox.information(
                self,
                "Akademisyen Eklendi ✔",
                f"Yeni akademisyen başarıyla kaydedildi ve SHA-256 denetim loguna işlendi!\n\n"
                f"• Akademisyen: {sonuc['ad_soyad']}\n"
                f"• Personel Numarası: {sonuc['kullanici_no']}\n"
                f"• Giriş Şifresi: {sifre}",
            )
        except Exception as e:
            hata_goster(self, "Akademisyen Ekleme Hatası", e)

    def ders_ekle(self):
        kod = self.txt_ders_kod.text().strip().upper()
        ad = self.txt_ders_ad.text().strip()
        akts = self.spn_ders_akts.value()
        teo = self.spn_ders_teo.value()
        uyg = self.spn_ders_uyg.value()
        donem_no = self.spn_ders_donem.value()
        tur = self.cmb_ders_tur.currentData()
        onk_id = self.cmb_ders_onkosul.currentData()
        min_harf = self.cmb_ders_minharf.currentData()
        sube_hoca = self.cmb_ders_sube_hoca.currentData()
        gun = self.cmb_ders_gun.currentData() if sube_hoca else None
        saat = self.spn_ders_saat.value() if sube_hoca else None

        try:
            sonuc = self.db.calistir(
                "SELECT * FROM fn_yonetici_ders_ekle(%s, %s, %s::smallint, %s::smallint, %s::smallint, "
                "%s::smallint, %s, %s::int, %s, %s::int, %s::smallint, %s::smallint)",
                (kod, ad, akts, teo, uyg, donem_no, tur, onk_id, min_harf, sube_hoca, gun, saat),
            )[0]
            self.txt_ders_kod.clear()
            self.txt_ders_ad.clear()
            self.yenile()
            sube_bilgi = f"Aktif Dönem Şube #{sonuc['acilan_sube_id']} açıldı." if sonuc.get("acilan_sube_id") else "Şube açılmadı."
            QMessageBox.information(
                self,
                "Ders Eklendi ✔",
                f"Yeni ders müfredata eklendi ve SHA-256 denetim loguna işlendi!\n\n"
                f"• Ders: {sonuc['kod']} — {ad} ({akts} AKTS)\n"
                f"• {sube_bilgi}",
            )
        except Exception as e:
            hata_goster(self, "Ders Ekleme Hatası", e)

    def sube_ac_islem(self):
        ders_id = self.cmb_sb_ders.currentData()
        hoca_id = self.cmb_sb_hoca.currentData()
        sube_no = self.spn_sb_no.value()
        gun = self.cmb_sb_gun.currentData()
        saat = self.spn_sb_saat.value()
        try:
            donem_id = (self.db.tek_satir("SELECT fn_aktif_donem_id() AS id") or {}).get("id")
            r = self.db.calistir(
                "SELECT fn_sube_ac(%s::int, %s::int, %s::smallint, %s::int) AS sube_id",
                (ders_id, donem_id, sube_no, hoca_id),
            )[0]
            sube_id = r["sube_id"]
            self.db.calistir("SELECT fn_sube_saat_ekle(%s::int, %s::smallint, %s::smallint)", (sube_id, gun, saat))
            if saat < 8:
                self.db.calistir("SELECT fn_sube_saat_ekle(%s::int, %s::smallint, %s::smallint)", (sube_id, gun, saat + 1))
            self.yenile()
            QMessageBox.information(self, "Şube Açıldı ✔", f"Şube #{sube_id} açıldı ve ders saatleri eklendi.")
        except Exception as e:
            hata_goster(self, "Şube Açma Hatası", e)
