"""Ana pencere, sol menü ve rol bazlı sekme yönetimi."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QPushButton,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from app.ai.merkez_ekran import AIMerkeziEkrani
from app.ai.sohbet import AIAsistanKatmani
from app.cekirdek import Veritabani
from app.ekranlar.danisman import DanisanPaneli, DanismanOnayKuyrugu
from app.ekranlar.ogrenci import (
    OgrenciAnaSayfa,
    OgrenciDersSecimi,
    OgrenciKisiselVeTakvim,
    OgrenciMezuniyetSimulasyon,
    OgrenciNotlarTranskript,
)
from app.ekranlar.ogretim_uyesi import OgretimUyesiPaneli
from app.ekranlar.sekreter import SekreterPaneli
from app.ekranlar.yonetici import YoneticiKayitEklemePaneli, YoneticiPaneli
from app.pencere.giris import ROL_ADLARI, GirisPenceresi
from app.tema import (
    OLCULER,
    aktif_palet,
    aktif_tema_adi,
    stil_uret,
    svg_ikon,
    tema_kaydet,
)


class AnaPencere(QMainWindow):
    def __init__(self, db: Veritabani):
        super().__init__()
        self.db = db
        self.setWindowTitle("Öğrenci Bilgi Sistemi (OBS)")

        self.setMinimumSize(
            OLCULER["asgari_pencere_genislik"],
            OLCULER["asgari_pencere_yukseklik"],
        )
        ekran = QApplication.primaryScreen().availableGeometry()
        gen = max(OLCULER["asgari_pencere_genislik"], min(1280, int(ekran.width() * 0.94)))
        yuk = max(OLCULER["asgari_pencere_yukseklik"], min(780, int(ekran.height() * 0.90)))
        self.resize(gen, yuk)
        self.move(
            ekran.x() + (ekran.width() - gen) // 2,
            ekran.y() + (ekran.height() - yuk) // 2,
        )

        merkez = QWidget()
        self.setCentralWidget(merkez)
        ana_lay = QHBoxLayout(merkez)
        ana_lay.setContentsMargins(0, 0, 0, 0)
        ana_lay.setSpacing(0)

        self.sol_menu = QFrame()
        self.sol_menu.setObjectName("SolMenu")
        self.sol_menu.setFixedWidth(OLCULER["menu_genislik"])
        sol_ana_lay = QVBoxLayout(self.sol_menu)
        sol_ana_lay.setContentsMargins(0, 0, 0, 12)
        sol_ana_lay.setSpacing(0)

        profil_kutu = QFrame()
        profil_kutu.setObjectName("SolMenuProfil")
        p_lay = QHBoxLayout(profil_kutu)
        p_lay.setContentsMargins(14, 14, 14, 14)
        p_lay.setSpacing(10)

        self.lbl_sol_avatar = QLabel("ÖB")
        self.lbl_sol_avatar.setFixedSize(36, 36)
        self.lbl_sol_avatar.setAlignment(Qt.AlignCenter)
        self.lbl_sol_avatar.setStyleSheet(
            "background-color: #2563EB; color: #FFFFFF; font-weight: 800; "
            "font-size: 11pt; border-radius: 18px;"
        )
        p_lay.addWidget(self.lbl_sol_avatar)

        v_isim = QVBoxLayout()
        v_isim.setSpacing(2)
        self.lbl_sol_isim = QLabel()
        self.lbl_sol_isim.setStyleSheet("color: #FFFFFF; font-weight: 700; font-size: 10pt;")
        self.lbl_sol_rol = QLabel()
        self.lbl_sol_rol.setStyleSheet("color: #93C5FD; font-size: 8.5pt;")
        v_isim.addWidget(self.lbl_sol_isim)
        v_isim.addWidget(self.lbl_sol_rol)
        p_lay.addLayout(v_isim, 1)
        sol_ana_lay.addWidget(profil_kutu)

        self.menu_lay = QVBoxLayout()
        self.menu_lay.setContentsMargins(0, 8, 0, 8)
        self.menu_lay.setSpacing(4)
        sol_ana_lay.addLayout(self.menu_lay, 1)

        kisayol_lbl = QLabel(
            "<b>Klavye Kısayolları:</b><br>"
            "• Ctrl+1…6 : Ekranlara geç<br>"
            "• F5 : Yenile<br>"
            "• Ctrl+Enter : Kesinleştir<br>"
            "• Esc : Kapat / Sıfırla"
        )
        kisayol_lbl.setStyleSheet(
            "color: #CBD5E1; font-size: 8.5pt; padding: 10px 14px; "
            "background-color: rgba(255,255,255,0.05); margin: 8px; border-radius: 6px;"
        )
        sol_ana_lay.addWidget(kisayol_lbl)

        ana_lay.addWidget(self.sol_menu)

        sag_govde = QVBoxLayout()
        sag_govde.setContentsMargins(0, 0, 0, 0)
        sag_govde.setSpacing(0)

        ust = QFrame()
        ust.setObjectName("UstCubuk")
        ust.setFixedHeight(52)
        u_lay = QHBoxLayout(ust)
        u_lay.setContentsMargins(20, 0, 20, 0)
        u_lay.setSpacing(10)

        self.lbl_kurum = QLabel("ÖĞRENCİ BİLGİ SİSTEMİ PORTALI")
        self.lbl_kurum.setStyleSheet("font-weight: 800; font-size: 11.5pt; letter-spacing: 0.4px;")
        u_lay.addWidget(self.lbl_kurum)
        u_lay.addStretch()

        self.cmb_rol_degis = QComboBox()
        self.cmb_rol_degis.currentIndexChanged.connect(self.rol_degistir)
        u_lay.addWidget(self.cmb_rol_degis)

        self.btn_ust_ai = QPushButton("  AI Asistan")
        self.btn_ust_ai.setObjectName("AIDugme")
        self.btn_ust_ai.setIcon(svg_ikon("ai_merkezi", "#FFFFFF", 16))
        self.btn_ust_ai.setIconSize(QSize(16, 16))
        self.btn_ust_ai.clicked.connect(lambda: self.ai_katmani.ac_kapat())
        u_lay.addWidget(self.btn_ust_ai)

        self.btn_cikis = QPushButton("  Kullanıcı Değiştir")
        self.btn_cikis.setObjectName("IkincilBtn")
        self.btn_cikis.clicked.connect(self.kullanici_degistir)
        u_lay.addWidget(self.btn_cikis)

        self.btn_diger = QToolButton()
        self.btn_diger.setObjectName("UstBarBtn")
        self.btn_diger.setText("⋯")
        self.btn_diger.setToolTip("Görünüm ve Tema Seçenekleri")
        self.btn_diger.setPopupMode(QToolButton.InstantPopup)
        self.btn_diger.setCursor(Qt.PointingHandCursor)
        self.btn_diger.setFixedSize(36, 32)
        self.ust_menu = QMenu(self.btn_diger)
        self.act_tema = QAction("Koyu Tema", self)
        self.act_tema.triggered.connect(self.tema_degistir)
        self.ust_menu.addAction(self.act_tema)
        self.btn_diger.setMenu(self.ust_menu)
        u_lay.addWidget(self.btn_diger)
        self._tema_buton_metni_guncelle()

        sag_govde.addWidget(ust)

        self.icerik = QStackedWidget()
        sag_govde.addWidget(self.icerik, 1)
        ana_lay.addLayout(sag_govde, 1)

        self.menu_butonlari: list[QPushButton] = []
        self.ai_katmani = AIAsistanKatmani(self.icerik, self.db)
        self._kisayollari_kur()
        self.ekranlari_kur()

    def _kisayollari_kur(self):
        self._kisayollar = []
        for i in range(1, 7):
            sc = QShortcut(QKeySequence(f"Ctrl+{i}"), self)
            sc.activated.connect(lambda idx=i - 1: self.sekme_sec(idx))
            self._kisayollar.append(sc)

        sc_f5 = QShortcut(QKeySequence("F5"), self)
        sc_f5.activated.connect(self.aktif_ekrani_yenile)
        self._kisayollar.append(sc_f5)

        for seq in ("Ctrl+Return", "Ctrl+Enter"):
            sc_kesin = QShortcut(QKeySequence(seq), self)
            sc_kesin.activated.connect(self.aktif_ekrani_kesinlestir)
            self._kisayollar.append(sc_kesin)

        sc_esc = QShortcut(QKeySequence("Esc"), self)
        sc_esc.activated.connect(self.esc_basildi)
        self._kisayollar.append(sc_esc)

    def aktif_ekrani_yenile(self):
        w = self.icerik.currentWidget()
        if w and hasattr(w, "yenile"):
            w.yenile()

    def aktif_ekrani_kesinlestir(self):
        w = self.icerik.currentWidget()
        if w and hasattr(w, "hepsini_kesinlestir"):
            w.hepsini_kesinlestir()

    def esc_basildi(self):
        aktif_modal = QApplication.activeModalWidget()
        if isinstance(aktif_modal, QDialog):
            aktif_modal.reject()
            return
        if hasattr(self, "ai_katmani") and self.ai_katmani.acik_mi():
            self.ai_katmani.ac_kapat()
            return
        w = self.icerik.currentWidget()
        if w and hasattr(w, "txt_ara"):
            w.txt_ara.clear()

    def _tema_buton_metni_guncelle(self):
        p = aktif_palet()
        ikon_renk = p["metin"]
        if hasattr(self, "act_tema"):
            if aktif_tema_adi() == "koyu":
                self.act_tema.setText("Açık Temaya Geç")
                self.act_tema.setIcon(svg_ikon("tema_acik", ikon_renk, 16))
            else:
                self.act_tema.setText("Koyu Temaya Geç")
                self.act_tema.setIcon(svg_ikon("tema_koyu", ikon_renk, 16))
        if hasattr(self, "btn_cikis"):
            self.btn_cikis.setIcon(svg_ikon("cikis", ikon_renk, 16))
            self.btn_cikis.setIconSize(QSize(16, 16))

    def tema_degistir(self):
        yeni_tema = "koyu" if aktif_tema_adi() == "acik" else "acik"
        tema_kaydet(yeni_tema)
        QApplication.instance().setStyleSheet(stil_uret(yeni_tema))
        self._tema_buton_metni_guncelle()
        self._menu_ikonlarini_yenile()
        if hasattr(self, "ai_katmani"):
            self.ai_katmani.tema_yenile()
        self.aktif_ekrani_yenile()

    def ekranlari_kur(self):
        rol_ad = ROL_ADLARI.get(self.db.aktif_rol, self.db.aktif_rol)
        bas_harf = "".join([x[0] for x in self.db.ad_soyad.split()[:2]]).upper()
        self.lbl_sol_avatar.setText(bas_harf or "OB")
        self.lbl_sol_isim.setText(self.db.ad_soyad)
        no_bilgi = f" ({self.db.kullanici_no})" if getattr(self.db, "kullanici_no", "") else ""
        self.lbl_sol_rol.setText(f"{rol_ad}{no_bilgi}")

        self.cmb_rol_degis.blockSignals(True)
        self.cmb_rol_degis.clear()
        for r in (self.db.roller or []):
            self.cmb_rol_degis.addItem(ROL_ADLARI.get(r, r), r)
        if self.db.aktif_rol in (self.db.roller or []):
            self.cmb_rol_degis.setCurrentIndex(self.db.roller.index(self.db.aktif_rol))
        self.cmb_rol_degis.setVisible(len(self.db.roller or []) > 1)
        self.cmb_rol_degis.blockSignals(False)

        while self.menu_lay.count():
            item = self.menu_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        while self.icerik.count():
            w = self.icerik.widget(0)
            self.icerik.removeWidget(w)
            w.deleteLater()
        self.menu_butonlari.clear()

        if self.db.aktif_rol == "rol_ogrenci":
            sekme_listesi = [
                ("ana_sayfa", "  Ana Görünüm", lambda: OgrenciAnaSayfa(self.db, self.sekme_sec)),
                ("ders_secimi", "  Ders Kayıt İşlemleri", lambda: OgrenciDersSecimi(self.db)),
                ("notlar", "  Not Bilgileri", lambda: OgrenciNotlarTranskript(self.db)),
                ("mezuniyet", "  Mezuniyet ve DAG", lambda: OgrenciMezuniyetSimulasyon(self.db)),
                ("takvim", "  Kişisel ve Takvim", lambda: OgrenciKisiselVeTakvim(self.db)),
            ]
        elif self.db.aktif_rol == "rol_danisman":
            sekme_listesi = [
                ("onay", "  Onay Kuyruğu", lambda: DanismanOnayKuyrugu(self.db)),
                ("danisanlar", "  Danışanlarım", lambda: DanisanPaneli(self.db)),
                ("ai_merkezi", "  AI Merkezi", lambda: AIMerkeziEkrani(self.db)),
            ]
        elif self.db.aktif_rol == "rol_ogretim_uyesi":
            sekme_listesi = [
                ("ogretim_uyesi", "  Şubelerim ve Notlar", lambda: OgretimUyesiPaneli(self.db)),
            ]
        elif self.db.aktif_rol == "rol_sekreter":
            sekme_listesi = [
                ("sekreter", "  Sekreterlik İşlemleri", lambda: SekreterPaneli(self.db)),
            ]
        elif self.db.aktif_rol == "rol_yonetici":
            sekme_listesi = [
                ("kalkan", "  Parametre ve Denetim", lambda: YoneticiPaneli(self.db, self.sekme_sec)),
                ("ekle", "  Öğrenci / Hoca / Ders Ekle", lambda: YoneticiKayitEklemePaneli(self.db)),
                ("ai_merkezi", "  AI Merkezi", lambda: AIMerkeziEkrani(self.db)),
            ]
        else:
            sekme_listesi = []

        self._sekme_fabrikalari = []
        for idx, (ikon_ad, etiket, fabrika) in enumerate(sekme_listesi):
            btn = QPushButton(etiket)
            btn.setProperty("_ikon_ad", ikon_ad)
            btn.setIconSize(QSize(18, 18))
            btn.setToolTip(f"{etiket.replace('&&', '&').strip()} (Kısayol: Ctrl+{idx + 1})")
            btn.clicked.connect(lambda _, i=idx: self.sekme_sec(i))
            self.menu_lay.addWidget(btn)
            self.menu_butonlari.append(btn)
            self._sekme_fabrikalari.append(fabrika)
            yer_tutucu = QWidget()
            yer_tutucu.setProperty("_yer_tutucu", True)
            self.icerik.addWidget(yer_tutucu)

        self.menu_lay.addStretch()
        if self.menu_butonlari:
            self.sekme_sec(0)
        if hasattr(self, "ai_katmani"):
            self.ai_katmani.rol_degisti()

    def _menu_ikonlarini_yenile(self):
        p = aktif_palet()
        for b in self.menu_butonlari:
            ikon_ad = b.property("_ikon_ad") or "ana_sayfa"
            secili = b.property("secili") == "true"
            renk = p["vurgu"] if secili else p["menu_metin"]
            b.setIcon(svg_ikon(ikon_ad, renk, 18))

    def sekme_sec(self, idx: int):
        if idx < 0 or idx >= len(self.menu_butonlari):
            return
        for i, b in enumerate(self.menu_butonlari):
            b.setProperty("secili", "true" if i == idx else "false")
            b.style().unpolish(b)
            b.style().polish(b)
        self._menu_ikonlarini_yenile()
        w = self.icerik.widget(idx)
        if w.property("_yer_tutucu"):
            gercek_w = self._sekme_fabrikalari[idx]()
            self.icerik.insertWidget(idx, gercek_w)
            self.icerik.removeWidget(w)
            w.deleteLater()
        elif hasattr(w, "yenile"):
            w.yenile()
        self.icerik.setCurrentIndex(idx)
        if hasattr(self, "ai_katmani"):
            self.ai_katmani.konumla()
            self.ai_katmani.balon.raise_()
            if self.ai_katmani.acik_mi():
                self.ai_katmani.panel.raise_()
                self.ai_katmani.balon.raise_()

    def rol_degistir(self):
        yeni_rol = self.cmb_rol_degis.currentData()
        if yeni_rol and yeni_rol != self.db.aktif_rol:
            self.db.aktif_rol = yeni_rol
            self.ekranlari_kur()

    def kullanici_degistir(self):
        dlg = GirisPenceresi(self.db)
        if dlg.exec() == QDialog.Accepted:
            self.ekranlari_kur()
