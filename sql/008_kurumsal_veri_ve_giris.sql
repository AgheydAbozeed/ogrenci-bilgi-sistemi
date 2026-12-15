-- =====================================================================
-- 008_kurumsal_veri_ve_giris.sql
-- Bolumler, mufredatlar, ogrenciler, gecmis donem kayitlari ve pgcrypto giris dogrulamasi
-- =====================================================================
BEGIN;
SET LOCAL session_replication_role = replica;

ALTER TABLE kisi ADD COLUMN IF NOT EXISTS kullanici_no varchar(12) UNIQUE;
ALTER TABLE kisi ADD COLUMN IF NOT EXISTS sifre text NOT NULL DEFAULT '123456';

DELETE FROM parametre WHERE anahtar LIKE 'risk_%';

INSERT INTO parametre (anahtar, deger, aciklama) VALUES
  ('akts_limit_varsayilan',    '30',   'Taban donemlik AKTS ust siniri (AGNO < 2.50 veya yeni ogrenci; degistiginde tum kademeleri kaydirir)'),
  ('akts_limit_orta',          '45',   'Orta basari (2.50 <= AGNO < 3.00) donemlik AKTS ust siniri'),
  ('akts_limit_yuksek',        '50',   'Yuksek basari (AGNO >= 3.00) donemlik AKTS ust siniri'),
  ('mezuniyet_min_gno',        '2.00', 'Mezuniyet ve akademik yeterlilik icin asgari AGNO (GNO) alt siniri'),
  ('mezuniyet_toplam_akts',    '240',  'Lisans mezuniyeti icin tamamlanmasi gereken toplam AKTS kredisi'),
  ('tekrar_ders_kurali',       'son',  'Tekrar alinan derste sayilan not: son | en_yuksek'),
  ('devamsizlik_siniri_yuzde', '30',   'Derse devamsizlik ust siniri (%)'),
  ('akts_kilidi',              'acik', 'acik = ogrenci satiri FOR UPDATE ile kilitlenir, kapali = kilitsiz calisir')
ON CONFLICT (anahtar) DO UPDATE
  SET aciklama = EXCLUDED.aciklama;

-- 1) BOLUMLER VE PROGRAMLAR (1: Bilgisayar, 2: Yazilim, 3: Yapay Zeka)
INSERT INTO bolum (ad) VALUES
  ('Bilgisayar Mühendisliği'),
  ('Yazılım Mühendisliği'),
  ('Yapay Zeka ve Veri Mühendisliği')
ON CONFLICT (ad) DO NOTHING;

INSERT INTO program (bolum_id, ad, toplam_akts, min_gno)
SELECT b.bolum_id, b.ad || ' (Lisans)', 240, 2.00
FROM bolum b
WHERE b.ad IN ('Bilgisayar Mühendisliği', 'Yazılım Mühendisliği', 'Yapay Zeka ve Veri Mühendisliği')
ON CONFLICT (bolum_id, ad) DO NOTHING;

INSERT INTO mufredat (program_id, giris_yili)
SELECT p.program_id, y.yil
FROM program p
CROSS JOIN (VALUES (2023), (2024), (2025), (2026)) AS y(yil)
WHERE p.ad IN (
  'Bilgisayar Mühendisliği (Lisans)',
  'Yazılım Mühendisliği (Lisans)',
  'Yapay Zeka ve Veri Mühendisliği (Lisans)'
)
ON CONFLICT (program_id, giris_yili) DO NOTHING;

-- 003_ornek_veri.sql'den gelen ASCII 'Yapay Zeka ve Veri Muhendisligi' mukerrer bolum/program/mufredat kayitlarini
-- Turkce 'Yapay Zeka ve Veri Mühendisliği' kayitlariyla birlestir ve mukerrerleri temizle
DO $$
DECLARE
  v_eski_bolum int;
  v_yeni_bolum int;
  v_eski_prog int;
  v_yeni_prog int;
BEGIN
  SELECT bolum_id INTO v_eski_bolum FROM bolum WHERE ad = 'Yapay Zeka ve Veri Muhendisligi';
  SELECT bolum_id INTO v_yeni_bolum FROM bolum WHERE ad = 'Yapay Zeka ve Veri Mühendisliği';

  IF v_eski_bolum IS NOT NULL AND v_yeni_bolum IS NOT NULL AND v_eski_bolum <> v_yeni_bolum THEN
    SELECT program_id INTO v_eski_prog FROM program WHERE bolum_id = v_eski_bolum LIMIT 1;
    SELECT program_id INTO v_yeni_prog FROM program WHERE bolum_id = v_yeni_bolum LIMIT 1;

    IF v_eski_prog IS NOT NULL AND v_yeni_prog IS NOT NULL THEN
      UPDATE ogrenci o
         SET program_id = v_yeni_prog,
             mufredat_id = COALESCE(
               (SELECT m2.mufredat_id FROM mufredat m2 WHERE m2.program_id = v_yeni_prog AND m2.giris_yili = o.giris_yili LIMIT 1),
               (SELECT m2.mufredat_id FROM mufredat m2 WHERE m2.program_id = v_yeni_prog ORDER BY m2.giris_yili DESC LIMIT 1)
             )
       WHERE o.program_id = v_eski_prog;

      DELETE FROM gereksinim_grubu_ders
       WHERE grup_id IN (
         SELECT gg.grup_id FROM gereksinim_grubu gg
         JOIN mufredat m ON m.mufredat_id = gg.mufredat_id
         WHERE m.program_id = v_eski_prog
       );
      DELETE FROM gereksinim_grubu
       WHERE mufredat_id IN (SELECT mufredat_id FROM mufredat WHERE program_id = v_eski_prog);
      DELETE FROM mufredat_ders
       WHERE mufredat_id IN (SELECT mufredat_id FROM mufredat WHERE program_id = v_eski_prog);
      DELETE FROM mufredat WHERE program_id = v_eski_prog;
      DELETE FROM program WHERE program_id = v_eski_prog;
    END IF;

    UPDATE ogretim_uyesi SET bolum_id = v_yeni_bolum WHERE bolum_id = v_eski_bolum;
    DELETE FROM bolum WHERE bolum_id = v_eski_bolum;
  END IF;

  -- ASCII 'Zorunlu Cekirdek' ve 'Secmeli Havuz' gruplarini da temizle
  DELETE FROM gereksinim_grubu_ders
   WHERE grup_id IN (SELECT grup_id FROM gereksinim_grubu WHERE ad IN ('Zorunlu Cekirdek', 'Secmeli Havuz'));
  DELETE FROM gereksinim_grubu WHERE ad IN ('Zorunlu Cekirdek', 'Secmeli Havuz');
