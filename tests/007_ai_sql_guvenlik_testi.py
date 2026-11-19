"""SQL koruma katmanı, lojistik risk modeli, ders öneri motoru ve hata çözümleyici birim testleri."""
from __future__ import annotations

import unittest

from app.ai.ders_oneri import ders_basari_tahmini_hesapla, uc_plan_karti_olustur
from app.ai.risk_motor import (
    lojistik_risk_hesapla,
    model_degerlendirme_metrikleri,
    sentetik_risk_modeli_egit,
)
from app.ai.sablon_motor import NIYET_SABLONLARI, niyet_siniflandir
from app.ai.sql_koruma import SemaKatalogu, SqlGuvenlikHatasi, sql_dogrula
from app.cekirdek.hatalar import hata_coz


class TestAiSqlGuvenlik(unittest.TestCase):
    def test_ogrenci_izinli_gorunumler_gecer(self):
        sql = "SELECT ders_kod, ders_ad, akts FROM v_acik_subeler WHERE durum = 'alinabilir'"
        temiz = sql_dogrula(sql, "rol_ogrenci")
        self.assertEqual(temiz, sql)

    def test_ogrenci_mezuniyet_fonksiyonu_gecer(self):
        sql = "SELECT * FROM fn_en_erken_mezuniyet_ben()"
        self.assertEqual(sql_dogrula(sql, "rol_ogrenci"), sql)

    def test_danisman_izinli_gorunum_gecer(self):
        sql = "SELECT ogrenci_no, ad_soyad, gno FROM v_danisanlarim WHERE gno < 2.00 ORDER BY gno ASC"
        self.assertEqual(sql_dogrula(sql, "rol_danisman"), sql)

    def test_ham_tabloya_erisim_engellenir(self):
        for sorgu in (
            "SELECT * FROM ogrenci",
            "SELECT sifre FROM kisi",
            "SELECT * FROM pg_shadow",
            "SELECT * FROM pg_authid",
            "SELECT * FROM pg_catalog.pg_tables",
        ):
            with self.assertRaises(SqlGuvenlikHatasi, msg=sorgu):
                sql_dogrula(sorgu, "rol_ogrenci")

    def test_rol_disi_gorunum_engellenir(self):
        with self.assertRaises(SqlGuvenlikHatasi):
            sql_dogrula("SELECT * FROM v_danisanlarim", "rol_ogrenci")
        with self.assertRaises(SqlGuvenlikHatasi):
            sql_dogrula("SELECT * FROM v_denetim_log", "rol_danisman")

    def test_dml_ve_coklu_ifade_engellenir(self):
        saldirilar = [
            "DELETE FROM v_kayitlarim",
            "SELECT * FROM v_ana_sayfa; DROP TABLE kayit",
            "SELECT 1 /* ; */ ; DELETE FROM kisi",
            "SELECT * FROM v_ana_sayfa -- yorum\n; DROP TABLE ogrenci",
            "WITH x AS (DELETE FROM kisi RETURNING *) SELECT * FROM x",
            "EXPLAIN ANALYZE DELETE FROM kayit",
            "SELECT * INTO yeni_tablo FROM v_ana_sayfa",
        ]
        for s in saldirilar:
            with self.assertRaises(SqlGuvenlikHatasi, msg=s):
                sql_dogrula(s, "rol_ogrenci")

    def test_for_update_kilidi_engellenir(self):
        for s in (
            "SELECT * FROM v_ana_sayfa FOR UPDATE",
            "SELECT * FROM v_ana_sayfa FOR SHARE",
            "SELECT * FROM v_ana_sayfa FOR NO KEY UPDATE",
        ):
            with self.assertRaises(SqlGuvenlikHatasi, msg=s):
                sql_dogrula(s, "rol_ogrenci")

    def test_zararli_fonksiyon_ve_rol_degisimi_engellenir(self):
        saldirilar = [
            "SELECT set_config('app.kisi_id', '1', true) FROM v_ana_sayfa",
            "SELECT fn_denetim_dogrula() FROM v_ana_sayfa",
            "SELECT pg_sleep(10) FROM v_ana_sayfa",
            "SELECT pg_read_file('/etc/passwd') FROM v_ana_sayfa",
            "SELECT lo_import('/tmp/x') FROM v_ana_sayfa",
            "SELECT dblink('host=evil', 'SELECT 1') FROM v_ana_sayfa",
            "SET ROLE rol_yonetici",
            "RESET ROLE",
            "COPY (SELECT * FROM v_ana_sayfa) TO PROGRAM 'sh'",
            "SELECT $$merhaba$$; DROP TABLE ogrenci",
        ]
        for s in saldirilar:
            with self.assertRaises(SqlGuvenlikHatasi, msg=s):
                sql_dogrula(s, "rol_ogrenci")

    def test_katalog_rolleri_tanimli(self):
        for rol in ("rol_ogrenci", "rol_danisman", "rol_ogretim_uyesi", "rol_sekreter", "rol_yonetici"):
            self.assertTrue(len(SemaKatalogu.izinli_kaynaklar(rol)) > 0)

    def test_tum_sablonlar_beyaz_listeden_gecer(self):
        for sablon in NIYET_SABLONLARI:
            sql, _ = sablon.sql_uret(sablon.ornek_soru)
            for rol in sablon.roller:
                self.assertEqual(sql_dogrula(sql, rol), sql)

    def test_temel_sorular_dogru_niyete_eslenir(self):
        s1, g1 = niyet_siniflandir("GNO'su 2'nin altındaki danışanlarım kimler?", "rol_danisman")
        self.assertEqual(s1.kod, "danisman_dusuk_gno")
        self.assertGreaterEqual(g1, 60)

        s2, _ = niyet_siniflandir("Bu dönem hangi dersleri alabilirim?", "rol_ogrenci")
        self.assertEqual(s2.kod, "ogrenci_alinabilir_dersler")

        s3, _ = niyet_siniflandir("Ne zaman mezun olurum?", "rol_ogrenci")
        self.assertEqual(s3.kod, "ogrenci_mezuniyet_zamani")

        # Öğrenci rolü danışman şablonuna erişemez
        s_ogr, _ = niyet_siniflandir("Danışanlarımın risk durumu nedir?", "rol_ogrenci")
        self.assertIn("rol_ogrenci", s_ogr.roller)

    def test_lojistik_risk_egitim_ve_holdout_tekrarlanabilirligi(self):
        m1 = sentetik_risk_modeli_egit(tohum=42)
        m2 = sentetik_risk_modeli_egit(tohum=42)
        self.assertEqual(m1["dogruluk"], m2["dogruluk"])
        self.assertEqual(m1["f1_skoru"], m2["f1_skoru"])
        self.assertEqual(m1["roc_auc"], m2["roc_auc"])
        self.assertEqual(m1["brier_skoru"], m2["brier_skoru"])
        self.assertEqual(m1["karisiklik_matrisi"], m2["karisiklik_matrisi"])
        self.assertTrue(0.60 <= m1["dogruluk"] <= 0.92)
        self.assertTrue(0.65 <= m1["roc_auc"] <= 0.96)
        self.assertLess(m1["agirliklar"]["gno"], 0.0)
        self.assertGreater(m1["agirliklar"]["basarisiz_ders_sayisi"], 0.0)

    def test_lojistik_risk_ve_uc_neden_hesabi(self):
        yuksek = lojistik_risk_hesapla(
            gno=1.55,
            katilim_yuzde=55.0,
            odev_ort_puan=42.0,
            basarisiz_ders_sayisi=2,
            aktif_donem_akts=30,
        )
        dusuk = lojistik_risk_hesapla(
            gno=3.45,
            katilim_yuzde=95.0,
            odev_ort_puan=88.0,
            basarisiz_ders_sayisi=0,
            aktif_donem_akts=24,
        )
        self.assertGreater(yuksek.skor, dusuk.skor)
        self.assertEqual(len(yuksek.nedenler), 3)
        self.assertTrue(yuksek.nedenler[0].risk_artirici_mi)
        self.assertFalse(dusuk.nedenler[0].risk_artirici_mi)

        metrik = model_degerlendirme_metrikleri([yuksek, dusuk])
        self.assertEqual(metrik["tahmin_sayisi"], 2)
        self.assertEqual(sum(metrik["histogram_sayilari"]), 2)

    def test_ne_degisirse_simulasyon_monotonlugu(self):
        taban = lojistik_risk_hesapla(
            gno=1.90,
            katilim_yuzde=62.0,
            odev_ort_puan=50.0,
            basarisiz_ders_sayisi=1,
            aktif_donem_akts=30,
        )
        iyilesmis = lojistik_risk_hesapla(
            gno=1.90,
            katilim_yuzde=92.0,
            odev_ort_puan=85.0,
            basarisiz_ders_sayisi=1,
            aktif_donem_akts=30,
        )
        kotulesmis = lojistik_risk_hesapla(
            gno=1.90,
            katilim_yuzde=40.0,
            odev_ort_puan=30.0,
            basarisiz_ders_sayisi=1,
            aktif_donem_akts=30,
        )
        self.assertLess(iyilesmis.skor, taban.skor)
        self.assertGreater(kotulesmis.skor, taban.skor)

    def test_ders_basari_tahmini_aralik_ve_siralama(self):
        secmeli_yuksek_gno = ders_basari_tahmini_hesapla(
            ders_kod="SEC105",
            ders_ad="Doğal Dil İşleme",
            akts=5,
            ogrenci_gno=3.40,
            ogrenci_sinif=2,
            daha_once_kaldi_mi=False,
        )
        zor_tekrar_dusuk_gno = ders_basari_tahmini_hesapla(
            ders_kod="MAT201",
            ders_ad="Diferansiyel Denklemler",
            akts=6,
            ogrenci_gno=1.65,
            ogrenci_sinif=1,
            daha_once_kaldi_mi=True,
        )
        self.assertTrue(35 <= secmeli_yuksek_gno.basari_yuzde <= 98)
        self.assertTrue(35 <= zor_tekrar_dusuk_gno.basari_yuzde <= 98)
        self.assertGreater(secmeli_yuksek_gno.basari_yuzde, zor_tekrar_dusuk_gno.basari_yuzde)

    def test_uc_plan_karti_kisit_ve_siralamasi(self):
        ornek_subeler = [
            {"sube_id": 1, "ders_kod": "BIL201", "ders_ad": "Veri Yapıları", "akts": 6, "saatler": "Pzt 1, Pzt 2", "durum": "alinabilir"},
            {"sube_id": 2, "ders_kod": "BIL202", "ders_ad": "Veritabanı", "akts": 6, "saatler": "Sal 1, Sal 2", "durum": "alinabilir"},
            {"sube_id": 3, "ders_kod": "MAT201", "ders_ad": "Dif. Denklemler", "akts": 6, "saatler": "Car 1, Car 2", "durum": "alinabilir"},
            {"sube_id": 4, "ders_kod": "SEC101", "ders_ad": "Seçmeli A", "akts": 6, "saatler": "Per 1, Per 2", "durum": "alinabilir"},
            {"sube_id": 5, "ders_kod": "SEC102", "ders_ad": "Seçmeli B", "akts": 6, "saatler": "Cum 1, Cum 2", "durum": "alinabilir"},
            {"sube_id": 6, "ders_kod": "BIL301", "ders_ad": "Yapay Zeka", "akts": 6, "saatler": "Pzt 1, Pzt 2", "durum": "onkosul_eksik"},
        ]
        planlar = uc_plan_karti_olustur(
            subeler_veri=ornek_subeler,
            akts_limiti=24,
            mevcut_secili_akts=0,
            ogrenci_gno=2.80,
            ogrenci_sinif=2,
        )
        self.assertEqual([p.kod for p in planlar], ["hizli", "dengeli", "guvenli"])
        for p in planlar:
            self.assertLessEqual(p.toplam_akts, 24)
            self.assertTrue(all(s["durum"] == "alinabilir" for s in p.subeler))
            self.assertTrue(len(p.gerekce) > 20)
        self.assertGreaterEqual(planlar[0].toplam_akts, planlar[2].toplam_akts)
        self.assertGreaterEqual(planlar[2].ortalama_basari_yuzde, planlar[0].ortalama_basari_yuzde)

    def test_hata_coz_ve_pyside_bagimsizligi(self):
        m_akts = hata_coz(RuntimeError("AKTS_ASIMI: 24 + 8 > limit 30"))
        self.assertIn("30", m_akts)
        self.assertIn("32", m_akts)

        m_onk = hata_coz(RuntimeError("ONKOSUL_EKSIK: BIL201 icin BIL102 gerekli"))
        self.assertIn("BIL201", m_onk)
        self.assertIn("BIL102", m_onk)

        m_yetki = hata_coz(RuntimeError("YETKISIZ: erisim engellendi"))
        self.assertIn("yetkiniz", m_yetki.lower())

        m_bilinmeyen = hata_coz(RuntimeError("Beklenmeyen veritabani hatasi"))
        self.assertIn("Beklenmeyen veritabani hatasi", m_bilinmeyen)

    def test_tasarim_tokenlari_ve_wcag_kontrast(self):
        from app.tema import BOSLUK_OLCEGI, KOSE_OLCEGI, OLCULER, YAZI_OLCEGI, tum_palet_kontrast_raporu

        self.assertNotIn("Inter", OLCULER["yazi_tipi"])
        self.assertEqual(BOSLUK_OLCEGI["xs"], 4)
        self.assertEqual(BOSLUK_OLCEGI["2xl"], 32)
        self.assertEqual(KOSE_OLCEGI["kart"], 8)
        self.assertIn("baslik_1", YAZI_OLCEGI)

        rapor = tum_palet_kontrast_raporu()
        self.assertGreaterEqual(len(rapor), 16)
        for satir in rapor:
            self.assertTrue(
                satir["gecer_mi"],
                f"{satir['ad']} kontrast eşiği altında: {satir['oran']}:1 ({satir['fg']} / {satir['bg']})",
            )

    def test_ai_merkezi_metrik_anahtarlari(self):
        ornek = lojistik_risk_hesapla(
            gno=2.10,
            katilim_yuzde=72.0,
            odev_ort_puan=60.0,
            basarisiz_ders_sayisi=1,
            aktif_donem_akts=24,
            ogrenci_id=1,
        )
        metrik = model_degerlendirme_metrikleri([ornek])
        zorunlu_anahtarlar = [
            "ortalama_guven",
            "tahmin_sayisi",
            "dusuk_risk_sayisi",
            "orta_risk_sayisi",
            "yuksek_risk_sayisi",
            "dogruluk",
            "f1_skoru",
            "brier_skoru",
            "karisiklik_matrisi",
            "histogram_sayilari",
            "ortalama_risk",
            "adalet_ozeti",
        ]
        for k in zorunlu_anahtarlar:
            self.assertIn(k, metrik)


if __name__ == "__main__":
    unittest.main()
