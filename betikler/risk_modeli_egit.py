"""Lojistik regresyon risk modelini sentetik veri üzerinde eğitir ve model_surum tablosuna kaydeder."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import psycopg
from psycopg.rows import dict_row

KOK_DIZIN = Path(__file__).resolve().parent.parent
if str(KOK_DIZIN) not in sys.path:
    sys.path.insert(0, str(KOK_DIZIN))

from app.ai.risk_motor import (
    RISK_MODEL_SURUM,
    lojistik_risk_hesapla,
    model_degerlendirme_metrikleri,
    sentetik_risk_modeli_egit,
)
from app.cekirdek.baglanti import yonetici_dsn


def main() -> None:
    rapor = sentetik_risk_modeli_egit()
    km = rapor["karisiklik_matrisi"]
    print("=" * 74)
    print("LOJİSTİK REGRESYON EĞİTİM VE HOLD-OUT DEĞERLENDİRME RAPORU (SENTETİK VERİ)")
    print("=" * 74)
    print(f"Sabit Tohum (Seed)   : {rapor['tohum']}")
    print(f"Eğitim / Test Ayrımı : {rapor['egitim_ornek_sayisi']} eğitim / {rapor['test_ornek_sayisi']} test (%70 / %30)")
    print(f"Hold-out Doğruluk    : %{rapor['dogruluk'] * 100:.1f}")
    print(f"Kesinlik / Duyarlılık: {rapor['kesinlik']:.3f} / {rapor['duyarlilik']:.3f}")
    print(f"F1 Skoru             : {rapor['f1_skoru']:.3f}")
    print(f"ROC-AUC (Mann-Whitney): {rapor['roc_auc']:.3f}")
    print(f"Brier Skoru          : {rapor['brier_skoru']:.3f}")
    print(f"Karışıklık Matrisi   : TP={km['tp']}, FP={km['fp']}, TN={km['tn']}, FN={km['fn']}")
    print(f"Eğitilmiş Ağırlıklar : {rapor['agirliklar']}")

    dsn = yonetici_dsn()
    with psycopg.connect(dsn, autocommit=False, row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT kisi_id FROM kisi WHERE kullanici_no = '10000' OR eposta = 'yonetici@ornek.edu' LIMIT 1"
            )
            yonetici = cur.fetchone()
            if yonetici:
                cur.execute("SELECT set_config('app.kullanici_id', %s, true)", (str(yonetici["kisi_id"]),))

            cur.execute("SELECT * FROM v_danisan_risk_ozellik ORDER BY ogrenci_no")
            satirlar = cur.fetchall()

            tahminler = []
            ogrenciler = []
            skorlar = []
            ozellik_json = []
            for s in satirlar:
                sonuc = lojistik_risk_hesapla(
                    gno=float(s.get("gno") or 2.50),
                    katilim_yuzde=float(s.get("katilim_yuzde") or 85.0),
                    odev_ort_puan=float(s.get("odev_ort_puan") or 70.0),
                    basarisiz_ders_sayisi=int(s.get("basarisiz_ders_sayisi") or 0),
                    aktif_donem_akts=int(s.get("aktif_donem_akts") or 24),
                    ogrenci_id=int(s["ogrenci_id"]),
                    min_gno=float(s.get("min_gno") or 2.00),
                    devamsizlik_siniri=float(s.get("devamsizlik_siniri") or 30.0),
                )
                tahminler.append(sonuc)
                ogrenciler.append(sonuc.ogrenci_id)
                skorlar.append(sonuc.skor)
                ozellik_json.append(json.dumps(sonuc.ozellikler, ensure_ascii=False))

            metrikler = model_degerlendirme_metrikleri(tahminler)
            cur.execute(
                "SELECT fn_ai_model_kaydet(%s, %s::jsonb, %s::int[], %s::numeric[], %s::jsonb[])",
                (
                    RISK_MODEL_SURUM,
                    json.dumps(metrikler, ensure_ascii=False),
                    ogrenciler,
                    skorlar,
                    ozellik_json,
                ),
            )
        conn.commit()
    print(f"model_surum ve risk_tahmin tabloları güncellendi ({len(tahminler)} öğrenci).")


if __name__ == "__main__":
    main()