END $$;

-- 2) DERSLER (Kurumsal Ders Adlari ve AKTS)
INSERT INTO ders (kod, ad, akts, teorik_saat, uygulama_saat) VALUES
  ('BIL101', 'Algoritma ve Programlamaya Giriş I', 6, 3, 2),
  ('MAT101', 'Matematik I (Kalkülüs I)',           6, 4, 0),
  ('FIZ101', 'Genel Fizik I',                      6, 3, 2),
  ('BIL103', 'Bilgisayar Mühendisliğine Giriş',    4, 2, 0),
  ('BIL102', 'Nesne Yönelimli Programlama',        6, 3, 2),
  ('MAT102', 'Matematik II (Kalkülüs II)',         6, 4, 0),
  ('MAT104', 'Ayrık Matematik',                    5, 3, 0),
  ('BIL201', 'Veri Yapıları ve Algoritmalar',      6, 3, 2),
  ('BIL203', 'Sayısal Tasarım ve Mantık Devreleri',6, 3, 2),
  ('MAT201', 'Doğrusal Cebir',                     5, 3, 0),
  ('BIL202', 'Veritabanı Yönetim Sistemleri',      6, 3, 2),
  ('BIL204', 'İşletim Sistemleri',                 6, 3, 2),
  ('BIL206', 'Algoritma Analizi',                  5, 3, 0),
  ('BIL301', 'Yazılım Mühendisliği',               6, 3, 0),
  ('BIL302', 'Yapay Zeka ve Makine Öğrenmesi',     6, 3, 2),
  ('BIL304', 'Bilgisayar Ağları',                  5, 3, 0),
  ('SEC101', 'Bulut Bilişim ve Dağıtık Sistemler', 6, 3, 0),
  ('SEC102', 'Siber Güvenlik ve Kriptografi',      6, 3, 0),
  ('SEC103', 'Derin Öğrenme Uygulamaları',         6, 3, 0),
  ('SEC104', 'Mobil Uygulama Geliştirme',          6, 3, 0),
  ('SEC105', 'Doğal Dil İşleme',                   6, 3, 0),
  ('SEC106', 'Büyük Veri Analitiği',               6, 3, 0)
ON CONFLICT (kod) DO UPDATE
  SET ad = EXCLUDED.ad,
      akts = EXCLUDED.akts,
      teorik_saat = EXCLUDED.teorik_saat,
      uygulama_saat = EXCLUDED.uygulama_saat;

INSERT INTO mufredat_ders (mufredat_id, ders_id, donem_no, tur)
SELECT m.mufredat_id, d.ders_id, v.dn, v.tur
FROM mufredat m
CROSS JOIN (VALUES
  ('BIL101',1,'zorunlu'), ('MAT101',1,'zorunlu'), ('FIZ101',1,'zorunlu'), ('BIL103',1,'zorunlu'),
  ('BIL102',2,'zorunlu'), ('MAT102',2,'zorunlu'), ('MAT104',2,'zorunlu'),
  ('BIL201',3,'zorunlu'), ('BIL203',3,'zorunlu'), ('MAT201',3,'zorunlu'),
  ('BIL202',4,'zorunlu'), ('BIL204',4,'zorunlu'), ('BIL206',4,'zorunlu'),
  ('BIL301',5,'zorunlu'), ('BIL302',5,'zorunlu'), ('BIL304',6,'zorunlu'),
  ('SEC101',5,'secmeli'), ('SEC102',5,'secmeli'), ('SEC103',6,'secmeli'),
  ('SEC104',6,'secmeli'), ('SEC105',6,'secmeli'), ('SEC106',6,'secmeli')
) v(kod, dn, tur)
JOIN ders d ON d.kod = v.kod
ON CONFLICT (mufredat_id, ders_id) DO UPDATE
  SET donem_no = EXCLUDED.donem_no,
      tur = EXCLUDED.tur;

INSERT INTO onkosul (ders_id, onkosul_ders_id, min_harf)
SELECT a.ders_id, b.ders_id, v.min_harf
FROM (VALUES
  ('BIL102','BIL101','DD'),
  ('MAT102','MAT101','DD'),
  ('BIL201','BIL102','CC'),
  ('BIL202','BIL201','DD'),
  ('BIL204','BIL201','DD'),
  ('BIL206','BIL201','CC'),
  ('BIL301','BIL202','DD'),
  ('BIL302','BIL201','DD'),
  ('BIL304','BIL204','DD'),
  ('SEC103','BIL302','DD')
) v(ders, onk, min_harf)
JOIN ders a ON a.kod = v.ders
JOIN ders b ON b.kod = v.onk
ON CONFLICT (ders_id, onkosul_ders_id) DO NOTHING;

INSERT INTO gereksinim_grubu (mufredat_id, ad, tur, min_ders, min_akts, oncelik)
SELECT m.mufredat_id, 'Zorunlu Çekirdek', 'zorunlu', 7, 42, 10 FROM mufredat m
ON CONFLICT (mufredat_id, ad) DO NOTHING;

INSERT INTO gereksinim_grubu (mufredat_id, ad, tur, min_ders, min_akts, oncelik)
SELECT m.mufredat_id, 'Seçmeli Havuz', 'secmeli_havuz', 2, 12, 20 FROM mufredat m
ON CONFLICT (mufredat_id, ad) DO NOTHING;

