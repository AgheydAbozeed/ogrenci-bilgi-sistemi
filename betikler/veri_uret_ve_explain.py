"""Toplu sentetik veri üretimi, fiziksel depolama ölçümü ve EXPLAIN (ANALYZE, BUFFERS) karşılaştırması.

Varsayılan olarak tüm sentetik satırları ve geçici indeks değişikliklerini tek bir hareket
içinde (BEGIN ... ROLLBACK) çalıştırır; böylece mevcut veritabanı verisini kirletmez.
Verinin kalıcı olmasını isterseniz `--kalici` bayrağı ile çalıştırabilirsiniz.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
import psycopg
from psycopg.rows import dict_row

KOK_DIZIN = Path(__file__).resolve().parent.parent
if str(KOK_DIZIN) not in sys.path:
    sys.path.insert(0, str(KOK_DIZIN))

from app.cekirdek.baglanti import yonetici_dsn


def _explain_calistir(cur: psycopg.Cursor, sql_metin: str, params: tuple = ()) -> list[str]:
    cur.execute(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT) {sql_metin}", params)
    return [r["QUERY PLAN"] if isinstance(r, dict) else r[0] for r in cur.fetchall()]


def _plan_yazdir(baslik: str, satirlar: list[str]):
    print(f"\n--- {baslik} ---")
    for s in satirlar:
        print(f"  {s}")


def calistir(kalici: bool = False):
    dsn = yonetici_dsn()
    print("=" * 78)
    print("SORGU OPTİMİZASYONU, FİZİKSEL DEPOLAMA VE EXPLAIN (ANALYZE, BUFFERS) RAPORU")
    print("=" * 78)

    with psycopg.connect(dsn, autocommit=False, row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute("SET LOCAL session_replication_role = replica")
            cur.execute("SET LOCAL random_page_cost = 4.0")

            # 1) 800 sentetik öğrenci, ek şubeler, 12.000 ders kaydı ve 24.000 not kaydı üret
            cur.execute(
                """
                WITH yeni_kisiler AS (
                    INSERT INTO kisi (ad, soyad, eposta, kullanici_no)
                    SELECT 'Öğrenci_' || gs,
                           'Soyad_' || gs,
                           'sentetik_' || gs || '@ogrenci.edu.tr',
                           '9' || lpad(gs::text, 4, '0')
                      FROM generate_series(1, 800) AS gs
                    RETURNING kisi_id, kullanici_no
                ),
                varsayilan_muf AS (
                    SELECT m.program_id, m.mufredat_id
                      FROM mufredat m
                     ORDER BY m.mufredat_id
                     LIMIT 1
                )
                INSERT INTO ogrenci (kisi_id, ogrenci_no, program_id, mufredat_id, giris_yili)
                SELECT yk.kisi_id,
                       yk.kullanici_no,
                       vm.program_id,
                       vm.mufredat_id,
                       (2023 + (yk.kisi_id % 3))::smallint
                  FROM yeni_kisiler yk
                  CROSS JOIN varsayilan_muf vm
                """
            )

            # Seçiciliği gerçekçi tutmak için mevcut ders/dönem kombinasyonlarında ek şubeler aç
            cur.execute(
                """
                INSERT INTO sube (ders_id, donem_id, sube_no, ogretim_uyesi_id)
                SELECT d.ders_id,
                       dn.donem_id,
                       (10 + sira)::smallint,
                       (SELECT kisi_id FROM ogretim_uyesi ORDER BY kisi_id LIMIT 1)
                  FROM (SELECT ders_id FROM ders ORDER BY ders_id LIMIT 15) d
                  CROSS JOIN (SELECT donem_id FROM donem ORDER BY donem_id LIMIT 3) dn
                  CROSS JOIN generate_series(1, 2) AS sira
                ON CONFLICT (ders_id, donem_id, sube_no) DO NOTHING
                """
            )

            cur.execute(
                """
                INSERT INTO degerlendirme_bileseni (sube_id, ad, agirlik)
                SELECT s.sube_id, b.ad, b.agirlik
                  FROM sube s
                  CROSS JOIN (VALUES ('Vize', 40.0), ('Final', 60.0)) AS b(ad, agirlik)
                 WHERE NOT EXISTS (
                     SELECT 1 FROM degerlendirme_bileseni db WHERE db.sube_id = s.sube_id
                 )
                """
            )

            # 800 öğrenci x 15 farklı (ders, dönem) şubesi = 12.000 tekil kayıt
            cur.execute(
                """
                WITH hedef_ogrenciler AS (
                    SELECT kisi_id, row_number() OVER (ORDER BY kisi_id DESC) AS rn
                      FROM ogrenci
                     WHERE ogrenci_no LIKE '9%'
                ),
                hedef_havuz AS (
                    SELECT DISTINCT ON (s.ders_id, s.donem_id)
                           s.sube_id, s.ders_id, s.donem_id,
                           row_number() OVER (ORDER BY s.ders_id, s.donem_id) AS grup_no
                      FROM sube s
                     WHERE s.sube_no >= 10
                     ORDER BY s.ders_id, s.donem_id, s.sube_id
                     LIMIT 15
                ),
                tum_alt_subeler AS (
                    SELECT s.sube_id, s.ders_id, s.donem_id, s.sube_no
                      FROM sube s
                     WHERE s.sube_no >= 10
                )
                INSERT INTO kayit (ogrenci_id, sube_id, ders_id, donem_id, durum)
                SELECT ho.kisi_id,
                       COALESCE(alt.sube_id, hh.sube_id),
                       hh.ders_id,
                       hh.donem_id,
                       CASE WHEN (ho.rn + hh.grup_no) % 25 = 0 THEN 'birakti' ELSE 'onayli' END
                  FROM hedef_ogrenciler ho
                  CROSS JOIN hedef_havuz hh
                  LEFT JOIN tum_alt_subeler alt
                         ON alt.ders_id = hh.ders_id
                        AND alt.donem_id = hh.donem_id
                        AND alt.sube_no = (11 + (ho.rn % 2))::smallint
                """
            )

            # Her onaylı sentetik kayıt için Vize ve Final notu (yaklaşık 23.000+ satır)
            cur.execute(
                """
                INSERT INTO not_kaydi (kayit_id, bilesen_id, sube_id, puan, ilan_edildi)
                SELECT k.kayit_id,
                       db.bilesen_id,
                       k.sube_id,
                       (45 + ((k.kayit_id + db.bilesen_id) % 51))::numeric(5,2),
                       true
                  FROM kayit k
                  JOIN ogrenci o ON o.kisi_id = k.ogrenci_id
                  JOIN degerlendirme_bileseni db ON db.sube_id = k.sube_id
                 WHERE o.ogrenci_no LIKE '9%'
                   AND k.durum = 'onayli'
                ON CONFLICT (kayit_id, bilesen_id) DO NOTHING
                """
            )

            cur.execute("ANALYZE kisi, ogrenci, sube, degerlendirme_bileseni, kayit, not_kaydi")

            # 2) Satır sayıları ve fiziksel tablo / indeks boyutları
            print("\n[1] TABLO SATIR SAYILARI VE FİZİKSEL DEPOLAMA ÖLÇÜMÜ (pg_size_pretty)")
            print(f"{'Tablo':<24} {'Satır':>10} {'Tablo Boyutu':>15} {'İndeks Boyutu':>15} {'Toplam Boyut':>15}")
            print("-" * 83)
            for tablo in ("not_kaydi", "kayit", "ogrenci", "kisi", "sube", "denetim_log"):
                cur.execute(f"SELECT count(*) AS adet FROM {tablo}")
                adet = int(cur.fetchone()["adet"])
                cur.execute(
                    """
                    SELECT pg_size_pretty(pg_relation_size(%s::regclass)) AS tablo_boyut,
                           pg_size_pretty(pg_indexes_size(%s::regclass)) AS indeks_boyut,
                           pg_size_pretty(pg_total_relation_size(%s::regclass)) AS toplam_boyut
                    """,
                    (tablo, tablo, tablo),
                )
                b = cur.fetchone()
                print(
                    f"{tablo:<24} {adet:>10,d} {b['tablo_boyut']:>15} "
                    f"{b['indeks_boyut']:>15} {b['toplam_boyut']:>15}"
                )

            # Ölçüm yapılacak örnek şubeyi deterministik seç (kayıt sayısı 400'e en yakın, eşitlikte küçük sube_id)
            cur.execute(
                """
                SELECT sube_id, count(*) AS kayit_sayisi
                  FROM kayit
                 GROUP BY sube_id
                HAVING count(*) BETWEEN 50 AND 450
                 ORDER BY abs(count(*) - 400) ASC, sube_id ASC
                 LIMIT 1
                """
            )
            secili = cur.fetchone()
            hedef_sube_id = int(secili["sube_id"])
            hedef_adet = int(secili["kayit_sayisi"])
            print(f"\nSeçilen örnek şube: sube_id={hedef_sube_id} ({hedef_adet} kayıt satırı)")

            sorgu_tekil = "SELECT kayit_id, ogrenci_id, durum FROM kayit WHERE sube_id = %s"
            sorgu_birlesim = """
                SELECT o.ogrenci_no, k.durum, db.ad AS bilesen, nk.puan
                  FROM kayit k
                  JOIN ogrenci o ON o.kisi_id = k.ogrenci_id
                  JOIN not_kaydi nk ON nk.kayit_id = k.kayit_id AND nk.sube_id = k.sube_id
                  JOIN degerlendirme_bileseni db ON db.bilesen_id = nk.bilesen_id
                 WHERE k.sube_id = %s
            """

            # 3) İndeks Öncesi (ikincil şube indekslerini geçici kaldır)
            cur.execute("DROP INDEX IF EXISTS ix_kayit_sube, ix_not_sube, ix_not_kayit_sube, ix_not_bilesen_sube")
            cur.execute("ANALYZE kayit, not_kaydi")

            print("\n[2] İNDEKS ÖNCESİ SORGULAMA PLANLARI (İkincil FK İndeksleri Yok)")
            _plan_yazdir(
                "Sorgu A (Tek Tablo Şube Kayıt Listesi - İndekssiz)",
                _explain_calistir(cur, sorgu_tekil, (hedef_sube_id,)),
            )
            _plan_yazdir(
                "Sorgu B (4 Tablolu Şube Not Çizelgesi Birleşimi - İndekssiz)",
                _explain_calistir(cur, sorgu_birlesim, (hedef_sube_id,)),
            )

            # 4) İndeks Sonrası (ikincil şube indekslerini yeniden oluştur)
            cur.execute("CREATE INDEX ix_kayit_sube ON kayit (sube_id)")
            cur.execute("CREATE INDEX ix_not_sube ON not_kaydi (sube_id)")
            cur.execute("CREATE INDEX ix_not_kayit_sube ON not_kaydi (kayit_id, sube_id)")
            cur.execute("CREATE INDEX ix_not_bilesen_sube ON not_kaydi (bilesen_id, sube_id)")
            cur.execute("ANALYZE kayit, not_kaydi")

            print("\n[3] İNDEKS SONRASI SORGULAMA PLANLARI (B-Tree FK İndeksleri Aktif)")
            _plan_yazdir(
                "Sorgu A (Tek Tablo Şube Kayıt Listesi - İndeksli)",
                _explain_calistir(cur, sorgu_tekil, (hedef_sube_id,)),
            )
            _plan_yazdir(
                "Sorgu B (4 Tablolu Şube Not Çizelgesi Birleşimi - İndeksli)",
                _explain_calistir(cur, sorgu_birlesim, (hedef_sube_id,)),
            )

            # 5) Düşük seçicilik negatif örneği (İndeks olmasına rağmen Seq Scan seçimi)
            cur.execute("CREATE INDEX ix_gecici_kayit_durum ON kayit (durum)")
            cur.execute("ANALYZE kayit")
            print("\n[4] DÜŞÜK SEÇİCİLİK NEGATİF ÖRNEĞİ (İndeks Var Ama Maliyet Modeli Seq Scan Seçer)")
            _plan_yazdir(
                "Sorgu C (durum = 'onayli' -> tablonun ~%95'i eşleştiğinde ix_gecici_kayit_durum kullanılmaz)",
                _explain_calistir(
                    cur,
                    "SELECT kayit_id, ogrenci_id, sube_id FROM kayit WHERE durum = 'onayli'",
                ),
            )
            cur.execute("DROP INDEX ix_gecici_kayit_durum")

            cur.execute("SET LOCAL session_replication_role = origin")

        if kalici:
            conn.commit()
            print("\n[SONUÇ] --kalici bayrağı verildi: sentetik veriler veritabanına kaydedildi (COMMIT).")
        else:
            conn.rollback()
            print("\n[SONUÇ] Varsayılan güvenli kip: tüm sentetik veriler geri alındı (ROLLBACK), veritabanı temiz kaldı.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Toplu veri üretimi ve EXPLAIN ANALYZE ölçüm aracı")
    parser.add_argument(
        "--kalici",
        action="store_true",
        help="Sentetik verileri ROLLBACK yapmak yerine kalıcı olarak COMMIT eder",
    )
    args = parser.parse_args()
    calistir(kalici=args.kalici)
