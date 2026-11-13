"""Öğrenci ana sayfa ekranı: kimlik özeti, dönem çizelgesi ve hızlı işlemler."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.bilesenler import (
    DonemTimelineWidget,
    TiklanabilirHizmetKarti,
    bilgi_karti,
    ort_harf_rozeti,
)
from app.cekirdek import Veritabani
from app.tema import aktif_palet, svg_ikon


class OgrenciAnaSayfa(QWidget):
    def __init__(self, db: Veritabani, sekme_gecis_cb=None):
        super().__init__()
        self.db = db
        self.sekme_gecis_cb = sekme_gecis_cb

        ana_lay = QVBoxLayout(self)
        ana_lay.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("background: transparent;")

        self.icerik_w = QWidget()
        self.lay = QVBoxLayout(self.icerik_w)
        self.lay.setContentsMargins(20, 16, 20, 20)
        self.lay.setSpacing(16)

        scroll.setWidget(self.icerik_w)
        ana_lay.addWidget(scroll)
        self.yenile()

    def _sekme_ac(self, idx: int):
        if self.sekme_gecis_cb:
            self.sekme_gecis_cb(idx)

    def yenile(self):
        pal = aktif_palet()
        while self.lay.count():
            item = self.lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        ozet = self.db.tek_satir("SELECT * FROM v_ana_sayfa") or {}
        mez = self.db.tek_satir("SELECT * FROM fn_mezuniyet_ozet_ben()") or {}
        akts_lim_satir = self.db.tek_satir("SELECT fn_akts_limit(fn_oturum_kisi_id()) AS lim") or {}
        akts_lim = int(akts_lim_satir.get("lim") or 30)

        profil = self.db.tek_satir(
            """SELECT o.ogrenci_no, o.giris_yili, k.ad || ' ' || k.soyad AS ad_soyad,
                      k.eposta, p.ad AS program_ad,
                      (SELECT kd.ad || ' ' || kd.soyad
                         FROM danismanlik d
                         JOIN kisi kd ON kd.kisi_id = d.danisman_id
                        WHERE d.ogrenci_id = o.kisi_id
                          AND d.gecerlilik @> current_date
                        LIMIT 1) AS danisman_ad
                 FROM ogrenci o
                 JOIN kisi k ON k.kisi_id = o.kisi_id
                 LEFT JOIN mufredat m ON m.mufredat_id = o.mufredat_id
                 LEFT JOIN program p ON p.program_id = m.program_id
                WHERE o.kisi_id = fn_oturum_kisi_id()"""
        ) or {}
        danisman_ad = profil.get("danisman_ad") or "Atanmamış"

        ust_w = QWidget()
        ust_lay = QHBoxLayout(ust_w)
        ust_lay.setContentsMargins(0, 0, 0, 0)
        ust_lay.setSpacing(16)

        sol_kart = QFrame()
        sol_kart.setObjectName("PortalKart")
        s_lay = QVBoxLayout(sol_kart)
        s_lay.setContentsMargins(16, 16, 16, 16)
        s_lay.setSpacing(12)

        bas_harfler = "".join([p[0] for p in (profil.get("ad_soyad") or "Ö B").split()[:2]]).upper()
        lbl_avatar = QLabel(bas_harfler)
        lbl_avatar.setFixedSize(72, 72)
        lbl_avatar.setAlignment(Qt.AlignCenter)
        lbl_avatar.setStyleSheet(
            f"background-color: {pal['ust_cubuk']}; color: {pal['ust_cubuk_metin']}; font-size: 18pt; "
            f"font-weight: 800; border-radius: 36px; border: 3px solid {pal['vurgu']};"
        )
        s_lay.addWidget(lbl_avatar, 0, Qt.AlignHCenter)

        bilgi_satirlari = [
            ("Ad Soyad", profil.get("ad_soyad") or self.db.ad_soyad),
            ("Öğrenci Numarası", str(profil.get("ogrenci_no") or "-")),
            ("Bölüm / Program", str(profil.get("program_ad") or "Bilgisayar Mühendisliği")),
            ("E-Posta", str(profil.get("eposta") or "-")),
            ("Akademik Danışman", danisman_ad),
        ]
        grid_p = QGridLayout()
        grid_p.setSpacing(0)
        for idx, (etiket, deger) in enumerate(bilgi_satirlari):
            bg = pal["zebra_zemin"] if idx % 2 == 0 else pal["kart_zemin"]
            l_k = QLabel(etiket)
            l_k.setStyleSheet(
                f"background-color: {bg}; color: {pal['ikincil_metin']}; font-weight: 600; "
                f"padding: 7px 10px; border: 1px solid {pal['kenarlik']}; border-right: none;"
            )
            l_v = QLabel(deger)
            l_v.setStyleSheet(
                f"background-color: {bg}; color: {pal['metin']}; font-weight: 600; "
                f"padding: 7px 10px; border: 1px solid {pal['kenarlik']};"
            )
            grid_p.addWidget(l_k, idx, 0)
            grid_p.addWidget(l_v, idx, 1)
        s_lay.addLayout(grid_p)
        ust_lay.addWidget(sol_kart, 5)

        sag_kart = QFrame()
        sag_kart.setObjectName("PortalKart")
        r_lay = QVBoxLayout(sag_kart)
        r_lay.setContentsMargins(16, 16, 16, 16)
        r_lay.setSpacing(12)

        m_grid = QGridLayout()
        m_grid.setSpacing(12)
        gereken_akts = int(mez.get("gereken_akts") or 240)
        min_gno = float(mez.get("min_gno") or 2.00)
        mevcut_gno = ozet.get("gno")
        gno_renk = pal["basari_metin"] if (mevcut_gno is not None and float(mevcut_gno) >= min_gno) else pal["hata_metin"]
        m_grid.addWidget(
            bilgi_karti("Sınıf ve Dönem AKTS Limiti", f"{ozet.get('sinif', 1)}. Sınıf ({akts_lim} AKTS)", "SNF", pal["vurgu"]), 0, 0
        )
        m_grid.addWidget(
            bilgi_karti("Geçilen Kredi (AKTS)", f"{ozet.get('gecilen_akts', 0)} / {gereken_akts}", "AKTS", pal["basari_metin"]), 0, 1
        )
        m_grid.addWidget(
            bilgi_karti("Dönem Not Ortalaması", str(ozet.get("dno") or "-"), ort_harf_rozeti(ozet.get("dno")), pal["vurgu"]), 1, 0
        )
        m_grid.addWidget(
            bilgi_karti(f"Genel Ort. (Min {min_gno:.2f})", str(mevcut_gno or "-"), ort_harf_rozeti(mevcut_gno), gno_renk), 1, 1
        )
        r_lay.addLayout(m_grid)

        donemler = self.db.sorgula(
            "SELECT yil, tur FROM donem WHERE yil >= (SELECT giris_yili FROM ogrenci WHERE kisi_id = fn_oturum_kisi_id()) ORDER BY yil, CASE tur WHEN 'guz' THEN 1 WHEN 'bahar' THEN 2 ELSE 3 END"
        )
        r_lay.addWidget(DonemTimelineWidget(donemler))
        ust_lay.addWidget(sag_kart, 7)
        self.lay.addWidget(ust_w)

        hizmet_panel = QFrame()
        hizmet_panel.setObjectName("PortalKart")
        hp_lay = QVBoxLayout(hizmet_panel)
        hp_lay.setContentsMargins(20, 16, 20, 18)
        hp_lay.setSpacing(12)

        lbl_h_baslik = QLabel("Öğrenci Bilgi Sistemi Hizmetleri")
        lbl_h_baslik.setObjectName("BolumBaslik")
        lbl_h_baslik.setAlignment(Qt.AlignCenter)
        hp_lay.addWidget(lbl_h_baslik)

        h_grid = QGridLayout()
        h_grid.setSpacing(12)

        hizmetler = [
            ("KŞ", pal["ust_cubuk"], "Kişisel Bilgiler",
             "Kişisel kimlik, bölüm, e-posta ve danışman iletişim bilgilerinizi görüntüleyebilirsiniz.",
             lambda: self._sekme_ac(4)),
            ("DK", pal["basari_metin"], "Ders Kayıt İşlemleri",
             "Şube seçimi, üzerine gelince haftalık program önizlemesi ve AKTS çubuğu ile kayıt yapın.",
             lambda: self._sekme_ac(1)),
            ("TK", pal["uyari_metin"], "Takvim ve Haftalık Program",
             "Haftalık 5x8 ders programı ızgarası, ders saatleri ve kayıt penceresi takvimine ulaşabilirsiniz.",
             lambda: self._sekme_ac(4)),
            ("A+", pal["vurgu"], "Not Bilgileri ve Transkript",
             "Döneme göre sınav bileşeni notlarınıza, resmi transkripte ve SHA-256 belge doğrulamaya ulaşabilirsiniz.",
             lambda: self._sekme_ac(2)),
            ("MZ", pal["hata_metin"], "Mezuniyetime Ne Kaldı? ve Önkoşul Haritası",
             "Zorunlu/seçmeli grup denetimi, interaktif Önkoşul DAG haritası ve kritik yol ders planını inceleyin.",
             lambda: self._sekme_ac(3)),
            ("DN", pal["vurgu"], "Danışman Bilgileri",
             f"Aktif Danışmanınız: {danisman_ad}. Danışman onay durumlarınıza ve iletişim bilgilerine ulaşabilirsiniz.",
             lambda: self._sekme_ac(4)),
        ]

        for idx, (ikon, renk, baslik, aciklama, cb) in enumerate(hizmetler):
            kart = TiklanabilirHizmetKarti(ikon, renk, baslik, aciklama, cb)
            h_grid.addWidget(kart, idx // 3, idx % 3)

        hp_lay.addLayout(h_grid)
        self.lay.addWidget(hizmet_panel)

        hizli_panel = QFrame()
        hizli_panel.setObjectName("PortalKart")
        hz_lay = QVBoxLayout(hizli_panel)
        hz_lay.setContentsMargins(20, 16, 20, 18)
        hz_lay.setSpacing(12)

        lbl_hz = QLabel("Hızlı İşlemler")
        lbl_hz.setObjectName("BolumBaslik")
        lbl_hz.setAlignment(Qt.AlignCenter)
        hz_lay.addWidget(lbl_hz)

        kayit_durum_acik = "Açık ✔" if ozet.get("kayit_acik") else "Kapalı"
        lbl_hz_alt = QLabel(
            f"Hızlı işlem butonları aktif dönem ({ozet.get('aktif_donem') or '-'}) takvimine göre çalışmaktadır. Kayıt Penceresi: {kayit_durum_acik}"
        )
        lbl_hz_alt.setAlignment(Qt.AlignCenter)
        lbl_hz_alt.setStyleSheet(f"color: {pal['ikincil_metin']}; font-size: 9.5pt;")
        hz_lay.addWidget(lbl_hz_alt)

        hz_grid = QGridLayout()
        hz_grid.setSpacing(12)

        hizli_butonlar = [
            ("ders_secimi", "  Ders Ekle / Çıkar", "Kısayol: Ctrl+2", lambda: self._sekme_ac(1)),
            ("notlar", "  Akademik Durum && Transkript", "Kısayol: Ctrl+3", lambda: self._sekme_ac(2)),
            ("saat", "  Kayıtlı Dersler && Program", "Ders Kayıt ve Program Ekranı", lambda: self._sekme_ac(1)),
            ("grafik", "  Dönem Sonu Notları", "Not Bilgileri Ekranı", lambda: self._sekme_ac(2)),
            ("mezuniyet", "  Mezuniyet && Önkoşul DAG", "Kısayol: Ctrl+4", lambda: self._sekme_ac(3)),
            ("kullanici", "  Kişisel && Danışman Bilgileri", "Kısayol: Ctrl+5", lambda: self._sekme_ac(4)),
        ]
        for idx, (ikon_ad, metin, ipucu, cb) in enumerate(hizli_butonlar):
            btn = QPushButton(metin)
            btn.setIcon(svg_ikon(ikon_ad, pal["vurgu"], 16))
            btn.setIconSize(QSize(16, 16))
            btn.setToolTip(ipucu)
            btn.setObjectName("HizliIslemBtn")
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.clicked.connect(cb)
            hz_grid.addWidget(btn, idx // 3, idx % 3)

        hz_lay.addLayout(hz_grid)
        self.lay.addWidget(hizli_panel)