INSERT INTO gereksinim_grubu_ders (grup_id, ders_id)
SELECT g.grup_id, md.ders_id
FROM gereksinim_grubu g
JOIN mufredat_ders md ON md.mufredat_id = g.mufredat_id
WHERE (g.tur = 'zorunlu' AND md.tur = 'zorunlu')
   OR (g.tur = 'secmeli_havuz' AND md.tur = 'secmeli')
ON CONFLICT (grup_id, ders_id) DO NOTHING;

-- 3) AKADEMISYEN VE PERSONEL HESAPLARI (Sifre: 123456)
UPDATE kisi SET ad = 'Ahmet',  soyad = 'Yılmaz',   kullanici_no = '10101', sifre = '123456' WHERE eposta = 'hoca1@ornek.edu';
UPDATE kisi SET ad = 'Zeynep', soyad = 'Kaya',     kullanici_no = '10102', sifre = '123456' WHERE eposta = 'hoca2@ornek.edu';
UPDATE kisi SET ad = 'Selin',  soyad = 'Arslan',   kullanici_no = '10001', sifre = '123456' WHERE eposta = 'sekreter@ornek.edu';
UPDATE kisi SET ad = 'Yavuz',  soyad = 'Yönetici', kullanici_no = '10000', sifre = '123456' WHERE eposta = 'yonetici@ornek.edu';

INSERT INTO kisi (ad, soyad, eposta, kullanici_no, sifre) VALUES
  ('Ahmet',  'Yılmaz',   'hoca1@ornek.edu',    '10101', '123456'),
  ('Zeynep', 'Kaya',     'hoca2@ornek.edu',    '10102', '123456'),
  ('Murat',  'Demir',    'hoca3@ornek.edu',    '10103', '123456'),
  ('Elif',   'Çelik',    'hoca4@ornek.edu',    '10201', '123456'),
  ('Selin',  'Arslan',   'sekreter@ornek.edu', '10001', '123456'),
  ('Yavuz',  'Yönetici', 'yonetici@ornek.edu', '10000', '123456')
ON CONFLICT (eposta) DO UPDATE
  SET ad = EXCLUDED.ad,
      soyad = EXCLUDED.soyad,
      kullanici_no = EXCLUDED.kullanici_no,
      sifre = EXCLUDED.sifre;

INSERT INTO ogretim_uyesi (kisi_id, bolum_id, unvan)
SELECT k.kisi_id,
       COALESCE((SELECT bolum_id FROM bolum WHERE ad = v.bolum LIMIT 1), (SELECT bolum_id FROM bolum LIMIT 1)),
       v.unvan
FROM (VALUES
  ('hoca1@ornek.edu', 'Bilgisayar Mühendisliği', 'Prof. Dr.'),
  ('hoca2@ornek.edu', 'Bilgisayar Mühendisliği', 'Doç. Dr.'),
  ('hoca3@ornek.edu', 'Bilgisayar Mühendisliği', 'Dr. Öğr. Üyesi'),
  ('hoca4@ornek.edu', 'Yazılım Mühendisliği',    'Prof. Dr.')
) v(eposta, bolum, unvan)
JOIN kisi k ON k.eposta = v.eposta
ON CONFLICT (kisi_id) DO UPDATE SET unvan = EXCLUDED.unvan;

INSERT INTO kisi_rol (kisi_id, rol)
SELECT kisi_id, 'ogretim_uyesi' FROM ogretim_uyesi
ON CONFLICT DO NOTHING;

INSERT INTO kisi_rol (kisi_id, rol)
SELECT kisi_id, 'sekreter' FROM kisi WHERE eposta = 'sekreter@ornek.edu'
ON CONFLICT DO NOTHING;

INSERT INTO kisi_rol (kisi_id, rol)
SELECT kisi_id, 'yonetici' FROM kisi WHERE eposta = 'yonetici@ornek.edu'
ON CONFLICT DO NOTHING;

-- 4) OGRENCILER (Toplam 20 ogrenci, 5 Haneli Numara: [YY][B][SS], Sifre: 123456)
UPDATE kisi SET ad = 'Ada',  soyad = 'Korkmaz', kullanici_no = '25204', sifre = '123456' WHERE eposta = 'ogr1@ornek.edu';
UPDATE kisi SET ad = 'Bora', soyad = 'Aksoy',   kullanici_no = '25102', sifre = '123456' WHERE eposta = 'ogr2@ornek.edu';
UPDATE kisi SET ad = 'Cem',  soyad = 'Güneş',   kullanici_no = '25103', sifre = '123456' WHERE eposta = 'ogr3@ornek.edu';

UPDATE ogrenci SET ogrenci_no = '25204', giris_yili = 2025 WHERE kisi_id = (SELECT kisi_id FROM kisi WHERE eposta = 'ogr1@ornek.edu');
UPDATE ogrenci SET ogrenci_no = '25102', giris_yili = 2025 WHERE kisi_id = (SELECT kisi_id FROM kisi WHERE eposta = 'ogr2@ornek.edu');
UPDATE ogrenci SET ogrenci_no = '25103', giris_yili = 2025 WHERE kisi_id = (SELECT kisi_id FROM kisi WHERE eposta = 'ogr3@ornek.edu');

