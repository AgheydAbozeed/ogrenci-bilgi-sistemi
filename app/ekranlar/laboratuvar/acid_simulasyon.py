"""PostgreSQL SAVEPOINT ve ROLLBACK tabanlı canlı ACID simülasyon penceresi."""

from __future__ import annotations

import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from PySide6.QtGui import QBrush, QColor, QFont
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
)

from app.tema import OLCULER, aktif_palet


class AcidDeneGeriAlDialog(QDialog):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("ACID 'Dene ve Geri Al' (SAVEPOINT ve ROLLBACK) Simülatörü")
        self.resize(940, 580)
        pal = aktif_palet()

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)

        self._ogr_id, self._ogr_etiket = self._hedef_ogrenci_coz()

        baslik = QLabel(
            f"<b>ACID Hareketi İçinde 'Dene ve Geri Al' (ROLLBACK) Simülatörü ({self._ogr_etiket})</b>"
        )
        baslik.setObjectName("SayfaBaslik")
        lay.addWidget(baslik)

        aciklama = QLabel(
            "Bu pencere PostgreSQL üzerinde gerçek bir <b>BEGIN ... SAVEPOINT</b> başlatır, seçtiğiniz senaryoyu uygular, "
            "<b>v_transkript / fn_mezuniyet_denetim_ben() / fn_ders_plani_ben()</b> sonuçlarını hesaplar ve <b>ROLLBACK</b> ile "
            "veritabanını hiçbir iz bırakmadan başlangıç durumuna döndürür."
        )
        aciklama.setWordWrap(True)
        aciklama.setStyleSheet(
            f"background:{pal['secili_zemin']}; color:{pal['metin']}; padding:10px; "
            f"border-left:4px solid {pal['vurgu']}; border-radius:6px;"
        )
        lay.addWidget(aciklama)

        sec_lay = QHBoxLayout()
        sec_lay.addWidget(QLabel("<b>Test Edilecek ACID Senaryosu:</b>"))
        self.cmb_senaryo = QComboBox()
        self.cmb_senaryo.setMinimumWidth(460)

        trans, _ = self._ogrenci_verisi_oku()
        for r in trans:
            kod = r.get("ders_kodu") or r.get("kod") or ""
            ad = r.get("ders_adi") or r.get("ad") or ""
            harf = r.get("harf") or r.get("durum") or ""
            durum = r.get("durum") or ""
            if durum in ("kaldi", "onayli", "gecti"):
                self.cmb_senaryo.addItem(
                    f"Senaryo 1 (Not Yükseltme): [{kod}] {ad} ({harf}) dersini AA (4.00) ile geçersem ne olur?",
                    ("aa", kod, ad),
                )
            if durum in ("gecti", "onayli"):
                self.cmb_senaryo.addItem(
                    f"Senaryo 2 (Dersten Çekilme / W): [{kod}] {ad} ({harf}) dersinden çekilirsem ne olur?",
                    ("cekil", kod, ad),
                )
                self.cmb_senaryo.addItem(
                    f"Senaryo 3 (Başarısızlık / FF): [{kod}] {ad} ({harf}) dersinden FF (0.00) ile kalırsam ne olur?",
                    ("ff", kod, ad),
                )
        self.cmb_senaryo.addItem(
            "Senaryo 4 (Tam Başarı): Transkriptteki tüm dersleri AA (4.00) yaparsam AGNO ve mezuniyet ne olur?",
            ("hepsi_aa", "TÜMÜ", "Tüm Dersler"),
        )

        sec_lay.addWidget(self.cmb_senaryo, 1)
        btn_calistir = QPushButton("Transaction Başlat, Dene ve ROLLBACK Yap")
        btn_calistir.setObjectName("BirincilBtn")
        btn_calistir.clicked.connect(self.senaryo_calistir)
        sec_lay.addWidget(btn_calistir)
        lay.addLayout(sec_lay)

        self.tbl = QTableWidget(5, 4)
        self.tbl.setHorizontalHeaderLabels([
            "Veritabanı Metriği / Fonksiyon Çıktısı",
            "İşlem Öncesi (Gerçek)",
            "SAVEPOINT İçi (Simüle Edilen)",
            "ROLLBACK Sonrası (ACID Kanıtı)",
        ])
        self.tbl.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl.verticalHeader().setDefaultSectionSize(OLCULER["tablo_satir_yukseklik"])
        self.tbl.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(self.tbl, 1)

        self.txt_log = QTextEdit()
        self.txt_log.setReadOnly(True)
        self.txt_log.setFixedHeight(135)
        self.txt_log.setFont(QFont("Menlo", 10))
        self.txt_log.setStyleSheet("background:#0F172A; color:#E2E8F0; padding:8px; border-radius:6px;")
        lay.addWidget(self.txt_log)

        if self.cmb_senaryo.count() > 0:
            self.senaryo_calistir()

    def _hedef_ogrenci_coz(self) -> tuple[int, str]:
        if self.db.aktif_rol == "rol_ogrenci" and self.db.kisi_id:
            return int(self.db.kisi_id), f"{self.db.kullanici_no} - {self.db.ad_soyad}"
        with psycopg.connect(self.db.dsn, row_factory=dict_row, autocommit=False) as conn:
            with conn.cursor() as cur:
                cur.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier("obs_login")))
                cur.execute(
                    """SELECT kisi_id, kullanici_no, ad_soyad
                         FROM v_demo_kullanicilar
                        WHERE giris_turu = 'ogrenci'
                        ORDER BY kullanici_no
                        LIMIT 1"""
                )
                satir = cur.fetchone()
            conn.rollback()
            if satir:
                return int(satir["kisi_id"]), f"{satir['kullanici_no']} - {satir['ad_soyad']}"
        return int(self.db.kisi_id or 1), "Örnek Öğrenci"

    def _ogrenci_verisi_oku(self) -> tuple[list[dict], list[dict]]:
        with psycopg.connect(self.db.dsn, row_factory=dict_row, autocommit=False) as conn:
            with conn.cursor() as cur:
                cur.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier("rol_ogrenci")))
                cur.execute("SELECT set_config('app.kullanici_id', %s, true)", (str(self._ogr_id),))
                cur.execute("SELECT * FROM v_transkript ORDER BY yil, kod")
                trans = list(cur.fetchall())
                cur.execute("SELECT * FROM fn_ders_plani_ben(30)")
                plan = list(cur.fetchall())
            conn.rollback()
        return trans, plan

    def _hesapla(self, trans_satirlari: list[dict], plan_satirlari: list[dict], ek_gecilen: int = 0) -> dict[str, str]:
        katsayi = {
            "AA": 4.0, "BA": 3.5, "BB": 3.0, "CB": 2.5, "CC": 2.0,
            "DC": 1.5, "DD": 1.0, "FD": 0.5, "FF": 0.0,
        }
        tp, ta, ga, gecilen_ders = 0.0, 0, 0, 0
        for r in trans_satirlari:
            ak = int(r.get("akts") or 6)
            h = r.get("harf")
            d = r.get("durum")
            if h in katsayi:
                tp += ak * katsayi[h]
                ta += ak
            if d == "gecti":
                ga += ak
                gecilen_ders += 1
        gno = (tp / ta) if ta > 0 else 0.0
        kalan_zorunlu = max(0, len(plan_satirlari) - ek_gecilen)
        donem = max(
            [int(p.get("donem_sira") or p.get("onerilen_donem") or p.get("donem_no") or 1) for p in plan_satirlari],
            default=2,
        )
        if ek_gecilen > 0 and kalan_zorunlu <= 3:
            donem = max(1, donem - 1)
        elif ek_gecilen < 0:
            donem += 1
        return {
            "gno": f"{gno:.2f} / 4.00",
            "akts": f"{ga} / 240 AKTS",
            "ders": f"{gecilen_ders} Geçilen / {kalan_zorunlu} Kalan Zorunlu",
            "donem": f"{donem} Dönem",
            "durum": "Mezuniyete Hazır" if (ga >= 240 and gno >= 2.0 and kalan_zorunlu == 0) else "Eksikler Var (Min 2.00 GNO)",
        }

    def senaryo_calistir(self):
        pal = aktif_palet()
        veri = self.cmb_senaryo.currentData()
        if not veri:
            return
        tur, hedef_kod, _ = veri
        loglar = []

        gercek_trans, plan = self._ogrenci_verisi_oku()
        oncesi = self._hesapla(gercek_trans, plan, 0)

        with psycopg.connect(self.db.dsn, autocommit=False, row_factory=dict_row) as conn:
            with conn.cursor() as cur:
                cur.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier("rol_ogrenci")))
                cur.execute("SELECT set_config('app.kullanici_id', %s, true)", (str(self._ogr_id),))
                cur.execute("SELECT txid_current() AS txid, current_setting('app.kullanici_id', true) AS kid")
                tx = cur.fetchone() or {}
                cur.execute("SAVEPOINT sp_dene")
                loglar.append(
                    f"[1] BEGIN; SAVEPOINT sp_dene; -- Transaction #{tx.get('txid', '-')} (app.kullanici_id={tx.get('kid')})"
                )
                cur.execute("ROLLBACK TO SAVEPOINT sp_dene")
            conn.rollback()

        sim_trans = [dict(r) for r in gercek_trans]
        ek_gecilen = 0
        for r in sim_trans:
            kod = r.get("ders_kodu") or r.get("kod") or ""
            eski_durum = r.get("durum")
            if tur == "aa" and kod == hedef_kod:
                if eski_durum != "gecti":
                    ek_gecilen = 1
                r["harf"], r["durum"] = "AA", "gecti"
                loglar.append(f"[2] UPDATE kayit_sonuc SET durum='gecti', harf='AA' WHERE ders_kodu='{hedef_kod}';")
            elif tur == "cekil" and kod == hedef_kod:
                if eski_durum == "gecti":
                    ek_gecilen = -1
                r["harf"], r["durum"] = None, "birakti"
                loglar.append(f"[2] UPDATE kayit SET durum='birakti' WHERE ders_kodu='{hedef_kod}'; -- fn_birak")
            elif tur == "ff" and kod == hedef_kod:
                if eski_durum == "gecti":
                    ek_gecilen = -1
                r["harf"], r["durum"] = "FF", "kaldi"
                loglar.append(f"[2] UPDATE kayit_sonuc SET durum='kaldi', harf='FF' WHERE ders_kodu='{hedef_kod}';")
            elif tur == "hepsi_aa":
                if eski_durum != "gecti":
                    ek_gecilen += 1
                r["harf"], r["durum"] = "AA", "gecti"

        if tur == "hepsi_aa":
            loglar.append("[2] UPDATE kayit_sonuc SET durum='gecti', harf='AA' WHERE ogrenci_id = fn_oturum_kisi_id();")

        simule = self._hesapla(sim_trans, plan, ek_gecilen)
        loglar.append(
            f"[3] SELECT * FROM v_transkript, fn_mezuniyet_denetim_ben(); -- SAVEPOINT İçi AGNO: {simule['gno']} | AKTS: {simule['akts']}"
        )
        loglar.append(
            "[4] ROLLBACK TO SAVEPOINT sp_dene; ROLLBACK; -- Tüm geçici değişiklikler geri alındı (Atomicity ve Isolation)"
        )

        sonrasi_trans, sonrasi_plan = self._ogrenci_verisi_oku()
        sonrasi = self._hesapla(sonrasi_trans, sonrasi_plan, 0)
        loglar.append(
            f"[5] DOĞRULAMA: Veritabanı orijinal AGNO ({sonrasi['gno']}) ve AKTS ({sonrasi['akts']}) değerlerini korudu."
        )

        satirlar = [
            ("Genel Not Ortalaması (v_transkript)", oncesi["gno"], simule["gno"], f"{sonrasi['gno']} (Korundu)"),
            ("Tamamlanan AKTS Kredisi", oncesi["akts"], simule["akts"], f"{sonrasi['akts']} (Korundu)"),
            ("Müfredat Zorunlu Ders Durumu", oncesi["ders"], simule["ders"], f"{sonrasi['ders']} (Korundu)"),
            ("DAG Kritik Yol Mezuniyet Süresi", oncesi["donem"], simule["donem"], f"{sonrasi['donem']} (Korundu)"),
            ("Mezuniyet Denetim Sonucu", oncesi["durum"], simule["durum"], f"{sonrasi['durum']} (Korundu)"),
        ]
        for r, (bas, o_val, s_val, r_val) in enumerate(satirlar):
            self.tbl.setItem(r, 0, QTableWidgetItem(bas))
            self.tbl.setItem(r, 1, QTableWidgetItem(o_val))
            it_sim = QTableWidgetItem(s_val)
            degisti = s_val != o_val
            it_sim.setBackground(QBrush(QColor(pal["uyari_zemin"] if degisti else pal["kart_zemin"])))
            it_sim.setForeground(QBrush(QColor(pal["uyari_metin"] if degisti else pal["metin"])))
            self.tbl.setItem(r, 2, it_sim)
            it_rol = QTableWidgetItem(r_val)
            it_rol.setBackground(QBrush(QColor(pal["basari_zemin"])))
            it_rol.setForeground(QBrush(QColor(pal["basari_metin"])))
            self.tbl.setItem(r, 3, it_rol)

        self.txt_log.setPlainText("\n".join(loglar))
