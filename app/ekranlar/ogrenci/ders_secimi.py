"""Öğrenci ders seçimi, sepet yönetimi ve 5x8 haftalık ders programı ekranı."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtGui import QBrush, QColor, QFont
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.ai.ders_oneri import (
    ProgramPlanKarti,
    ders_basari_tahmini_hesapla,
    uc_plan_karti_olustur,
)
from app.ai.kimlik import AIDemoEtiket, AIDugme, AIRozet
from app.bilesenler import saat_metni_coz
from app.cekirdek import HATA_SABLONLARI, Veritabani, hata_coz
from app.pencere.hata_kutusu import hata_goster
from app.tema import (
    DURUM_ROZETLERI,
    OLCULER,
    akts_cubuk_kurali,
    aktif_palet,
    rozet_formatla,
    svg_ikon,
)


class OgrenciDersSecimi(QWidget):
    """Şube seçimi, saat çakışması önizlemesi ve dönemlik AKTS takibi ekranı."""

    def __init__(self, db: Veritabani):
        super().__init__()
        self.db = db
        self.subeler_veri: list[dict] = []
        self.dolu_slotlar: dict[tuple[int, int], tuple[str, str]] = {}
        self.aktif_limit = 30
        self.secili_akts = 0

        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(16, 16, 16, 12)
        self.lay.setSpacing(12)

        ust = QHBoxLayout()
        baslik = QLabel("Ders Kayıt İşlemleri ve Haftalık Program")
        baslik.setObjectName("SayfaBaslik")
        ust.addWidget(baslik)
        ust.addStretch()

        btn_ai_plan = AIDugme("Program Öner")
        btn_ai_plan.setToolTip(
            "Hızlı / Dengeli / Güvenli 3 alternatif ders planı oluşturur (kısıtları veritabanı doğrular)"
        )
        btn_ai_plan.clicked.connect(self.program_onerisi_goster)
        ust.addWidget(btn_ai_plan)

        btn_takvim = QPushButton("  Çakışma Matrisi")
        btn_takvim.setIcon(svg_ikon("takvim", aktif_palet()["ikincil_metin"], 16))
        btn_takvim.setIconSize(QSize(16, 16))
        btn_takvim.setToolTip("Tam Ekran Haftalık Ders Programı ve Saat Çakışma Matrisi")
        btn_takvim.setObjectName("IkincilBtn")
        btn_takvim.clicked.connect(self.haftalik_program_goster)
        ust.addWidget(btn_takvim)

        btn_kesin = QPushButton("✔  Sepeti Kesinleştir")
        btn_kesin.setToolTip("Sepetteki tüm dersleri danışman onayına gönderir (Kısayol: Ctrl+Enter)")
        btn_kesin.setObjectName("BirincilBtn")
        btn_kesin.clicked.connect(self.hepsini_kesinlestir)
        ust.addWidget(btn_kesin)

        btn_yenile = QPushButton("↻  Yenile")
        btn_yenile.setToolTip("Şube ve kayıt listesini yeniler (Kısayol: F5)")
        btn_yenile.setObjectName("IkincilBtn")
        btn_yenile.clicked.connect(self.yenile)
        ust.addWidget(btn_yenile)
        self.lay.addLayout(ust)

        ana_splitter = QSplitter(Qt.Vertical)

        ust_bolge = QWidget()
        ust_h = QHBoxLayout(ust_bolge)
        ust_h.setContentsMargins(0, 0, 0, 0)
        ust_h.setSpacing(12)

        # SOL %60: Şube Listesi
        sol_kart = QFrame()
        sol_kart.setObjectName("PortalKart")
        sol_lay = QVBoxLayout(sol_kart)
        sol_lay.setContentsMargins(12, 12, 12, 12)
        sol_lay.setSpacing(8)

        arama_lay = QHBoxLayout()
        lbl_acik = QLabel("<b>Açık Şubeler</b>")
        lbl_acik.setToolTip(
            "Şube satırlarının üzerine gelerek sağdaki haftalık programda saatleri ve olası çakışmaları önizleyebilirsiniz."
        )
        arama_lay.addWidget(lbl_acik)
        self.ai_sube_rozet = AIRozet()
        arama_lay.addWidget(self.ai_sube_rozet)
        arama_lay.addWidget(AIDemoEtiket())
        arama_lay.addStretch()
        self.txt_ara = QLineEdit()
        self.txt_ara.setPlaceholderText("Ders kodu, adı veya öğretim üyesi ara...")
        self.txt_ara.setMinimumWidth(220)
        self.txt_ara.textChanged.connect(self.sube_filtrele)
        arama_lay.addWidget(self.txt_ara)
        sol_lay.addLayout(arama_lay)

        self.tbl_subeler = QTableWidget(0, 9)
        self.tbl_subeler.setHorizontalHeaderLabels(
            [
                "Kod",
                "Ders Adı",
                "AKTS",
                "Şube",
                "Öğretim Üyesi",
                "Saatler",
                "Tahmini Başarı %",
                "Durum Rozeti ve Neden",
                "İşlem",
            ]
        )
        self.tbl_subeler.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.tbl_subeler.horizontalHeader().setStretchLastSection(True)
        self.tbl_subeler.verticalHeader().setDefaultSectionSize(OLCULER["tablo_satir_yukseklik"])
        self.tbl_subeler.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl_subeler.setSelectionBehavior(QTableWidget.SelectRows)
        self.tbl_subeler.setMouseTracking(True)
        self.tbl_subeler.cellEntered.connect(self._sube_uzerine_gelindi)
        self.tbl_subeler.viewport().installEventFilter(self)
        sol_lay.addWidget(self.tbl_subeler, 1)
        ust_h.addWidget(sol_kart, 6)

        # SAĞ %40: Haftalık Ders Programı
        sag_kart = QFrame()
        sag_kart.setObjectName("PortalKart")
        sag_lay = QVBoxLayout(sag_kart)
        sag_lay.setContentsMargins(12, 12, 12, 12)
        sag_lay.setSpacing(8)

        prog_ust = QHBoxLayout()
        prog_ust.addWidget(QLabel("<b>Haftalık Ders Programı (5×8)</b>"))
        prog_ust.addStretch()
        self.lbl_onizleme_ipucu = QLabel("Şube üzerine gelin: %40 gölge | Çakışma: ▨ taralı")
        self.lbl_onizleme_ipucu.setStyleSheet(f"color: {aktif_palet()['ikincil_metin']}; font-size: 8.5pt;")
        prog_ust.addWidget(self.lbl_onizleme_ipucu)
        sag_lay.addLayout(prog_ust)

        self.tbl_prog = QTableWidget(8, 5)
        self.tbl_prog.setHorizontalHeaderLabels(["Pzt", "Sal", "Çar", "Per", "Cum"])
        self.tbl_prog.setVerticalHeaderLabels([f"{s}. Saat" for s in range(1, 9)])
        self.tbl_prog.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl_prog.verticalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl_prog.setEditTriggers(QTableWidget.NoEditTriggers)
        sag_lay.addWidget(self.tbl_prog, 1)
        ust_h.addWidget(sag_kart, 4)

        ana_splitter.addWidget(ust_bolge)

        # ALT BÖLGE: Sekmeli 'Kayıtlarım'
        alt_sekme_kap = QWidget()
        alt_lay = QVBoxLayout(alt_sekme_kap)
        alt_lay.setContentsMargins(0, 0, 0, 0)
        alt_lay.setSpacing(6)

        pal_ilk = aktif_palet()
        self.lbl_bos_sepet = QLabel(f"•  {HATA_SABLONLARI['BOS_SEPET']}")
        self.lbl_bos_sepet.setAlignment(Qt.AlignCenter)
        self.lbl_bos_sepet.setStyleSheet(
            f"background-color: {pal_ilk['uyari_zemin']}; color: {pal_ilk['uyari_metin']}; "
            f"border: 1px solid {pal_ilk['uyari_metin']}; "
            "border-radius: 6px; padding: 8px 12px; font-weight: 600;"
        )
        alt_lay.addWidget(self.lbl_bos_sepet)

        self.sekme_kayitlar = QTabWidget()
        self.tbl_kayit = self._kayit_tablosu_olustur()
        self.tbl_sepet_filtre = self._kayit_tablosu_olustur()
        self.tbl_onayli_filtre = self._kayit_tablosu_olustur()

        self.sekme_kayitlar.addTab(self.tbl_kayit, svg_ikon("notlar", pal_ilk["vurgu"], 15), " Tüm Kayıtlarım (0)")
        self.sekme_kayitlar.addTab(self.tbl_sepet_filtre, svg_ikon("sepet", pal_ilk["vurgu"], 15), " Sepetim (0)")
        self.sekme_kayitlar.addTab(self.tbl_onayli_filtre, svg_ikon("onay", pal_ilk["basari_metin"], 15), " Kesinleşen / Onaylı (0)")
        alt_lay.addWidget(self.sekme_kayitlar, 1)

        ana_splitter.addWidget(alt_sekme_kap)
        ana_splitter.setStretchFactor(0, 3)
        ana_splitter.setStretchFactor(1, 2)
        self.lay.addWidget(ana_splitter, 1)

        # SAYFA ALTINDA SABİT AKTS ÇUBUĞU
        self.akts_cerceve = QFrame()
        self.akts_cerceve.setObjectName("PortalKart")
        akts_lay = QHBoxLayout(self.akts_cerceve)
        akts_lay.setContentsMargins(16, 10, 16, 10)
        akts_lay.setSpacing(16)

        lbl_akts_baslik = QLabel("<b>Dönemlik AKTS Yükü:</b>")
        akts_lay.addWidget(lbl_akts_baslik)

        self.bar_akts = QProgressBar()
        self.bar_akts.setMinimumHeight(22)
        self.bar_akts.setTextVisible(True)
        akts_lay.addWidget(self.bar_akts, 1)

        self.lbl_akts = QLabel()
        self.lbl_akts.setStyleSheet("font-weight: 700; font-size: 10.5pt;")
        akts_lay.addWidget(self.lbl_akts)

        self.lay.addWidget(self.akts_cerceve)
        self.yenile()

    def _kayit_tablosu_olustur(self) -> QTableWidget:
        tbl = QTableWidget(0, 6)
        tbl.setHorizontalHeaderLabels(["Kod", "Ders Adı", "AKTS", "Durum Rozeti", "Danışman Gerekçesi", "İşlem"])
        tbl.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        tbl.verticalHeader().setDefaultSectionSize(OLCULER["tablo_satir_yukseklik"])
        tbl.setEditTriggers(QTableWidget.NoEditTriggers)
        tbl.setSelectionBehavior(QTableWidget.SelectRows)
        return tbl

    def eventFilter(self, obj, event):
        if obj is self.tbl_subeler.viewport() and event.type() == QEvent.Leave:
            self._programi_ciz(onizleme_sube=None)
        return super().eventFilter(obj, event)

    def _cakisma_detayi_bul(self, ders_kod: str, saatler_str: str) -> str:
        for g_idx, s_idx, g_ad in saat_metni_coz(saatler_str):
            mevcut = self.dolu_slotlar.get((g_idx, s_idx))
            if mevcut:
                diger_kod, _ = mevcut
                return HATA_SABLONLARI["CAKISMA"].format(
                    ders=ders_kod, gun=g_ad, saat=s_idx + 1, diger=diger_kod
                )
        return "Mevcut programla saat çakışması"

    def _onkosul_detayi_bul(self, ders_kod: str, neden_str: str) -> str:
        onkosul_kod = (neden_str or "").strip() or "önkoşul"
        return HATA_SABLONLARI["ONKOSUL_EKSIK"].format(
            ders=ders_kod, onkosul=onkosul_kod, harf="CC"
        )

    def yenile(self):
        baglam_meta = self.db.tek_satir(
            "SELECT fn_aktif_donem_id() AS id, fn_akts_limit(fn_oturum_kisi_id()) AS lim"
        ) or {}
        aktif_donem = baglam_meta.get("id")
        self.aktif_limit = int(baglam_meta.get("lim") or 30)

        prog = self.db.sorgula("SELECT * FROM v_haftalik_program WHERE donem_id = %s", (aktif_donem,))
        self.dolu_slotlar.clear()
        for p in prog:
            gun = int(p["gun"]) - 1
            saat = int(p["ders_saati"]) - 1
            if 0 <= gun < 5 and 0 <= saat < 8:
                self.dolu_slotlar[(gun, saat)] = (p["ders_kod"], p["durum"])

        ana_ozet = self.db.tek_satir("SELECT * FROM v_ana_sayfa") or {}
        ogr_gno = float(ana_ozet["gno"]) if ana_ozet.get("gno") is not None else None
        ogr_sinif = int(ana_ozet.get("sinif") or 1)
        ogr_min_gno = float(ana_ozet.get("min_gno") or 2.00)
        kalinan_satirlar = self.db.sorgula(
            "SELECT DISTINCT kod FROM v_transkript WHERE durum = 'kaldi'"
        )
        kalinan_kodlar = {str(x["kod"]) for x in kalinan_satirlar if x.get("kod")}
        self._ogr_gno = ogr_gno
        self._ogr_sinif = ogr_sinif
        self._ogr_min_gno = ogr_min_gno
        self._kalinan_kodlar = kalinan_kodlar
        pal = aktif_palet()

        self.subeler_veri = self.db.sorgula(
            "SELECT * FROM v_acik_subeler WHERE donem_id = %s ORDER BY ders_kod, sube_no", (aktif_donem,)
        )
        self.tbl_subeler.setRowCount(0)
        for s in self.subeler_veri:
            r = self.tbl_subeler.rowCount()
            self.tbl_subeler.insertRow(r)
            self.tbl_subeler.setItem(r, 0, QTableWidgetItem(s["ders_kod"]))
            self.tbl_subeler.setItem(r, 1, QTableWidgetItem(s["ders_ad"]))
            it_akts = QTableWidgetItem(str(s["akts"]))
            it_akts.setTextAlignment(Qt.AlignCenter)
            self.tbl_subeler.setItem(r, 2, it_akts)
            it_sb = QTableWidgetItem(str(s["sube_no"]))
            it_sb.setTextAlignment(Qt.AlignCenter)
            self.tbl_subeler.setItem(r, 3, it_sb)
            self.tbl_subeler.setItem(r, 4, QTableWidgetItem(s["hoca"]))
            self.tbl_subeler.setItem(r, 5, QTableWidgetItem(s["saatler"]))

            tahmin = ders_basari_tahmini_hesapla(
                ders_kod=str(s["ders_kod"]),
                ders_ad=str(s["ders_ad"]),
                akts=int(s.get("akts") or 6),
                ogrenci_gno=ogr_gno,
                ogrenci_sinif=ogr_sinif,
                daha_once_kaldi_mi=(str(s["ders_kod"]) in kalinan_kodlar),
                min_gno=ogr_min_gno,
            )
            s["tahmini_basari_yuzde"] = tahmin.basari_yuzde
            s["tahmini_basari_gerekce"] = tahmin.gerekce
            it_ai = QTableWidgetItem(f"%{tahmin.basari_yuzde} ({tahmin.seviye})")
            it_ai.setTextAlignment(Qt.AlignCenter)
            it_ai.setBackground(QBrush(QColor(pal["ai_rozet_zemin"])))
            it_ai.setForeground(QBrush(QColor(pal["ai_rozet_metin"])))
            f_ai = QFont()
            f_ai.setBold(True)
            it_ai.setFont(f_ai)
            it_ai.setToolTip(
                f"{tahmin.gerekce}\n"
                f"AI - model v1 - güven %{tahmin.guven} - demo verisi (yalnızca öneri, kısıtları veritabanı doğrular)"
            )
            self.tbl_subeler.setItem(r, 6, it_ai)

            durum = s["durum"]
            neden_metin = s.get("neden")
            if durum == "onkosul_eksik" and neden_metin:
                neden_metin = self._onkosul_detayi_bul(s["ders_kod"], neden_metin)
            elif durum == "cakisiyor":
                neden_metin = self._cakisma_detayi_bul(s["ders_kod"], s["saatler"])

            bg, fg, etiket = rozet_formatla(durum, neden_metin)
            item_d = QTableWidgetItem(etiket)
            item_d.setBackground(QBrush(QColor(bg)))
            item_d.setForeground(QBrush(QColor(fg)))
            f_bold = QFont()
            f_bold.setBold(True)
            item_d.setFont(f_bold)
            self.tbl_subeler.setItem(r, 7, item_d)

            btn = QPushButton("+ Sepete Ekle" if durum == "alinabilir" else "—")
            btn.setObjectName("BirincilBtn" if durum == "alinabilir" else "IkincilBtn")
            btn.setEnabled(durum == "alinabilir")
            sube_id = s["sube_id"]
            btn.clicked.connect(lambda _, sid=sube_id, sv=s: self.sepete_ekle(sid, sv))
            self.tbl_subeler.setCellWidget(r, 8, btn)

        self.tbl_subeler.resizeColumnsToContents()

        kayitlar = self.db.sorgula(
            "SELECT * FROM v_kayitlarim WHERE donem_id = %s ORDER BY kayit_id", (aktif_donem,)
        )
        self._kayit_tablosu_doldur(self.tbl_kayit, kayitlar)
        sepet_list = [k for k in kayitlar if k["durum"] == "sepet"]
        onay_list = [k for k in kayitlar if k["durum"] in ("onay_bekliyor", "onayli")]
        self._kayit_tablosu_doldur(self.tbl_sepet_filtre, sepet_list)
        self._kayit_tablosu_doldur(self.tbl_onayli_filtre, onay_list)

        self.sekme_kayitlar.setTabText(0, f" Tüm Kayıtlarım ({len(kayitlar)})")
        self.sekme_kayitlar.setTabText(1, f" Sepetim ({len(sepet_list)})")
        self.sekme_kayitlar.setTabText(2, f" Kesinleşen / Onaylı ({len(onay_list)})")

        aktif_kayit_var = any(k["durum"] in ("sepet", "onay_bekliyor", "onayli") for k in kayitlar)
        self.lbl_bos_sepet.setVisible(not aktif_kayit_var)

        self.secili_akts = sum(
            int(k["akts"]) for k in kayitlar if k["durum"] in ("sepet", "onay_bekliyor", "onayli")
        )
        self._akts_cubugu_guncelle(self.secili_akts, self.aktif_limit)
        self._programi_ciz(onizleme_sube=None)

    def _kayit_tablosu_doldur(self, tbl: QTableWidget, satirlar: list[dict]):
        tbl.setRowCount(0)
        for k in satirlar:
            r = tbl.rowCount()
            tbl.insertRow(r)
            tbl.setItem(r, 0, QTableWidgetItem(k["ders_kod"]))
            tbl.setItem(r, 1, QTableWidgetItem(k["ders_ad"]))
            it_akts = QTableWidgetItem(str(k["akts"]))
            it_akts.setTextAlignment(Qt.AlignCenter)
            tbl.setItem(r, 2, it_akts)

            bg, fg, rozet_metin = rozet_formatla(k["durum"])
            it_durum = QTableWidgetItem(rozet_metin)
            it_durum.setBackground(QBrush(QColor(bg)))
            it_durum.setForeground(QBrush(QColor(fg)))
            f_b = QFont()
            f_b.setBold(True)
            it_durum.setFont(f_b)
            tbl.setItem(r, 3, it_durum)

            tbl.setItem(r, 4, QTableWidgetItem(str(k.get("onay_gerekce") or "—")))

            kid = k["kayit_id"]
            if k["durum"] == "sepet":
                btn_k = QPushButton("✖ Sepetten Çıkar")
                btn_k.setObjectName("TehlikeBtn")
                btn_k.clicked.connect(lambda _, x=kid: self.sepetten_cikar(x))
                tbl.setCellWidget(r, 5, btn_k)
            elif k["durum"] in ("onay_bekliyor", "onayli"):
                btn_k = QPushButton("Dersi Bırak")
                btn_k.setObjectName("IkincilBtn")
                btn_k.clicked.connect(lambda _, x=kid: self.dersi_birak(x))
                tbl.setCellWidget(r, 5, btn_k)
            else:
                tbl.setItem(r, 5, QTableWidgetItem("—"))

    def _akts_cubugu_guncelle(self, toplam: int, sinir: int):
        fg_hex, bg_hex, etiket = akts_cubuk_kurali(toplam, sinir)
        self.bar_akts.setMaximum(max(sinir, toplam, 1))
        self.bar_akts.setValue(toplam)
        oran_yuzde = int(round((toplam / max(1, sinir)) * 100))
        self.bar_akts.setFormat(f"%{oran_yuzde} ({toplam} / {sinir} AKTS)")
        self.bar_akts.setStyleSheet(
            f"""
            QProgressBar {{
                background-color: {bg_hex};
                color: {fg_hex};
                border: 1px solid {fg_hex};
                border-radius: 6px;
                text-align: center;
                font-weight: 700;
            }}
            QProgressBar::chunk {{
                background-color: {fg_hex};
                border-radius: 5px;
            }}
            """
        )
        self.lbl_akts.setText(etiket)
        self.lbl_akts.setStyleSheet(f"color: {fg_hex}; font-weight: 700; font-size: 10.5pt;")

    def _sube_uzerine_gelindi(self, row: int, _col: int):
        if 0 <= row < len(self.subeler_veri):
            sube = self.subeler_veri[row]
            self._programi_ciz(onizleme_sube=sube)
            if sube.get("durum") == "alinabilir":
                aday_toplam = self.secili_akts + int(sube.get("akts") or 0)
                self._akts_cubugu_guncelle(aday_toplam, self.aktif_limit)
            else:
                self._akts_cubugu_guncelle(self.secili_akts, self.aktif_limit)

    def _programi_ciz(self, onizleme_sube: dict | None = None):
        self.tbl_prog.clearContents()
        durum_kisa_etiket = {
            "onayli": "Onaylı",
            "onay_bekliyor": "Onay Bekliyor",
            "sepet": "Sepette",
        }
        for (gun, saat), (kod, durum) in self.dolu_slotlar.items():
            bg, fg, tam_etiket = rozet_formatla(durum)
            ikon = DURUM_ROZETLERI.get(durum, {}).get("ikon", "✔")
            kisa = durum_kisa_etiket.get(durum, tam_etiket)
            hucre = QTableWidgetItem(f"{ikon} {kod}\n({kisa})")
            hucre.setToolTip(f"{kod} — {tam_etiket}")
            hucre.setBackground(QBrush(QColor(bg)))
            hucre.setForeground(QBrush(QColor(fg)))
            hucre.setTextAlignment(Qt.AlignCenter)
            f = QFont()
            f.setBold(True)
            hucre.setFont(f)
            self.tbl_prog.setItem(saat, gun, hucre)

        if not onizleme_sube:
            self._akts_cubugu_guncelle(self.secili_akts, self.aktif_limit)
            return

        onizleme_kod = onizleme_sube.get("ders_kod", "")
        saatler_str = onizleme_sube.get("saatler", "")
        for g_idx, s_idx, _ in saat_metni_coz(saatler_str):
            if not (0 <= g_idx < 5 and 0 <= s_idx < 8):
                continue
            mevcut = self.dolu_slotlar.get((g_idx, s_idx))
            if mevcut and mevcut[0] != onizleme_kod:
                pal = aktif_palet()
                hucre = QTableWidgetItem(f"✖ ÇAKIŞMA\n{mevcut[0]} / {onizleme_kod}")
                tarama = QBrush(QColor(pal["hata_metin"]), Qt.BDiagPattern)
                hucre.setBackground(tarama)
                hucre.setForeground(QBrush(QColor(pal["hata_metin"])))
                hucre.setTextAlignment(Qt.AlignCenter)
                f = QFont()
                f.setBold(True)
                hucre.setFont(f)
                self.tbl_prog.setItem(s_idx, g_idx, hucre)
            elif not mevcut:
                pal = aktif_palet()
                hucre = QTableWidgetItem(f"• {onizleme_kod}\n(Önizleme)")
                golge_renk = QColor(37, 99, 235, 102)
                hucre.setBackground(QBrush(golge_renk))
                hucre.setForeground(QBrush(QColor(pal["vurgu"])))
                hucre.setTextAlignment(Qt.AlignCenter)
                self.tbl_prog.setItem(s_idx, g_idx, hucre)

    def sepete_ekle(self, sube_id: int, sube_veri: dict | None = None):
        baglam = {}
        if sube_veri:
            baglam["ders"] = sube_veri.get("ders_kod")
            baglam["onkosul"] = sube_veri.get("neden")
            baglam["limit"] = self.aktif_limit
            baglam["toplam"] = self.secili_akts + int(sube_veri.get("akts") or 0)
        try:
            self.db.calistir("SELECT fn_sepete_ekle(%s)", (sube_id,))
            self.yenile()
        except Exception as e:
            hata_goster(self, "Kural Engeli", e, baglam)

    def sepetten_cikar(self, kayit_id: int):
        try:
            self.db.calistir("SELECT fn_sepetten_cikar(%s)", (kayit_id,))
            self.yenile()
        except Exception as e:
            hata_goster(self, "İşlem Hatası", e)

    def dersi_birak(self, kayit_id: int):
        try:
            self.db.calistir("SELECT fn_birak(%s)", (kayit_id,))
            self.yenile()
        except Exception as e:
            hata_goster(self, "İşlem Hatası", e)

    def hepsini_kesinlestir(self):
        try:
            sonuclar = self.db.calistir("SELECT * FROM fn_kesinlestir_hepsi()")
            if not sonuclar:
                QMessageBox.information(self, "Bilgi", HATA_SABLONLARI["BOS_SEPET"])
                return
            hatalar = []
            teknik_detaylar = []
            for s in sonuclar:
                if s["sonuc"] == "hata":
                    hatalar.append(
                        f"• {hata_coz(Exception(s['mesaj']), {'limit': self.aktif_limit, 'toplam': self.secili_akts})}"
                    )
                    teknik_detaylar.append(f"Kayıt #{s['kayit_id']}: {s['mesaj']}")
            tamam = sum(1 for s in sonuclar if s["sonuc"] == "tamam")
            self.yenile()
            if hatalar:
                kutu = QMessageBox(self)
                kutu.setIcon(QMessageBox.Warning)
                kutu.setWindowTitle("Kısmi Kesinleştirme")
                kutu.setText(f"{tamam} ders kesinleştirildi.\n\n" + "\n".join(hatalar))
                kutu.setInformativeText("Teknik hata kodları katlanır ayrıntıda tutulmaktadır.")
                kutu.setDetailedText("\n".join(teknik_detaylar))
                kutu.exec()
            else:
                QMessageBox.information(self, "Başarılı ✔", f"{tamam} ders danışman onayına gönderildi.")
        except Exception as e:
            hata_goster(self, "İşlem Hatası", e, {"limit": self.aktif_limit, "toplam": self.secili_akts})

    def sube_filtrele(self, metin: str):
        q = metin.strip().lower()
        for r in range(self.tbl_subeler.rowCount()):
            eslesti = any(
                q in (self.tbl_subeler.item(r, c).text().lower() if self.tbl_subeler.item(r, c) else "")
                for c in (0, 1, 4, 6, 7)
            )
            self.tbl_subeler.setRowHidden(r, not eslesti)

    def haftalik_program_goster(self):
        from PySide6.QtWidgets import QDialog

        dlg = QDialog(self)
        dlg.setWindowTitle("Haftalık Ders Programı ve Saat Çakışma Matrisi")
        dlg.resize(940, 580)
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(12)

        pal = aktif_palet()
        baslik = QLabel("<b>Haftalık Ders Programı Zaman Çizelgesi (Seçilen ve Açık Şubeler)</b>")
        baslik.setObjectName("SayfaBaslik")
        lay.addWidget(baslik)

        lejant = QHBoxLayout()
        for bg, fg, metin in [
            (pal["basari_zemin"], pal["basari_metin"], "✔ Kayıtlı / Onaylı Dersim"),
            (pal["secili_zemin"], pal["vurgu"], "• Sepetteki Dersim"),
            (pal["uyari_zemin"], pal["uyari_metin"], "Açık Şube (Seçilebilir)"),
            (pal["hata_zemin"], pal["hata_metin"], "✖ Saat Çakışması (Çapraz Taralı)"),
        ]:
            lbl = QLabel(metin)
            lbl.setStyleSheet(
                f"background:{bg}; color:{fg}; padding:4px 10px; border-radius:6px; font-weight:700; font-size:9.5pt;"
            )
            lejant.addWidget(lbl)
        lejant.addStretch()
        lay.addLayout(lejant)

        gunler = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma"]
        saatler = [f"{s}. Saat ({s+8:02d}:00)" for s in range(1, 9)]

        grid = QTableWidget(len(saatler), len(gunler))
        grid.setHorizontalHeaderLabels(gunler)
        grid.setVerticalHeaderLabels(saatler)
        grid.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        grid.verticalHeader().setSectionResizeMode(QHeaderView.Stretch)
        grid.setEditTriggers(QTableWidget.NoEditTriggers)

        dolu_hucreler = {}
        for (g_idx, s_idx), (kod, durum) in self.dolu_slotlar.items():
            dolu_hucreler[(s_idx, g_idx)] = kod
            bg, fg, _ = rozet_formatla(durum)
            it = QTableWidgetItem(f"✔ {kod}\n({durum})")
            it.setBackground(QBrush(QColor(bg)))
            it.setForeground(QBrush(QColor(fg)))
            f = QFont()
            f.setBold(True)
            it.setFont(f)
            it.setTextAlignment(Qt.AlignCenter)
            grid.setItem(s_idx, g_idx, it)

        for s in self.subeler_veri:
            kod = s["ders_kod"]
            ad = s["ders_ad"]
            saat_metin = s["saatler"]
            for g_idx, s_idx, _ in saat_metni_coz(saat_metin):
                mevcut = dolu_hucreler.get((s_idx, g_idx))
                if mevcut and mevcut != kod:
                    it = QTableWidgetItem(f"✖ {mevcut} / {kod}\n(Çakışıyor)")
                    it.setBackground(QBrush(QColor(pal["hata_metin"]), Qt.BDiagPattern))
                    it.setForeground(QBrush(QColor(pal["hata_metin"])))
                    f = QFont()
                    f.setBold(True)
                    it.setFont(f)
                    it.setTextAlignment(Qt.AlignCenter)
                    grid.setItem(s_idx, g_idx, it)
                elif not grid.item(s_idx, g_idx):
                    it = QTableWidgetItem(f"{kod}\n{ad[:18]}")
                    it.setBackground(QBrush(QColor(pal["uyari_zemin"])))
                    it.setForeground(QBrush(QColor(pal["uyari_metin"])))
                    it.setTextAlignment(Qt.AlignCenter)
                    grid.setItem(s_idx, g_idx, it)

        lay.addWidget(grid, 1)
        dlg.exec()

    def program_onerisi_goster(self):
        from PySide6.QtWidgets import QDialog

        pal = aktif_palet()
        planlar = uc_plan_karti_olustur(
            subeler_veri=self.subeler_veri,
            akts_limiti=self.aktif_limit,
            mevcut_secili_akts=self.secili_akts,
            dolu_slotlar=self.dolu_slotlar,
            kalinan_kodlar=getattr(self, "_kalinan_kodlar", set()),
            ogrenci_gno=getattr(self, "_ogr_gno", 2.50),
            ogrenci_sinif=getattr(self, "_ogr_sinif", 1),
            min_gno=getattr(self, "_ogr_min_gno", 2.00),
        )

        dlg = QDialog(self)
        dlg.setWindowTitle("AI Ders Programı Önerisi - 3 Alternatif Plan Kartı")
        dlg.resize(1060, 560)
        ana_lay = QVBoxLayout(dlg)
        ana_lay.setContentsMargins(18, 16, 18, 16)
        ana_lay.setSpacing(12)

        ust = QHBoxLayout()
        baslik = QLabel("<b>Bana Uygun Programı Öner - 3 Alternatif Plan (Hızlı / Dengeli / Güvenli)</b>")
        baslik.setObjectName("SayfaBaslik")
        ust.addWidget(baslik)
        ust.addStretch()
        ust.addWidget(AIRozet(guven=89))
        ust.addWidget(AIDemoEtiket())
        ana_lay.addLayout(ust)

        aciklama = QLabel(
            f"Mevcut dönem yükünüz: <b>{self.secili_akts} / {self.aktif_limit} AKTS</b>. "
            "AI yalnızca önkoşul ve saat çakışması engeli olmayan açık şubeleri sıralar; "
            "sepete ekleme sırasında tüm yönetmelik kısıtları PostgreSQL fonksiyonu (<code>fn_sepete_ekle</code>) tarafından doğrulanır."
        )
        aciklama.setWordWrap(True)
        aciklama.setStyleSheet(
            f"background-color: {pal['ai_rozet_zemin']}; color: {pal['ai_rozet_metin']}; "
            f"border: 1px solid {pal['ai_kenar']}; border-radius: 8px; padding: 8px 12px; font-size: 9pt;"
        )
        ana_lay.addWidget(aciklama)

        kartlar_lay = QHBoxLayout()
        kartlar_lay.setSpacing(12)

        for kart_veri in planlar:
            k_cerceve = QFrame()
            k_cerceve.setObjectName("AIKart")
            k_lay = QVBoxLayout(k_cerceve)
            k_lay.setContentsMargins(14, 12, 14, 12)
            k_lay.setSpacing(8)

            k_ust = QHBoxLayout()
            lbl_kb = QLabel(f"<b>{kart_veri.baslik}</b>")
            lbl_kb.setStyleSheet(f"color: {pal['ai_rozet_metin']}; font-size: 10.5pt; border: none;")
            k_ust.addWidget(lbl_kb)
            k_ust.addStretch()
            k_ust.addWidget(AIRozet(model=kart_veri.model_surum, guven=kart_veri.guven))
            k_lay.addLayout(k_ust)

            lbl_alt = QLabel(kart_veri.alt_baslik)
            lbl_alt.setStyleSheet(f"color: {pal['ikincil_metin']}; font-size: 8.5pt; font-weight: 600; border: none;")
            lbl_alt.setWordWrap(True)
            k_lay.addWidget(lbl_alt)

            metrik_lay = QHBoxLayout()
            metrik_lay.setSpacing(6)
            lbl_akts_hap = QLabel(
                f"+{kart_veri.eklenen_akts} AKTS  (Toplam {kart_veri.toplam_akts}/{kart_veri.akts_limiti})"
            )
            lbl_akts_hap.setStyleSheet(
                f"background-color: {pal['zebra_zemin']}; color: {pal['metin']}; "
                f"border: 1px solid {pal['kenarlik']}; border-radius: 6px; padding: 3px 8px; font-weight: 700; font-size: 8.5pt;"
            )
            metrik_lay.addWidget(lbl_akts_hap)

            lbl_basari_hap = QLabel(f"Ort. Başarı: %{kart_veri.ortalama_basari_yuzde}")
            lbl_basari_hap.setStyleSheet(
                f"background-color: {pal['ai_rozet_zemin']}; color: {pal['ai_rozet_metin']}; "
                f"border: 1px solid {pal['ai_kenar']}; border-radius: 6px; padding: 3px 8px; font-weight: 700; font-size: 8.5pt;"
            )
            metrik_lay.addWidget(lbl_basari_hap)
            metrik_lay.addStretch()
            k_lay.addLayout(metrik_lay)

            lbl_gerekce = QLabel(kart_veri.gerekce)
            lbl_gerekce.setWordWrap(True)
            lbl_gerekce.setStyleSheet(
                f"color: {pal['metin']}; font-size: 8.5pt; background-color: {pal['zebra_zemin']}; "
                f"border-radius: 6px; padding: 7px 9px; border: none;"
            )
            k_lay.addWidget(lbl_gerekce)

            tbl = QTableWidget(len(kart_veri.subeler), 4)
            tbl.setHorizontalHeaderLabels(["Kod", "Ders Adı", "AKTS", "Başarı %"])
            tbl.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
            tbl.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
            tbl.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
            tbl.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
            tbl.verticalHeader().setVisible(False)
            tbl.verticalHeader().setDefaultSectionSize(30)
            tbl.setEditTriggers(QTableWidget.NoEditTriggers)
            tbl.setSelectionMode(QTableWidget.NoSelection)

            for r_idx, s in enumerate(kart_veri.subeler):
                tbl.setItem(r_idx, 0, QTableWidgetItem(str(s.get("ders_kod") or "")))
                tbl.setItem(r_idx, 1, QTableWidgetItem(str(s.get("ders_ad") or "")))
                it_a = QTableWidgetItem(str(s.get("akts") or ""))
                it_a.setTextAlignment(Qt.AlignCenter)
                tbl.setItem(r_idx, 2, it_a)
                it_b = QTableWidgetItem(f"%{s.get('tahmini_basari_yuzde', 80)}")
                it_b.setTextAlignment(Qt.AlignCenter)
                it_b.setForeground(QBrush(QColor(pal["ai_rozet_metin"])))
                f_b = QFont()
                f_b.setBold(True)
                it_b.setFont(f_b)
                tbl.setItem(r_idx, 3, it_b)

            k_lay.addWidget(tbl, 1)

            btn_uygula = AIDugme(
                f"{kart_veri.baslik.split()[0]} Planı Sepete Ekle ({len(kart_veri.subeler)} Ders)"
            )
            btn_uygula.setEnabled(len(kart_veri.subeler) > 0)
            btn_uygula.clicked.connect(lambda _, kv=kart_veri, d=dlg: self._plani_sepete_uygula(kv, d))
            k_lay.addWidget(btn_uygula)

            kartlar_lay.addWidget(k_cerceve, 1)

        ana_lay.addLayout(kartlar_lay, 1)
        dlg.exec()

    def _plani_sepete_uygula(self, kart: ProgramPlanKarti, dlg):
        eklenen = 0
        hatalar: list[str] = []
        for s in kart.subeler:
            sid = s.get("sube_id")
            if not sid:
                continue
            try:
                self.db.calistir("SELECT fn_sepete_ekle(%s)", (sid,))
                eklenen += 1
            except Exception as e:
                hatalar.append(
                    f"• {s.get('ders_kod')}: {hata_coz(e, {'ders': s.get('ders_kod'), 'limit': self.aktif_limit})}"
                )
        self.yenile()
        dlg.accept()
        if hatalar:
            QMessageBox.warning(
                self,
                "Plan Kısmen Uygulandı",
                f"{eklenen} ders sepete eklendi.\n\nVeritabanı kısıt kontrolü nedeniyle eklenemeyenler:\n"
                + "\n".join(hatalar),
            )
        else:
            QMessageBox.information(
                self,
                "Plan Sepete Eklendi",
                f"{kart.baslik} kapsamındaki {eklenen} ders (+{kart.eklenen_akts} AKTS) sepetinize eklendi.\n"
                "Danışman onayına göndermek için 'Sepeti Kesinleştir' düğmesini kullanabilirsiniz.",
            )