INSERT INTO kisi (ad, soyad, eposta, kullanici_no, sifre) VALUES
  -- 2023 Girişliler (7 öğrenci)
  ('Ali',    'Veli',    '23101@ogrenci.edu.tr', '23101', '123456'),
  ('Ayşe',   'Demir',   '23102@ogrenci.edu.tr', '23102', '123456'),
  ('Mehmet', 'Kaya',    '23103@ogrenci.edu.tr', '23103', '123456'),
  ('Zeynep', 'Şahin',   '23204@ogrenci.edu.tr', '23204', '123456'),
  ('Burak',  'Çelik',   '23305@ogrenci.edu.tr', '23305', '123456'),
  ('Kaan',   'Öztürk',  '23206@ogrenci.edu.tr', '23206', '123456'),
  ('Sude',   'Karaca',  '23307@ogrenci.edu.tr', '23307', '123456'),
  -- 2024 Girişliler (7 öğrenci)
  ('Elif',   'Yıldız',  '24101@ogrenci.edu.tr', '24101', '123456'),
  ('Caner',  'Aydın',   '24102@ogrenci.edu.tr', '24102', '123456'),
  ('Selin',  'Koç',     '24103@ogrenci.edu.tr', '24103', '123456'),
  ('Emre',   'Özkan',   '24204@ogrenci.edu.tr', '24204', '123456'),
  ('Derya',  'Arslan',  '24305@ogrenci.edu.tr', '24305', '123456'),
  ('Kerem',  'Aktaş',   '24206@ogrenci.edu.tr', '24206', '123456'),
  ('Ebru',   'Yalçın',  '24307@ogrenci.edu.tr', '24307', '123456'),
  -- 2025 Girişliler (ek 3 öğrenci + mevcut 3 -> toplam 6 öğrenci)
  ('Deniz',  'Polat',   '25101@ogrenci.edu.tr', '25101', '123456'),
  ('Mert',   'Yavuz',   '25305@ogrenci.edu.tr', '25305', '123456'),
  ('Tolga',  'Doğan',   '25206@ogrenci.edu.tr', '25206', '123456')
ON CONFLICT (eposta) DO UPDATE
  SET ad = EXCLUDED.ad,
      soyad = EXCLUDED.soyad,
      kullanici_no = EXCLUDED.kullanici_no,
      sifre = EXCLUDED.sifre;

INSERT INTO ogrenci (kisi_id, ogrenci_no, program_id, mufredat_id, giris_yili)
SELECT k.kisi_id,
       v.ogr_no,
       p.program_id,
       m.mufredat_id,
       v.yil
FROM (VALUES
  ('23101@ogrenci.edu.tr', '23101', 2023, 'Bilgisayar Mühendisliği (Lisans)'),
  ('23102@ogrenci.edu.tr', '23102', 2023, 'Bilgisayar Mühendisliği (Lisans)'),
  ('23103@ogrenci.edu.tr', '23103', 2023, 'Bilgisayar Mühendisliği (Lisans)'),
  ('23204@ogrenci.edu.tr', '23204', 2023, 'Yazılım Mühendisliği (Lisans)'),
  ('23305@ogrenci.edu.tr', '23305', 2023, 'Yapay Zeka ve Veri Mühendisliği (Lisans)'),
  ('23206@ogrenci.edu.tr', '23206', 2023, 'Yazılım Mühendisliği (Lisans)'),
  ('23307@ogrenci.edu.tr', '23307', 2023, 'Yapay Zeka ve Veri Mühendisliği (Lisans)'),
  ('24101@ogrenci.edu.tr', '24101', 2024, 'Bilgisayar Mühendisliği (Lisans)'),
  ('24102@ogrenci.edu.tr', '24102', 2024, 'Bilgisayar Mühendisliği (Lisans)'),
  ('24103@ogrenci.edu.tr', '24103', 2024, 'Bilgisayar Mühendisliği (Lisans)'),
  ('24204@ogrenci.edu.tr', '24204', 2024, 'Yazılım Mühendisliği (Lisans)'),
  ('24305@ogrenci.edu.tr', '24305', 2024, 'Yapay Zeka ve Veri Mühendisliği (Lisans)'),
  ('24206@ogrenci.edu.tr', '24206', 2024, 'Yazılım Mühendisliği (Lisans)'),
  ('24307@ogrenci.edu.tr', '24307', 2024, 'Yapay Zeka ve Veri Mühendisliği (Lisans)'),
  ('25101@ogrenci.edu.tr', '25101', 2025, 'Bilgisayar Mühendisliği (Lisans)'),
  ('25305@ogrenci.edu.tr', '25305', 2025, 'Yapay Zeka ve Veri Mühendisliği (Lisans)'),
  ('25206@ogrenci.edu.tr', '25206', 2025, 'Yazılım Mühendisliği (Lisans)')
) v(eposta, ogr_no, yil, prog_ad)
JOIN kisi k ON k.eposta = v.eposta
JOIN program p ON p.ad = v.prog_ad
JOIN mufredat m ON m.program_id = p.program_id AND m.giris_yili = v.yil
ON CONFLICT (kisi_id) DO UPDATE
  SET ogrenci_no = EXCLUDED.ogrenci_no,
      program_id = EXCLUDED.program_id,
      mufredat_id = EXCLUDED.mufredat_id,
      giris_yili = EXCLUDED.giris_yili;

INSERT INTO kisi_rol (kisi_id, rol)
SELECT kisi_id, 'ogrenci' FROM ogrenci
ON CONFLICT DO NOTHING;

-- Danismanliklari 4 akademisyene (10101, 10102, 10103, 10201) esit olarak (her birine 5 ogrenci) dagit
DELETE FROM danismanlik
 WHERE ogrenci_id IN (
   SELECT kisi_id FROM ogrenci
    WHERE ogrenci_no IN (
      '23101','23102','23103','23204','23305','23206','23307',
      '24101','24102','24103','24204','24305','24206','24307',
      '25101','25102','25103','25204','25305','25206'
    )
 );

INSERT INTO danismanlik (ogrenci_id, danisman_id, gecerlilik)
SELECT o.kisi_id,
       CASE
         WHEN o.ogrenci_no IN ('23101', '24101', '25101', '25102', '25103')
           THEN (SELECT kisi_id FROM kisi WHERE kullanici_no = '10101')
         WHEN o.ogrenci_no IN ('23102', '23103', '24102', '24103', '25204')
           THEN (SELECT kisi_id FROM kisi WHERE kullanici_no = '10102')
         WHEN o.ogrenci_no IN ('23305', '23307', '24305', '24307', '25305')
           THEN (SELECT kisi_id FROM kisi WHERE kullanici_no = '10103')
         ELSE
           (SELECT kisi_id FROM kisi WHERE kullanici_no = '10201')
       END,
       daterange('2023-09-01', NULL, '[)')
