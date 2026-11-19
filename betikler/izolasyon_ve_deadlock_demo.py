"""MVCC yalıtım düzeyleri (RC / RR / SERIALIZABLE) ve Deadlock (40P01) doğrulama betiği.

Üç deneyi gerçek paralel PostgreSQL oturumlarıyla çalıştırır:
1. READ COMMITTED (Non-Repeatable Read) ile REPEATABLE READ (Snapshot korunumu) farkı
2. SERIALIZABLE düzeyinde yazma çarpıklığı (Write Skew -> SQLSTATE 40001)
3. Ters sırada satır kilitlemede Deadlock (SQLSTATE 40P01) ve kanonik sıralı kilitleme
   (`fn_toplu_kayit_kilitle`) ile kilitlenmenin tamamen önlenmesi
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
import sys
import threading
import time
import psycopg

KOK_DIZIN = Path(__file__).resolve().parent.parent
if str(KOK_DIZIN) not in sys.path:
    sys.path.insert(0, str(KOK_DIZIN))

from app.cekirdek.baglanti import yonetici_dsn


def mvcc_yalitim_deneyi(dsn: str):
    print("\n[1] MVCC YALITIM DÜZEYLERİ DENEYİ (READ COMMITTED / REPEATABLE READ / SERIALIZABLE)")
    print("-" * 82)
    t1 = date(2099, 1, 1)
    t2 = date(2099, 1, 2)

    with psycopg.connect(dsn, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT kayit_id FROM kayit ORDER BY kayit_id LIMIT 1")
            kayit_id = int(cur.fetchone()[0])
            cur.execute("DELETE FROM yoklama WHERE kayit_id = %s AND tarih >= %s", (kayit_id, t1))
            cur.execute("INSERT INTO yoklama (kayit_id, tarih, katildi) VALUES (%s, %s, true)", (kayit_id, t1))

    try:
        # Deney 1A: READ COMMITTED
        with psycopg.connect(dsn, autocommit=False) as ca_conn, psycopg.connect(dsn, autocommit=False) as cb_conn:
            ca_conn.isolation_level = psycopg.IsolationLevel.READ_COMMITTED
            with ca_conn.cursor() as ca, cb_conn.cursor() as cb:
                ca.execute("SELECT katildi FROM yoklama WHERE kayit_id = %s AND tarih = %s", (kayit_id, t1))
                ilk_rc = bool(ca.fetchone()[0])
                cb.execute("UPDATE yoklama SET katildi = false WHERE kayit_id = %s AND tarih = %s", (kayit_id, t1))
                cb_conn.commit()
                ca.execute("SELECT katildi FROM yoklama WHERE kayit_id = %s AND tarih = %s", (kayit_id, t1))
                ikinci_rc = bool(ca.fetchone()[0])
                ca_conn.commit()
        print(
            f"  READ COMMITTED  | İlk okuma: {str(ilk_rc):<5} | B oturumu UPDATE+COMMIT | "
            f"İkinci okuma: {str(ikinci_rc):<5} -> Non-Repeatable Read oluştu"
        )

        # Deney 1B: REPEATABLE READ
        with psycopg.connect(dsn, autocommit=False) as ca_conn, psycopg.connect(dsn, autocommit=False) as cb_conn:
            ca_conn.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
            with ca_conn.cursor() as ca, cb_conn.cursor() as cb:
                ca.execute("SELECT katildi FROM yoklama WHERE kayit_id = %s AND tarih = %s", (kayit_id, t1))
                ilk_rr = bool(ca.fetchone()[0])
                cb.execute("UPDATE yoklama SET katildi = true WHERE kayit_id = %s AND tarih = %s", (kayit_id, t1))
                cb_conn.commit()
                ca.execute("SELECT katildi FROM yoklama WHERE kayit_id = %s AND tarih = %s", (kayit_id, t1))
                ikinci_rr = bool(ca.fetchone()[0])
                ca_conn.commit()
        print(
            f"  REPEATABLE READ | İlk okuma: {str(ilk_rr):<5} | B oturumu UPDATE+COMMIT | "
            f"İkinci okuma: {str(ikinci_rr):<5} -> MVCC anlık görüntüsü (snapshot) korundu"
        )

        # Deney 1C: SERIALIZABLE (Write Skew -> SQLSTATE 40001)
        with psycopg.connect(dsn, autocommit=True) as c_temiz:
            c_temiz.execute("DELETE FROM yoklama WHERE kayit_id = %s AND tarih >= %s", (kayit_id, t1))

        yakalanan_kod = "YOK"
        with psycopg.connect(dsn, autocommit=False) as ca_conn, psycopg.connect(dsn, autocommit=False) as cb_conn:
            ca_conn.isolation_level = psycopg.IsolationLevel.SERIALIZABLE
            cb_conn.isolation_level = psycopg.IsolationLevel.SERIALIZABLE
            with ca_conn.cursor() as ca, cb_conn.cursor() as cb:
                ca.execute(
                    "SELECT count(*) FROM yoklama WHERE kayit_id = %s AND tarih >= %s AND NOT katildi",
                    (kayit_id, t1),
                )
                say_a = int(ca.fetchone()[0])
                cb.execute(
                    "SELECT count(*) FROM yoklama WHERE kayit_id = %s AND tarih >= %s AND NOT katildi",
                    (kayit_id, t1),
                )
                say_b = int(cb.fetchone()[0])

                ca.execute("INSERT INTO yoklama (kayit_id, tarih, katildi) VALUES (%s, %s, false)", (kayit_id, t1))
                cb.execute("INSERT INTO yoklama (kayit_id, tarih, katildi) VALUES (%s, %s, false)", (kayit_id, t2))
                ca_conn.commit()
                try:
                    cb_conn.commit()
                except psycopg.Error as exc:
                    yakalanan_kod = exc.sqlstate or "40001"
                    cb_conn.rollback()

        print(
            f"  SERIALIZABLE    | Paralel okuma ({say_a}/{say_b}) + ayrık INSERT (Write Skew) | "
            f"İkinci COMMIT: SQLSTATE {yakalanan_kod} (serialization_failure)"
        )
        if not (ilk_rc is True and ikinci_rc is False and ilk_rr == ikinci_rr and yakalanan_kod == "40001"):
            raise SystemExit("FAIL | Yalıtım düzeyi deneyi beklenen sonuçları üretmedi.")
    finally:
        with psycopg.connect(dsn, autocommit=True) as c_son:
            c_son.execute("DELETE FROM yoklama WHERE kayit_id = %s AND tarih >= %s", (kayit_id, t1))


def deadlock_deneyi(dsn: str, sirali: bool) -> int:
    with psycopg.connect(dsn, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT kayit_id FROM kayit ORDER BY kayit_id LIMIT 2")
            id1, id2 = [int(r[0]) for r in cur.fetchall()]

    bariyer = threading.Barrier(2)

    def isci(no: int, sira: list[int]):
        t0 = time.perf_counter()
        try:
            with psycopg.connect(dsn, autocommit=False) as conn:
                with conn.cursor() as cur:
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
                    return (no, sira, sure, "00000", "Başarılı (temiz ROLLBACK)")
        except psycopg.Error as exc:
            sure = round((time.perf_counter() - t0) * 1000, 1)
            return (no, sira, sure, exc.sqlstate or "HATA", str(exc).splitlines()[0])

    with ThreadPoolExecutor(max_workers=2) as ex:
        f1 = ex.submit(isci, 1, [id1, id2])
        f2 = ex.submit(isci, 2, [id2, id1])
        sonuclar = [f1.result(), f2.result()]

    deadlock_sayisi = 0
    for no, sira, sure, kod, mesaj in sonuclar:
        if kod == "40P01":
            deadlock_sayisi += 1
        etiket = f"{sira[0]} -> {sira[1]}" + (" (fn_toplu_kayit_kilitle ile sıralandı)" if sirali else "")
        print(f"  İşlem-{no} | Sıra: {etiket:<46} | Süre: {sure:>6.1f} ms | SQLSTATE {kod} | {mesaj}")
    return deadlock_sayisi


def main():
    dsn = yonetici_dsn()
    print("=" * 82)
    print("MVCC YALITIM DÜZEYLERİ VE DEADLOCK (40P01) DOĞRULAMA RAPORU")
    print("=" * 82)

    mvcc_yalitim_deneyi(dsn)

    print("\n[2] TERS SIRALI KİLİTLEME DENEYİ (A->B ve B->A -> Deadlock 40P01 Beklenir)")
    print("-" * 82)
    dl_ters = deadlock_deneyi(dsn, sirali=False)
    if dl_ters != 1:
        raise SystemExit(f"FAIL | Ters sıralı kilitlemede 1 adet 40P01 bekleniyordu, {dl_ters} adet oluştu.")

    print("\n[3] KANONİK SIRALI KİLİTLEME DENEYİ (fn_toplu_kayit_kilitle -> 0 Deadlock Beklenir)")
    print("-" * 82)
    dl_sirali = deadlock_deneyi(dsn, sirali=True)
    if dl_sirali != 0:
        raise SystemExit(f"FAIL | Kanonik sıralı kilitlemede 0 deadlock bekleniyordu, {dl_sirali} adet oluştu.")

    print("\nPASS | MVCC (RC/RR/40001) ve Deadlock (40P01 -> kanonik sıra ile 0 kilitlenme) doğrulandı.")


if __name__ == "__main__":
    main()
