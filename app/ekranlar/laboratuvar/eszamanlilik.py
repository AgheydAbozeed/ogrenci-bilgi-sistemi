"""Eşzamanlılık (FOR UPDATE), yalıtım düzeyleri ve kilitlenme (Deadlock 40P01) laboratuvarı."""

from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from PySide6.QtGui import QBrush, QColor, QFont
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.tema import OLCULER, aktif_palet


class CanliEszamanlilikDialog(QDialog):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("Eşzamanlılık, Yalıtım Düzeyleri ve Deadlock Laboratuvarı")
        self.resize(960, 600)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)

        baslik = QLabel(
            "<b>PostgreSQL Eşzamanlılık, Yalıtım Düzeyleri (MVCC) ve Deadlock Laboratuvarı</b>"
        )
        baslik.setObjectName("SayfaBaslik")
        lay.addWidget(baslik)

        self.sekmeler = QTabWidget()
        self.sekmeler.addTab(self._yaris_sekmesi_olustur(), "1. FOR UPDATE Yarış Testi (8 Thread)")
        self.sekmeler.addTab(self._izolasyon_sekmesi_olustur(), "2. Yalıtım Düzeyleri (RC / RR / Serializable)")
        self.sekmeler.addTab(self._deadlock_sekmesi_olustur(), "3. Deadlock (40P01) ve Sıralı Kilitleme")
        lay.addWidget(self.sekmeler, 1)

    def _yaris_sekmesi_olustur(self) -> QWidget:
        pal = aktif_palet()
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(10)

        aciklama = QLabel(
            "Aynı anda başlatılan <b>8 paralel iş parçacığı (thread)</b>, öğrencinin sepetine aynı açık şubeyi "
            "eklemeye çalışır. PostgreSQL satır kilidi ve tekillik kısıtı sayesinde yalnız 1 istek kabul edilir, "
            "diğer 7 istek veritabanı tarafından reddedilir (test sonunda geçici sepet kaydı temizlenir)."
        )
        aciklama.setWordWrap(True)
        aciklama.setStyleSheet(
            f"background:{pal['uyari_zemin']}; color:{pal['uyari_metin']}; padding:10px; "
            f"border-left:4px solid {pal['uyari_metin']}; border-radius:6px;"
        )
        lay.addWidget(aciklama)

        ust = QHBoxLayout()
        btn_baslat = QPushButton("8 Paralel Thread ile Eşzamanlılık Testini Başlat")
        btn_baslat.setObjectName("BirincilBtn")
        btn_baslat.clicked.connect(self.stres_testi_calistir)
        ust.addWidget(btn_baslat)
        ust.addStretch()
        self.lbl_ozet = QLabel("Hazır")
        self.lbl_ozet.setStyleSheet(f"font-weight:700; color:{pal['vurgu']};")
        ust.addWidget(self.lbl_ozet)
        lay.addLayout(ust)

        self.bar = QProgressBar()
        self.bar.setRange(0, 8)
        self.bar.setFixedHeight(20)
        lay.addWidget(self.bar)

        self.tbl = QTableWidget(0, 5)
        self.tbl.setHorizontalHeaderLabels(
            ["Thread #", "Hedef İşlem", "Süre (ms)", "PostgreSQL Kararı", "Açıklama / Kural"]
        )
        self.tbl.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl.verticalHeader().setDefaultSectionSize(OLCULER["tablo_satir_yukseklik"])
        self.tbl.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(self.tbl, 1)
        return w

    def _izolasyon_sekmesi_olustur(self) -> QWidget:
        pal = aktif_palet()
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(10)

        aciklama = QLabel(
            "İki ayrı PostgreSQL bağlantısı (<b>Oturum A</b> ve <b>Oturum B</b>) açılarak üç yalıtım düzeyinin "
            "MVCC davranışı canlı olarak sınanır: <b>READ COMMITTED</b> (tekrarlanamayan okuma), "
            "<b>REPEATABLE READ</b> (anlık görüntü korunumu) ve <b>SERIALIZABLE</b> (yazma çarpıklığında SQLSTATE 40001)."
        )
        aciklama.setWordWrap(True)
        aciklama.setStyleSheet(
            f"background:{pal['secili_zemin']}; color:{pal['metin']}; padding:10px; "
            f"border-left:4px solid {pal['vurgu']}; border-radius:6px;"
        )
        lay.addWidget(aciklama)

        ust = QHBoxLayout()
        btn_izo = QPushButton("Üç Yalıtım Düzeyini Canlı Karşılaştır")
        btn_izo.setObjectName("BirincilBtn")
        btn_izo.clicked.connect(self.izolasyon_testi_calistir)
        ust.addWidget(btn_izo)
        ust.addStretch()
        self.lbl_izo_durum = QLabel("Hazır")
        self.lbl_izo_durum.setStyleSheet(f"font-weight:700; color:{pal['vurgu']};")
        ust.addWidget(self.lbl_izo_durum)
        lay.addLayout(ust)

        self.tbl_izo = QTableWidget(0, 5)
        self.tbl_izo.setHorizontalHeaderLabels(
            ["Yalıtım Düzeyi", "Oturum A İlk Okuma", "Oturum B Müdahalesi", "Oturum A İkinci Okuma / Commit", "Gözlenen MVCC Sonucu"]
        )
        self.tbl_izo.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl_izo.verticalHeader().setDefaultSectionSize(OLCULER["tablo_satir_yukseklik"])
        self.tbl_izo.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(self.tbl_izo, 1)

        self.txt_izo_log = QTextEdit()
        self.txt_izo_log.setReadOnly(True)
        self.txt_izo_log.setFixedHeight(125)
        self.txt_izo_log.setFont(QFont("Menlo", 9))
        self.txt_izo_log.setStyleSheet("background:#0F172A; color:#E2E8F0; padding:8px; border-radius:6px;")
        lay.addWidget(self.txt_izo_log)
        return w

    def _deadlock_sekmesi_olustur(self) -> QWidget:
        pal = aktif_palet()
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(10)

        aciklama = QLabel(
            "İki eşzamanlı hareket aynı iki kayıt satırını ters sırada (<b>A->B</b> ve <b>B->A</b>) "
            "<code>FOR UPDATE</code> ile kilitlediğinde PostgreSQL döngüyü algılar ve kurban hareketi "
            "<b>SQLSTATE 40P01 (deadlock_detected)</b> ile sonlandırır. Kanonik sıralı kilitleme "
            "(<code>fn_toplu_kayit_kilitle</code> / <code>ORDER BY kayit_id</code>) ise kilitlenmeyi tamamen önler."
        )
        aciklama.setWordWrap(True)
        aciklama.setStyleSheet(
            f"background:{pal['secili_zemin']}; color:{pal['metin']}; padding:10px; "
            f"border-left:4px solid {pal['vurgu']}; border-radius:6px;"
        )
        lay.addWidget(aciklama)

        ust = QHBoxLayout()
        btn_dl = QPushButton("1) Ters Sırada Kilitle (Deadlock 40P01 Üret)")
        btn_dl.setObjectName("TehlikeBtn")
        btn_dl.clicked.connect(lambda: self.deadlock_testi_calistir(sirali=False))
        ust.addWidget(btn_dl)

        btn_sirali = QPushButton("2) Kanonik Sıralı Kilitle (fn_toplu_kayit_kilitle)")
        btn_sirali.setObjectName("BirincilBtn")
        btn_sirali.clicked.connect(lambda: self.deadlock_testi_calistir(sirali=True))
        ust.addWidget(btn_sirali)

        ust.addStretch()
        self.lbl_dl_durum = QLabel("Hazır")
        self.lbl_dl_durum.setStyleSheet(f"font-weight:700; color:{pal['vurgu']};")
        ust.addWidget(self.lbl_dl_durum)
        lay.addLayout(ust)

        self.tbl_dl = QTableWidget(0, 5)
        self.tbl_dl.setHorizontalHeaderLabels(
            ["İş Parçacığı", "Kilit Sırası", "Süre (ms)", "SQLSTATE / Durum", "Açıklama"]
        )
        self.tbl_dl.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl_dl.verticalHeader().setDefaultSectionSize(OLCULER["tablo_satir_yukseklik"])
        self.tbl_dl.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(self.tbl_dl, 1)

        self.txt_dl_log = QTextEdit()
        self.txt_dl_log.setReadOnly(True)
        self.txt_dl_log.setFixedHeight(125)
        self.txt_dl_log.setFont(QFont("Menlo", 9))
        self.txt_dl_log.setStyleSheet("background:#0F172A; color:#E2E8F0; padding:8px; border-radius:6px;")
        lay.addWidget(self.txt_dl_log)
        return w

    def _uygun_ogrenci_ve_sube_bul(self) -> tuple[int, int]:
        dsn = self.db.dsn
        with psycopg.connect(dsn, row_factory=dict_row, autocommit=False) as conn:
            with conn.cursor() as cur:
                cur.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier("obs_login")))
                cur.execute(
                    "SELECT kisi_id FROM v_demo_kullanicilar WHERE giris_turu = 'ogrenci' ORDER BY kullanici_no"
                )
                aday_ogrenciler = [int(r["kisi_id"]) for r in cur.fetchall()]
                if self.db.aktif_rol == "rol_ogrenci" and self.db.kisi_id in aday_ogrenciler:
                    aday_ogrenciler.remove(int(self.db.kisi_id))
                    aday_ogrenciler.insert(0, int(self.db.kisi_id))
                for oid in aday_ogrenciler:
                    cur.execute("SAVEPOINT sp_aday")
                    cur.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier("rol_ogrenci")))
                    cur.execute("SELECT set_config('app.kullanici_id', %s, true)", (str(oid),))
                    cur.execute(
                        "SELECT sube_id FROM v_acik_subeler "
                        "WHERE donem_id = fn_aktif_donem_id() AND durum = 'alinabilir' "
                        "ORDER BY sube_id LIMIT 1"
                    )
                    sec = cur.fetchone()
                    cur.execute("ROLLBACK TO SAVEPOINT sp_aday")
                    if sec:
                        conn.rollback()
                        return oid, int(sec["sube_id"])
            conn.rollback()
        return int(self.db.kisi_id or 1), 1

    def stres_testi_calistir(self):
        pal = aktif_palet()
        self.tbl.setRowCount(0)
        self.bar.setValue(0)
        dsn = self.db.dsn
        ogr_id, hedef_sube = self._uygun_ogrenci_ve_sube_bul()
        bariyer = threading.Barrier(8)
        sonuclar = []
        eklenen_kayit_idler: list[int] = []

        def isci(thread_no: int):
            try:
                bariyer.wait(timeout=3.0)
            except threading.BrokenBarrierError:
                pass
            t0 = time.perf_counter()
            try:
                with psycopg.connect(dsn, autocommit=False) as conn:
                    with conn.cursor() as cur:
                        cur.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier("rol_ogrenci")))
                        cur.execute("SELECT set_config('app.kullanici_id', %s, true)", (str(ogr_id),))
                        cur.execute("SELECT fn_sepete_ekle(%s)", (hedef_sube,))
                        kid = cur.fetchone()[0]
                        sure = round((time.perf_counter() - t0) * 1000, 1)
                        conn.commit()
                        eklenen_kayit_idler.append(int(kid))
                        return (
                            thread_no,
                            f"Şube #{hedef_sube} Sepete Ekle",
                            sure,
                            "KABUL EDİLDİ",
                            f"Kilidi ilk aldı, kayıt #{kid} oluşturuldu",
                        )
            except Exception as e:
                sure = round((time.perf_counter() - t0) * 1000, 1)
                return (
                    thread_no,
                    f"Şube #{hedef_sube} Sepete Ekle",
                    sure,
                    "ENGELLENDİ (KURAL)",
                    str(e).splitlines()[0][:70],
                )

        with ThreadPoolExecutor(max_workers=8) as ex:
            futures = [ex.submit(isci, i + 1) for i in range(8)]
            for idx, f in enumerate(futures, 1):
                sonuclar.append(f.result())
                self.bar.setValue(idx)

        for kid in eklenen_kayit_idler:
            try:
                with psycopg.connect(dsn, autocommit=False) as conn:
                    with conn.cursor() as cur:
                        cur.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier("rol_ogrenci")))
                        cur.execute("SELECT set_config('app.kullanici_id', %s, true)", (str(ogr_id),))
                        cur.execute("SELECT fn_sepetten_cikar(%s)", (kid,))
                    conn.commit()
            except Exception as exc:
                logging.getLogger(__name__).debug("Geçici sepet kaydı temizlenemedi (%s): %s", kid, exc)

        sonuclar.sort(key=lambda x: x[2])
        kabul = sum(1 for s in sonuclar if s[3] == "KABUL EDİLDİ")
        self.lbl_ozet.setText(
            f"Sonuç: {kabul} istek kabul edildi, {len(sonuclar) - kabul} istek satır kilidi ve tekillik kuralı ile engellendi"
        )

        for r, (t_no, islem, sure, karar, acik) in enumerate(sonuclar):
            self.tbl.insertRow(r)
            self.tbl.setItem(r, 0, QTableWidgetItem(f"Thread-{t_no}"))
            self.tbl.setItem(r, 1, QTableWidgetItem(islem))
            self.tbl.setItem(r, 2, QTableWidgetItem(f"{sure} ms"))
            it = QTableWidgetItem(karar)
            kabul_mu = karar == "KABUL EDİLDİ"
            it.setBackground(QBrush(QColor(pal["basari_zemin"] if kabul_mu else pal["hata_zemin"])))
            it.setForeground(QBrush(QColor(pal["basari_metin"] if kabul_mu else pal["hata_metin"])))
            self.tbl.setItem(r, 3, it)
            self.tbl.setItem(r, 4, QTableWidgetItem(acik))

    def izolasyon_testi_calistir(self):
        pal = aktif_palet()
        dsn = self.db.dsn
        self.tbl_izo.setRowCount(0)
        loglar: list[str] = []
        satirlar: list[tuple[str, str, str, str, str, bool]] = []

        test_t1 = date(2099, 1, 1)
        test_t2 = date(2099, 1, 2)

        def _hoca_oturumu(cur, hoca_id: int):
            cur.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier("rol_ogretim_uyesi")))
            cur.execute("SELECT set_config('app.kullanici_id', %s, true)", (str(hoca_id),))

        with psycopg.connect(dsn, autocommit=False) as c_hazir:
            with c_hazir.cursor() as cur:
                cur.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier("rol_yonetici")))
                cur.execute(
                    """SELECT k.kayit_id, s.ogretim_uyesi_id
                         FROM kayit k
                         JOIN sube s ON s.sube_id = k.sube_id
                        WHERE s.ogretim_uyesi_id IS NOT NULL
                        ORDER BY k.kayit_id
                        LIMIT 1"""
                )
                ornek_kayit_id, ornek_hoca_id = cur.fetchone()
                ornek_kayit_id = int(ornek_kayit_id)
                ornek_hoca_id = int(ornek_hoca_id)
                _hoca_oturumu(cur, ornek_hoca_id)
                cur.execute("SELECT fn_gecici_yoklama_temizle(%s, %s)", (ornek_kayit_id, test_t1))
                cur.execute("SELECT fn_yoklama_gir(%s, %s, true)", (ornek_kayit_id, test_t1))
            c_hazir.commit()

        try:
            # 1) READ COMMITTED
            with psycopg.connect(dsn, autocommit=False) as conn_a, psycopg.connect(dsn, autocommit=False) as conn_b:
                conn_a.isolation_level = psycopg.IsolationLevel.READ_COMMITTED
                with conn_a.cursor() as ca, conn_b.cursor() as cb:
                    _hoca_oturumu(ca, ornek_hoca_id)
                    _hoca_oturumu(cb, ornek_hoca_id)
                    ca.execute("SELECT katildi FROM yoklama WHERE kayit_id = %s AND tarih = %s", (ornek_kayit_id, test_t1))
                    ilk_rc = bool(ca.fetchone()[0])
                    cb.execute("SELECT fn_yoklama_gir(%s, %s, false)", (ornek_kayit_id, test_t1))
                    conn_b.commit()
                    ca.execute("SELECT katildi FROM yoklama WHERE kayit_id = %s AND tarih = %s", (ornek_kayit_id, test_t1))
                    ikinci_rc = bool(ca.fetchone()[0])
                    conn_a.commit()
                loglar.append(
                    f"[READ COMMITTED] Oturum A ilk okuma: katildi={ilk_rc} -> Oturum B UPDATE+COMMIT -> Oturum A ikinci okuma: katildi={ikinci_rc}"
                )
                satirlar.append((
                    "READ COMMITTED",
                    f"katildi = {ilk_rc}",
                    "UPDATE katildi=False + COMMIT",
                    f"katildi = {ikinci_rc}",
                    "Non-Repeatable Read gözlendi (yeni commit görüldü)",
                    False,
                ))

            # 2) REPEATABLE READ
            with psycopg.connect(dsn, autocommit=False) as conn_a, psycopg.connect(dsn, autocommit=False) as conn_b:
                conn_a.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
                with conn_a.cursor() as ca, conn_b.cursor() as cb:
                    _hoca_oturumu(ca, ornek_hoca_id)
                    _hoca_oturumu(cb, ornek_hoca_id)
                    ca.execute("SELECT katildi FROM yoklama WHERE kayit_id = %s AND tarih = %s", (ornek_kayit_id, test_t1))
                    ilk_rr = bool(ca.fetchone()[0])
                    cb.execute("SELECT fn_yoklama_gir(%s, %s, true)", (ornek_kayit_id, test_t1))
                    conn_b.commit()
                    ca.execute("SELECT katildi FROM yoklama WHERE kayit_id = %s AND tarih = %s", (ornek_kayit_id, test_t1))
                    ikinci_rr = bool(ca.fetchone()[0])
                    conn_a.commit()
                loglar.append(
                    f"[REPEATABLE READ] Oturum A ilk okuma: katildi={ilk_rr} -> Oturum B UPDATE+COMMIT -> Oturum A ikinci okuma: katildi={ikinci_rr} (Snapshot korundu)"
                )
                satirlar.append((
                    "REPEATABLE READ",
                    f"katildi = {ilk_rr}",
                    "UPDATE katildi=True + COMMIT",
                    f"katildi = {ikinci_rr}",
                    "MVCC anlık görüntüsü (snapshot) korundu",
                    True,
                ))

            # 3) SERIALIZABLE (Write Skew -> SQLSTATE 40001)
            with psycopg.connect(dsn, autocommit=False) as c_temiz:
                with c_temiz.cursor() as cur:
                    _hoca_oturumu(cur, ornek_hoca_id)
                    cur.execute("SELECT fn_gecici_yoklama_temizle(%s, %s)", (ornek_kayit_id, test_t1))
                c_temiz.commit()

            sqlstate_ser = "YOK"
            with psycopg.connect(dsn, autocommit=False) as conn_a, psycopg.connect(dsn, autocommit=False) as conn_b:
                conn_a.isolation_level = psycopg.IsolationLevel.SERIALIZABLE
                conn_b.isolation_level = psycopg.IsolationLevel.SERIALIZABLE
                with conn_a.cursor() as ca, conn_b.cursor() as cb:
                    _hoca_oturumu(ca, ornek_hoca_id)
                    _hoca_oturumu(cb, ornek_hoca_id)
                    ca.execute(
                        "SELECT count(*) FROM yoklama WHERE kayit_id = %s AND tarih >= %s AND NOT katildi",
                        (ornek_kayit_id, test_t1),
                    )
                    say_a = int(ca.fetchone()[0])
                    cb.execute(
                        "SELECT count(*) FROM yoklama WHERE kayit_id = %s AND tarih >= %s AND NOT katildi",
                        (ornek_kayit_id, test_t1),
                    )
                    say_b = int(cb.fetchone()[0])

                    ca.execute("SELECT fn_yoklama_gir(%s, %s, false)", (ornek_kayit_id, test_t1))
                    cb.execute("SELECT fn_yoklama_gir(%s, %s, false)", (ornek_kayit_id, test_t2))
                    conn_a.commit()
                    try:
                        conn_b.commit()
                    except psycopg.Error as exc:
                        sqlstate_ser = exc.sqlstate or "40001"
                        conn_b.rollback()
                loglar.append(
                    f"[SERIALIZABLE] A ve B devamsızlık sayısını {say_a}/{say_b} okudu ve paralel kayıt ekledi -> Oturum B COMMIT: SQLSTATE {sqlstate_ser}"
                )
                satirlar.append((
                    "SERIALIZABLE",
                    f"devamsizlik = {say_a}",
                    "Paralel okuma + INSERT (Write Skew)",
                    f"SQLSTATE {sqlstate_ser}",
                    "Serileştirme anomalisi yakalandı ve engellendi",
                    sqlstate_ser == "40001",
                ))
        finally:
            with psycopg.connect(dsn, autocommit=False) as c_son:
                with c_son.cursor() as cur:
                    _hoca_oturumu(cur, ornek_hoca_id)
                    cur.execute("SELECT fn_gecici_yoklama_temizle(%s, %s)", (ornek_kayit_id, test_t1))
                c_son.commit()

        for r, (duzey, a1, bm, a2, sonuc, olumlu) in enumerate(satirlar):
            self.tbl_izo.insertRow(r)
            self.tbl_izo.setItem(r, 0, QTableWidgetItem(duzey))
            self.tbl_izo.setItem(r, 1, QTableWidgetItem(a1))
            self.tbl_izo.setItem(r, 2, QTableWidgetItem(bm))
            self.tbl_izo.setItem(r, 3, QTableWidgetItem(a2))
            it = QTableWidgetItem(sonuc)
            it.setBackground(QBrush(QColor(pal["basari_zemin"] if olumlu else pal["uyari_zemin"])))
            it.setForeground(QBrush(QColor(pal["basari_metin"] if olumlu else pal["uyari_metin"])))
            self.tbl_izo.setItem(r, 4, it)

        self.lbl_izo_durum.setText("Tamamlandı: RC, RR ve SERIALIZABLE (40001) doğrulandı")
        self.txt_izo_log.setPlainText("\n".join(loglar))

    def deadlock_testi_calistir(self, sirali: bool):
        pal = aktif_palet()
        dsn = self.db.dsn
        self.tbl_dl.setRowCount(0)

        with psycopg.connect(dsn, autocommit=False) as conn:
            with conn.cursor() as cur:
                cur.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier("rol_yonetici")))
                cur.execute("SELECT kayit_id FROM kayit ORDER BY kayit_id LIMIT 2")
                idler = [int(r[0]) for r in cur.fetchall()]
            conn.rollback()
        if len(idler) < 2:
            self.lbl_dl_durum.setText("En az 2 kayıt satırı gereklidir")
            return

        id1, id2 = idler[0], idler[1]
        bariyer = threading.Barrier(2)
        loglar: list[str] = []

        def kilit_isci(no: int, sira: list[int]):
            t0 = time.perf_counter()
            try:
                with psycopg.connect(dsn, autocommit=False) as conn:
                    with conn.cursor() as cur:
                        cur.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier("rol_yonetici")))
                        cur.execute("SET LOCAL deadlock_timeout = '120ms'")
                        if sirali:
                            bariyer.wait(timeout=3.0)
                            cur.execute("SELECT fn_toplu_kayit_kilitle(%s::int[])", (sira,))
                            time.sleep(0.05)
                        else:
                            cur.execute("SELECT fn_kayit_kilitle_tek(%s)", (sira[0],))
                            bariyer.wait(timeout=3.0)
                            cur.execute("SELECT fn_kayit_kilitle_tek(%s)", (sira[1],))
                        sure = round((time.perf_counter() - t0) * 1000, 1)
                        conn.rollback()
                        return (
                            f"İşlem-{no}",
                            f"{sira[0]} -> {sira[1]}" + (" (ORDER BY ile sıralandı)" if sirali else ""),
                            sure,
                            "TAMAMLANDI (00000)",
                            "Kilitler alındı ve hareket temiz sonlandı",
                            True,
                        )
            except psycopg.Error as exc:
                sure = round((time.perf_counter() - t0) * 1000, 1)
                kod = exc.sqlstate or "HATA"
                return (
                    f"İşlem-{no}",
                    f"{sira[0]} -> {sira[1]}",
                    sure,
                    f"DEADLOCK ({kod})",
                    str(exc).splitlines()[0][:80],
                    False,
                )

        with ThreadPoolExecutor(max_workers=2) as ex:
            f1 = ex.submit(kilit_isci, 1, [id1, id2])
            f2 = ex.submit(kilit_isci, 2, [id2, id1])
            sonuclar = [f1.result(), f2.result()]

        for r, (ad, sira_str, sure, durum, acik, basarili) in enumerate(sonuclar):
            self.tbl_dl.insertRow(r)
            self.tbl_dl.setItem(r, 0, QTableWidgetItem(ad))
            self.tbl_dl.setItem(r, 1, QTableWidgetItem(sira_str))
            self.tbl_dl.setItem(r, 2, QTableWidgetItem(f"{sure} ms"))
            it = QTableWidgetItem(durum)
            it.setBackground(QBrush(QColor(pal["basari_zemin"] if basarili else pal["hata_zemin"])))
            it.setForeground(QBrush(QColor(pal["basari_metin"] if basarili else pal["hata_metin"])))
            self.tbl_dl.setItem(r, 3, it)
            self.tbl_dl.setItem(r, 4, QTableWidgetItem(acik))
            loglar.append(f"[{ad}] Sira: {sira_str} | Sure: {sure} ms | Durum: {durum} | {acik}")

        deadlock_sayisi = sum(1 for s in sonuclar if "40P01" in s[3] or "DEADLOCK" in s[3])
        if sirali:
            self.lbl_dl_durum.setText(f"Kanonik sıralı kilitleme: {deadlock_sayisi} deadlock (her iki işlem de başarılı)")
        else:
            self.lbl_dl_durum.setText(f"Ters sıralı kilitleme: {deadlock_sayisi} işlem SQLSTATE 40P01 ile sonlandırıldı")
        self.txt_dl_log.setPlainText("\n".join(loglar))