FROM ogrenci o
WHERE NOT EXISTS (
  SELECT 1 FROM danismanlik d WHERE d.ogrenci_id = o.kisi_id AND upper_inf(d.gecerlilik)
);

-- 5) DONEMLER (2023 Guz -> 2026 Guz arasi tum donemler)
INSERT INTO donem (yil, tur, kayit_baslangic, kayit_bitis, ekle_birak_bitis, donem_sonu) VALUES
  (2023, 'guz',   '2023-09-11', '2023-09-15', '2023-09-29', '2024-01-19'),
  (2023, 'bahar', '2024-02-12', '2024-02-16', '2024-03-01', '2024-06-14'),
  (2024, 'guz',   '2024-09-09', '2024-09-13', '2024-09-27', '2025-01-17'),
  (2024, 'bahar', '2025-02-10', '2025-02-14', '2025-02-28', '2025-06-13'),
  (2025, 'guz',   '2025-09-08', '2025-09-12', '2025-09-26', '2026-01-23'),
  (2025, 'bahar', '2026-02-09', '2026-02-13', '2026-02-27', '2026-06-12')
ON CONFLICT (yil, tur) DO NOTHING;

-- Her gecmis ve aktif donemde tum dersler icin 1. subeyi ac ve 4 akademisyene (10101, 10102, 10103, 10201) dengeli dagit
INSERT INTO sube (ders_id, donem_id, sube_no, ogretim_uyesi_id)
SELECT d.ders_id,
       dn.donem_id,
       1,
       CASE (d.ders_id % 4)
         WHEN 0 THEN (SELECT kisi_id FROM kisi WHERE kullanici_no = '10101')
         WHEN 1 THEN (SELECT kisi_id FROM kisi WHERE kullanici_no = '10102')
         WHEN 2 THEN (SELECT kisi_id FROM kisi WHERE kullanici_no = '10103')
         ELSE        (SELECT kisi_id FROM kisi WHERE kullanici_no = '10201')
       END
FROM ders d
CROSS JOIN donem dn
ON CONFLICT (ders_id, donem_id, sube_no) DO UPDATE
  SET ogretim_uyesi_id = EXCLUDED.ogretim_uyesi_id;

-- Aktif donem (2026 Guz) ders saatleri
INSERT INTO sube_saat (sube_id, gun, ders_saati)
SELECT s.sube_id, v.gun, v.saat
FROM (VALUES
  ('FIZ101', 1, 3, 5), ('FIZ101', 1, 3, 6),
  ('BIL103', 1, 4, 5), ('BIL103', 1, 4, 6),
  ('MAT104', 1, 5, 3), ('MAT104', 1, 5, 4),
  ('BIL203', 1, 2, 7), ('BIL203', 1, 2, 8),
  ('MAT201', 1, 4, 7), ('MAT201', 1, 4, 8),
  ('BIL204', 1, 5, 7), ('BIL204', 1, 5, 8),
  ('BIL206', 1, 1, 5), ('BIL206', 1, 1, 6),
  ('BIL302', 1, 3, 7), ('BIL302', 1, 3, 8),
  ('BIL304', 1, 2, 4)
) v(kod, no, gun, saat)
JOIN ders d   ON d.kod = v.kod
JOIN donem dn ON dn.yil = 2026 AND dn.tur = 'guz'
JOIN sube s   ON s.ders_id = d.ders_id AND s.donem_id = dn.donem_id AND s.sube_no = v.no
ON CONFLICT DO NOTHING;

-- Tum subeler icin Vize (%40) ve Final (%60) degerlendirme bilesenlerini olustur
INSERT INTO degerlendirme_bileseni (sube_id, ad, agirlik)
SELECT s.sube_id, v.ad, v.agirlik
FROM sube s
CROSS JOIN (VALUES ('Vize', 40.00), ('Final', 60.00)) AS v(ad, agirlik)
ON CONFLICT (sube_id, ad) DO NOTHING;

-- 6) OGRENCILERIN OKUDUGU TUM DONEMLERIN TRANSKRIPT KAYITLARI
-- Her ogrenci giris_yili'ndan 2025 Bahar'a kadar olan her donemde o yariyilin derslerini almis olur:
--   yariyil_no = (dn.yil - o.giris_yili) * 2 + (CASE dn.tur WHEN 'guz' THEN 1 ELSE 2 END)
-- Boylece:
--   2023 girisliler -> 2023 Guz (1), 2023 Bahar (2), 2024 Guz (3), 2024 Bahar (4), 2025 Guz (5), 2025 Bahar (6) [6 donem!]
--   2024 girisliler -> 2024 Guz (1), 2024 Bahar (2), 2025 Guz (3), 2025 Bahar (4) [4 donem!]
--   2025 girisliler -> 2025 Guz (1), 2025 Bahar (2) [2 donem!]

-- Varsa ayni ogrenci ve ayni ders icin farkli donemlerde olusmus mukerrer kayitlari temizle (en eski kaydi koru)
DO $$
BEGIN
  CREATE TEMP TABLE _mukerrer_kayit ON COMMIT DROP AS
  SELECT k.kayit_id
  FROM kayit k
  WHERE EXISTS (
    SELECT 1 FROM kayit k2
     WHERE k2.ogrenci_id = k.ogrenci_id
       AND k2.ders_id = k.ders_id
       AND k2.kayit_id < k.kayit_id
  );

  DELETE FROM ogrenci_slot WHERE kayit_id IN (SELECT kayit_id FROM _mukerrer_kayit);
  DELETE FROM yoklama      WHERE kayit_id IN (SELECT kayit_id FROM _mukerrer_kayit);
  DELETE FROM not_kaydi    WHERE kayit_id IN (SELECT kayit_id FROM _mukerrer_kayit);
  DELETE FROM kayit_sonuc  WHERE kayit_id IN (SELECT kayit_id FROM _mukerrer_kayit);
  DELETE FROM kayit_onay   WHERE kayit_id IN (SELECT kayit_id FROM _mukerrer_kayit);
  DELETE FROM kayit        WHERE kayit_id IN (SELECT kayit_id FROM _mukerrer_kayit);
