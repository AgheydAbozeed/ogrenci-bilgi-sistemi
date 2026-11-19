"""AKTS yarış durumu (race condition) ve FOR UPDATE satır kilidi testi.

İki paralel veritabanı bağlantısı aynı anda aynı öğrencinin sepetteki iki farklı
6 AKTS'lik dersini (BIL101 ve MAT101) kesinleştirmeye çalışır. Öğrencinin AKTS
limiti geçici olarak 8'e çekilir (6 + 6 = 12 > 8):
- akts_kilidi = 'acik' iken yalnızca 1 işlem başarılı olur, diğeri AKTS_ASIMI alır.
- Test sonunda tüm geçici değişiklikler geri yüklenir.
"""
from __future__ import annotations

from pathlib import Path
import sys
import threading
import psycopg
from psycopg.rows import dict_row

KOK_DIZIN = Path(__file__).resolve().parent.parent
if str(KOK_DIZIN) not in sys.path:
    sys.path.insert(0, str(KOK_DIZIN))

from app.cekirdek.baglanti import yonetici_dsn

CONNINFO = yonetici_dsn()


def hazirla(kilit_durumu: str) -> tuple[int, int, int, str, list[dict]]:
    with psycopg.connect(CONNINFO, row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT deger FROM parametre WHERE anahtar = 'akts_limit_varsayilan'")
            eski_limit = cur.fetchone()["deger"]

            cur.execute("UPDATE parametre SET deger = '8' WHERE anahtar = 'akts_limit_varsayilan'")
            cur.execute("UPDATE parametre SET deger = %s WHERE anahtar = 'akts_kilidi'", (kilit_durumu,))

            cur.execute(
                """SELECT o.kisi_id
                     FROM ogrenci o
                     JOIN kisi k ON k.kisi_id = o.kisi_id
                    WHERE o.ogrenci_no IN ('2026001', '25204') OR k.eposta = 'ogr1@ornek.edu'
                    ORDER BY o.kisi_id
                    LIMIT 1"""
            )
            ogr_id = cur.fetchone()["kisi_id"]

            cur.execute("SELECT fn_aktif_donem_id() AS id")
            donem_id = cur.fetchone()["id"]

            cur.execute(
                """SELECT k.sube_id, k.ders_id, k.donem_id, k.durum
                     FROM kayit k
                     JOIN ders d ON d.ders_id = k.ders_id
                    WHERE k.ogrenci_id = %s
                      AND (k.donem_id = %s OR d.kod IN ('BIL101', 'MAT101'))""",
                (ogr_id, donem_id),
            )
            yedek_kayitlar = cur.fetchall()

            cur.execute(
                "DELETE FROM ogrenci_slot WHERE ogrenci_id = %s AND donem_id = %s",
                (ogr_id, donem_id),
            )
            cur.execute(
                """DELETE FROM kayit
                    WHERE ogrenci_id = %s
                      AND (donem_id = %s OR ders_id IN (SELECT ders_id FROM ders WHERE kod IN ('BIL101', 'MAT101')))""",
                (ogr_id, donem_id),
            )

            cur.execute(
                """SELECT s.sube_id, d.kod FROM sube s
                   JOIN ders d ON d.ders_id = s.ders_id
                  WHERE s.donem_id = %s AND d.kod IN ('BIL101', 'MAT101') AND s.sube_no = 1
                  ORDER BY d.kod""",
                (donem_id,),
            )
            subeler = cur.fetchall()

            cur.execute("SELECT set_config('app.kullanici_id', %s, true)", (str(ogr_id),))
            cur.execute("SELECT fn_sepete_ekle(%s) AS id", (subeler[0]["sube_id"],))
            k1 = cur.fetchone()["id"]
            cur.execute("SELECT fn_sepete_ekle(%s) AS id", (subeler[1]["sube_id"],))
            k2 = cur.fetchone()["id"]
        conn.commit()
    return ogr_id, k1, k2, eski_limit, yedek_kayitlar


def temizle(ogr_id: int, eski_limit: str, yedek_kayitlar: list[dict]):
    with psycopg.connect(CONNINFO) as conn:
        with conn.cursor() as cur:
            cur.execute("SET LOCAL session_replication_role = replica")
            cur.execute("DELETE FROM ogrenci_slot WHERE ogrenci_id = %s AND donem_id = fn_aktif_donem_id()", (ogr_id,))
            cur.execute("DELETE FROM kayit WHERE ogrenci_id = %s AND donem_id = fn_aktif_donem_id()", (ogr_id,))
            for yk in yedek_kayitlar:
                cur.execute(
                    """INSERT INTO kayit (ogrenci_id, sube_id, ders_id, donem_id, durum)
                       VALUES (%s, %s, %s, %s, %s)
                       ON CONFLICT DO NOTHING""",
                    (ogr_id, yk["sube_id"], yk["ders_id"], yk["donem_id"], yk["durum"]),
                )
            cur.execute(
                """INSERT INTO ogrenci_slot (ogrenci_id, donem_id, gun, ders_saati, kayit_id)
                   SELECT k.ogrenci_id, k.donem_id, ss.gun, ss.ders_saati, k.kayit_id
                     FROM kayit k
                     JOIN sube_saat ss ON ss.sube_id = k.sube_id
                    WHERE k.ogrenci_id = %s
                      AND k.donem_id = fn_aktif_donem_id()
                      AND k.durum IN ('sepet', 'onay_bekliyor', 'onayli')
                   ON CONFLICT DO NOTHING""",
                (ogr_id,),
            )
            cur.execute(
                "DELETE FROM ogrenci_slot os WHERE NOT EXISTS (SELECT 1 FROM kayit k WHERE k.kayit_id = os.kayit_id)"
            )
            cur.execute("SET LOCAL session_replication_role = origin")
            cur.execute("UPDATE parametre SET deger = %s WHERE anahtar = 'akts_limit_varsayilan'", (eski_limit,))
            cur.execute("UPDATE parametre SET deger = 'acik' WHERE anahtar = 'akts_kilidi'")
        conn.commit()


def yaris_calistir(kilit_durumu: str) -> tuple[list[str], int]:
    ogr_id, k1, k2, eski_limit, yedek_kayitlar = hazirla(kilit_durumu)
    bariyer = threading.Barrier(2)
    sonuclar: list[str] = []
    kilit = threading.Lock()

    def isci(kayit_id: int):
        with psycopg.connect(CONNINFO, autocommit=False) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT set_config('app.kullanici_id', %s, true)", (str(ogr_id),))
                bariyer.wait()
                try:
                    cur.execute("SELECT fn_kesinlestir(%s)", (kayit_id,))
                    conn.commit()
                    with kilit:
                        sonuclar.append("BASARILI")
                except Exception as e:
                    conn.rollback()
                    with kilit:
                        sonuclar.append("AKTS_ASIMI" if "AKTS_ASIMI" in str(e) else f"HATA:{e}")

    try:
        t1 = threading.Thread(target=isci, args=(k1,))
        t2 = threading.Thread(target=isci, args=(k2,))
        t1.start()
        t2.start()
        t1.join()
        t2.join()

        with psycopg.connect(CONNINFO, row_factory=dict_row) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT coalesce(sum(d.akts), 0) AS toplam
                         FROM kayit k JOIN ders d ON d.ders_id = k.ders_id
                        WHERE k.ogrenci_id = %s AND k.donem_id = fn_aktif_donem_id()
                          AND k.durum = 'onay_bekliyor'""",
                    (ogr_id,),
                )
                toplam_akts = int(cur.fetchone()["toplam"])
        return sorted(sonuclar), toplam_akts
    finally:
        temizle(ogr_id, eski_limit, yedek_kayitlar)


if __name__ == "__main__":
    sonuclar, toplam_akts = yaris_calistir("acik")
    if sonuclar == ["AKTS_ASIMI", "BASARILI"] and toplam_akts == 6:
        print(
            f"PASS | Eszamanli AKTS kilidi (FOR UPDATE) yarisi engelledi | "
            f"Sonuclar: {sonuclar} | Onay Bekleyen AKTS: {toplam_akts}/8"
        )
    else:
        print(f"FAIL | Beklenen ['AKTS_ASIMI', 'BASARILI'] ve 6 AKTS | Gelen: {sonuclar}, {toplam_akts} AKTS")
        raise SystemExit(1)