END $$;

-- Gecmis donem kayitlarini temiz bir sekilde tamamla (25102 ve 25103'un ozel test notlarini koruyarak)
INSERT INTO kayit (ogrenci_id, sube_id, ders_id, donem_id, durum)
SELECT o.kisi_id, s.sube_id, d.ders_id, dn.donem_id, 'onayli'
FROM ogrenci o
JOIN donem dn ON dn.yil >= o.giris_yili AND dn.yil <= 2025 AND dn.tur IN ('guz', 'bahar')
JOIN mufredat_ders md ON md.mufredat_id = o.mufredat_id
                     AND md.donem_no = ((dn.yil - o.giris_yili) * 2 + CASE dn.tur WHEN 'guz' THEN 1 ELSE 2 END)
JOIN ders d ON d.ders_id = md.ders_id
JOIN sube s ON s.ders_id = d.ders_id AND s.donem_id = dn.donem_id AND s.sube_no = 1
WHERE o.ogrenci_no NOT IN ('25102', '25103', '25204')
  AND (md.tur = 'zorunlu' OR d.kod IN ('SEC101', 'SEC102', 'SEC103'))
  AND NOT EXISTS (
    SELECT 1 FROM kayit k
     WHERE k.ogrenci_id = o.kisi_id AND k.ders_id = d.ders_id
  );

-- Gecmis donem sonuclarini ogrenci profiline gore uret
-- Dusuk notlu profiller: 23103 (Mehmet Kaya), 24103 (Selin Koc), 24206 (Kerem Aktas), 25206 (Tolga Dogan) -> dusuk notlar (DD, DC, FD, FF)
-- Basarili profiller: 23101 (Ali Veli), 23307 (Sude Karaca), 24101 (Elif Yildiz), 24305 (Derya Arslan) -> yuksek notlar (AA, BA, BB)
-- Diger ogrenciler -> dengeli notlar (BB, CB, CC, BA)
INSERT INTO kayit_sonuc (kayit_id, ortalama_puan, harf, durum)
SELECT k.kayit_id,
       hesap.puan,
       hesap.harf,
       CASE WHEN hesap.harf IN ('FD', 'FF') THEN 'kaldi' ELSE 'gecti' END
FROM kayit k
JOIN ogrenci o ON o.kisi_id = k.ogrenci_id
JOIN donem dn  ON dn.donem_id = k.donem_id
JOIN ders d    ON d.ders_id = k.ders_id
CROSS JOIN LATERAL (
  SELECT
    CASE
      WHEN o.ogrenci_no IN ('23103', '24103', '24206', '25206') THEN
        CASE ((k.kayit_id + d.ders_id) % 5)
          WHEN 0 THEN 35.0
          WHEN 1 THEN 54.0
          WHEN 2 THEN 62.0
          WHEN 3 THEN 42.0
          ELSE        71.0
        END
      WHEN o.ogrenci_no IN ('23101', '23307', '24101', '24305') THEN
        CASE ((k.kayit_id + d.ders_id) % 4)
          WHEN 0 THEN 93.0
          WHEN 1 THEN 87.0
          WHEN 2 THEN 82.0
          ELSE        91.0
        END
      ELSE
        CASE ((k.kayit_id + d.ders_id) % 5)
          WHEN 0 THEN 86.0
          WHEN 1 THEN 77.0
          WHEN 2 THEN 72.0
          WHEN 3 THEN 81.0
          ELSE        66.0
        END
    END AS puan,
    CASE
      WHEN o.ogrenci_no IN ('23103', '24103', '24206', '25206') THEN
        CASE ((k.kayit_id + d.ders_id) % 5)
          WHEN 0 THEN 'FF'
          WHEN 1 THEN 'DD'
          WHEN 2 THEN 'DC'
          WHEN 3 THEN 'FD'
          ELSE        'CC'
        END
      WHEN o.ogrenci_no IN ('23101', '23307', '24101', '24305') THEN
        CASE ((k.kayit_id + d.ders_id) % 4)
          WHEN 0 THEN 'AA'
          WHEN 1 THEN 'BA'
          WHEN 2 THEN 'BB'
          ELSE        'AA'
        END
      ELSE
        CASE ((k.kayit_id + d.ders_id) % 5)
          WHEN 0 THEN 'BA'
          WHEN 1 THEN 'CB'
          WHEN 2 THEN 'CC'
          WHEN 3 THEN 'BB'
          ELSE        'DC'
        END
    END AS harf
) hesap
WHERE dn.yil <= 2025
  AND NOT EXISTS (SELECT 1 FROM kayit_sonuc ks WHERE ks.kayit_id = k.kayit_id);

-- Gecmis donemlerdeki tum kayitlar icin Vize ve Final not_kaydi satirlarini da doldur (Not Bilgileri ekrani icin)
INSERT INTO not_kaydi (kayit_id, bilesen_id, sube_id, puan, ilan_edildi)
SELECT k.kayit_id,
       db.bilesen_id,
       k.sube_id,
       CASE WHEN db.ad = 'Vize'
            THEN GREATEST(10, LEAST(100, ks.ortalama_puan - 3))
            ELSE GREATEST(10, LEAST(100, ks.ortalama_puan + 2))
       END,
       true
FROM kayit k
JOIN kayit_sonuc ks ON ks.kayit_id = k.kayit_id
JOIN degerlendirme_bileseni db ON db.sube_id = k.sube_id
ON CONFLICT (kayit_id, bilesen_id) DO NOTHING;

-- 7) AKTIF DONEM (2026 GUZ) KAYITLARI (4 Akademisyenin Tum Subeleri ve Danisman Onay Kuyrugu Icin)
INSERT INTO kayit (ogrenci_id, sube_id, ders_id, donem_id, durum)
SELECT o.kisi_id, s.sube_id, d.ders_id, dn.donem_id, v.durum
FROM (VALUES
  -- 10101 Danisanlari
  ('23101', 'SEC104', 'onayli'),
  ('23101', 'SEC105', 'onay_bekliyor'),
  ('24101', 'BIL301', 'onayli'),
  ('24101', 'BIL302', 'onay_bekliyor'),
  ('25101', 'BIL201', 'onayli'),
  ('25101', 'BIL203', 'onay_bekliyor'),
  ('25102', 'FIZ101', 'onayli'),
  ('25103', 'BIL201', 'onayli'),
  -- 10102 Danisanlari
  ('23102', 'SEC104', 'onayli'),
  ('23102', 'SEC105', 'onay_bekliyor'),
  ('23103', 'SEC105', 'onay_bekliyor'),
  ('24102', 'BIL301', 'onayli'),
  ('24102', 'SEC101', 'onay_bekliyor'),
  ('24103', 'BIL301', 'onayli'),
  ('24103', 'BIL302', 'onay_bekliyor'),
  ('25204', 'BIL103', 'onayli'),
  -- 10103 Danisanlari
  ('23305', 'SEC104', 'onayli'),
  ('23305', 'SEC106', 'onay_bekliyor'),
  ('23307', 'SEC105', 'onayli'),
  ('23307', 'SEC106', 'onay_bekliyor'),
  ('24305', 'BIL301', 'onayli'),
  ('24305', 'BIL302', 'onay_bekliyor'),
  ('24307', 'BIL301', 'onayli'),
  ('25305', 'BIL201', 'onayli'),
  ('25305', 'MAT201', 'onay_bekliyor'),
  -- 10201 Danisanlari
  ('23204', 'SEC104', 'onayli'),
  ('23204', 'SEC105', 'onay_bekliyor'),
  ('23206', 'SEC104', 'onayli'),
  ('23206', 'SEC106', 'onay_bekliyor'),
  ('24204', 'BIL301', 'onayli'),
  ('24204', 'SEC102', 'onay_bekliyor'),
  ('24206', 'BIL301', 'onayli'),
  ('24206', 'SEC102', 'onay_bekliyor'),
  ('25206', 'BIL203', 'onayli'),
  ('25206', 'MAT201', 'onay_bekliyor')
) v(ogr_no, kod, durum)
JOIN ogrenci o ON o.ogrenci_no = v.ogr_no
JOIN ders d    ON d.kod = v.kod
JOIN donem dn  ON dn.yil = 2026 AND dn.tur = 'guz'
JOIN sube s    ON s.ders_id = d.ders_id AND s.donem_id = dn.donem_id AND s.sube_no = 1
WHERE NOT EXISTS (
  SELECT 1 FROM kayit k WHERE k.ogrenci_id = o.kisi_id AND k.ders_id = d.ders_id
);

-- Yoklama kayitlari (Katilim % ozelliginin her ogrenci icin gercekci dagilmasi icin)
INSERT INTO yoklama (kayit_id, tarih, katildi)
SELECT k.kayit_id,
       (DATE '2025-10-01' + (gs.hafta * 7))::date,
       CASE
         WHEN o.ogrenci_no IN ('23103', '24103', '24206', '25206', '25102') THEN (gs.hafta <= 3)
         WHEN o.ogrenci_no IN ('23101', '23307', '24101', '24305', '25103') THEN (gs.hafta <= 6)
         ELSE (gs.hafta <= 5)
       END
FROM kayit k
JOIN ogrenci o ON o.kisi_id = k.ogrenci_id
CROSS JOIN generate_series(1, 6) AS gs(hafta)
WHERE k.durum = 'onayli'
ON CONFLICT (kayit_id, tarih) DO NOTHING;

-- Aktif donem onayli kayitlar icin ogrenci_slot satirlarini senkronize et
INSERT INTO ogrenci_slot (ogrenci_id, donem_id, gun, ders_saati, kayit_id)
SELECT k.ogrenci_id, k.donem_id, ss.gun, ss.ders_saati, k.kayit_id
FROM kayit k
JOIN donem dn ON dn.donem_id = k.donem_id AND dn.yil = 2026 AND dn.tur = 'guz'
JOIN sube_saat ss ON ss.sube_id = k.sube_id
WHERE k.durum IN ('sepet', 'onay_bekliyor', 'onayli')
ON CONFLICT DO NOTHING;

-- 8) DANISMAN ATAMA FONKSIYONU DUZELTMESI
-- Sekreter ekranindan ayni gun icinde tekrar tekrar danisman degistirildiginde
-- EXCLUDE kisitini koruyarak mevcut aktif danismanligi kapatir/gunceller ve yeni danismani bugun aktif yapar.
CREATE OR REPLACE FUNCTION fn_danisman_ata(p_ogrenci int, p_danisman int, p_baslangic date DEFAULT current_date)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE
  v_kul int := fn_oturum_kisi_id();
  v_etkin_bas date := LEAST(COALESCE(p_baslangic, current_date), current_date);
  r record;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM kisi_rol WHERE kisi_id = v_kul AND rol IN ('sekreter','yonetici')) THEN
    RAISE EXCEPTION 'YETKISIZ: yalnizca sekreter veya yonetici danisman atayabilir';
  END IF;

  -- Bitis tarihi v_etkin_bas'tan sonra olan veya acik uclu olan mevcut kayitlari duzenle
  FOR r IN
    SELECT danismanlik_id, lower(gecerlilik) AS bas
      FROM danismanlik
     WHERE ogrenci_id = p_ogrenci
       AND (upper_inf(gecerlilik) OR upper(gecerlilik) > v_etkin_bas)
  LOOP
    IF r.bas >= v_etkin_bas THEN
      DELETE FROM danismanlik WHERE danismanlik_id = r.danismanlik_id;
    ELSE
      UPDATE danismanlik
         SET gecerlilik = daterange(r.bas, v_etkin_bas, '[)')
       WHERE danismanlik_id = r.danismanlik_id;
    END IF;
  END LOOP;

  INSERT INTO danismanlik (ogrenci_id, danisman_id, gecerlilik)
  VALUES (p_ogrenci, p_danisman, daterange(v_etkin_bas, NULL, '[)'));
END $$;

GRANT EXECUTE ON FUNCTION fn_danisman_ata(int, int, date) TO rol_sekreter, rol_yonetici;

-- 9) SIFRE OZETLEME (pgcrypto / bcrypt cost 10), KOLON YETKISI VE GIRIS FONKSIYONU
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- Duz metin veya dusuk maliyetli (< 10) sifreleri bcrypt cost 10 ile ozetle
UPDATE kisi
   SET sifre = crypt(
     CASE WHEN sifre LIKE '$2%' THEN '123456' ELSE sifre END,
     gen_salt('bf', 10)
   )
 WHERE sifre NOT LIKE '$2a$10$%'
   AND sifre NOT LIKE '$2b$10$%';

ALTER TABLE kisi
  ALTER COLUMN sifre SET DEFAULT crypt('123456', gen_salt('bf', 10));

-- Uygulama rolleri kisi.sifre sutununu dogrudan okuyamaz (yalnizca SECURITY DEFINER giris fonksiyonu okur)
REVOKE SELECT ON TABLE kisi FROM rol_ogrenci, rol_danisman, rol_ogretim_uyesi, rol_sekreter, rol_yonetici;
GRANT SELECT (kisi_id, ad, soyad, eposta, kullanici_no) ON TABLE kisi
  TO rol_ogrenci, rol_danisman, rol_ogretim_uyesi, rol_sekreter, rol_yonetici;

-- Giris listesi gorunumu sifre sutununu disariya acmaz
DROP VIEW IF EXISTS v_demo_kullanicilar;
CREATE VIEW v_demo_kullanicilar AS
SELECT k.kisi_id,
       k.ad || ' ' || k.soyad AS ad_soyad,
       array_remove(array_agg(DISTINCT r.rol ORDER BY r.rol), NULL) AS roller,
       COALESCE(o.ogrenci_no, k.kullanici_no) AS kullanici_no,
       CASE WHEN o.kisi_id IS NOT NULL THEN 'ogrenci' ELSE 'akademisyen' END AS giris_turu,
       p.ad AS program_ad,
       o.giris_yili
  FROM kisi k
  LEFT JOIN ogrenci o ON o.kisi_id = k.kisi_id
  LEFT JOIN program p ON p.program_id = o.program_id
  LEFT JOIN (
    SELECT kisi_id, 'rol_' || rol AS rol FROM kisi_rol
    UNION
    SELECT danisman_id AS kisi_id, 'rol_danisman' AS rol
      FROM danismanlik WHERE gecerlilik @> current_date
  ) r ON r.kisi_id = k.kisi_id
 GROUP BY k.kisi_id, k.ad, k.soyad, o.ogrenci_no, k.kullanici_no, o.kisi_id, p.ad, o.giris_yili
 ORDER BY giris_turu DESC, COALESCE(o.ogrenci_no, k.kullanici_no);

GRANT SELECT ON v_demo_kullanicilar TO obs_login, rol_ogrenci, rol_danisman, rol_ogretim_uyesi, rol_sekreter, rol_yonetici;

CREATE OR REPLACE FUNCTION fn_kimlik_dogrula(
  p_giris_turu text,
  p_kullanici_no text,
  p_sifre text
)
RETURNS TABLE (
  kisi_id int,
  ad_soyad text,
  roller text[],
  kullanici_no varchar,
  giris_turu text,
  program_ad text,
  giris_yili smallint
)
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = public AS $$
#variable_conflict use_column
DECLARE
  v_no text := btrim(coalesce(p_kullanici_no, ''));
  v_sifre text := btrim(coalesce(p_sifre, ''));
  v_kisi record;
BEGIN
  IF v_no = '' OR v_sifre = '' THEN
    RAISE EXCEPTION 'KIMLIK_HATASI: kullanici numarasi ve sifre bos birakilamaz';
  END IF;

  SELECT v.*, k.sifre AS sifre_hash
    INTO v_kisi
    FROM v_demo_kullanicilar v
    JOIN kisi k ON k.kisi_id = v.kisi_id
   WHERE v.kullanici_no = v_no
   LIMIT 1;

  IF NOT FOUND THEN
    PERFORM crypt(v_sifre, gen_salt('bf', 10));
    RAISE EXCEPTION 'KIMLIK_HATASI: kullanici numarasi veya sifre hatali';
  END IF;

  IF v_kisi.sifre_hash IS NULL OR v_kisi.sifre_hash <> crypt(v_sifre, v_kisi.sifre_hash) THEN
    RAISE EXCEPTION 'KIMLIK_HATASI: kullanici numarasi veya sifre hatali';
  END IF;

  IF p_giris_turu IS NOT NULL AND v_kisi.giris_turu <> p_giris_turu THEN
    IF p_giris_turu = 'ogrenci' THEN
      RAISE EXCEPTION 'TUR_UYUSMAZLIGI: % bir akademisyen/personel numarasidir', v_no;
    ELSE
      RAISE EXCEPTION 'TUR_UYUSMAZLIGI: % bir ogrenci numarasidir', v_no;
    END IF;
  END IF;

  RETURN QUERY
  SELECT v_kisi.kisi_id,
         v_kisi.ad_soyad,
         v_kisi.roller,
         v_kisi.kullanici_no,
         v_kisi.giris_turu,
         v_kisi.program_ad,
         v_kisi.giris_yili;
END $$;

REVOKE ALL ON FUNCTION fn_kimlik_dogrula(text, text, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION fn_kimlik_dogrula(text, text, text)
  TO obs_login, rol_ogrenci, rol_danisman, rol_ogretim_uyesi, rol_sekreter, rol_yonetici;

SET LOCAL session_replication_role = origin;
COMMIT;
