-- =====================================================================
-- tests/_test_ortami_hazirla.sql
-- Aktif hareket (BEGIN ... ROLLBACK) icinde test verisini 003_ornek_veri.sql
-- temel durumuna sifirlar. Hem 001..004 (cekirdek) hem de 001..009 (tam)
-- kurulumlarda tum testlerin %100 deterministik gecmesini saglar.
-- =====================================================================
SET LOCAL session_replication_role = replica;

DELETE FROM ogrenci_slot;
DELETE FROM yoklama;
DELETE FROM not_kaydi;
DELETE FROM kayit_sonuc;
DELETE FROM kayit_onay;
DELETE FROM kayit;
DELETE FROM degerlendirme_bileseni;
DELETE FROM sube_saat;
DELETE FROM sube;
DELETE FROM danismanlik;
DELETE FROM gereksinim_grubu_ders;
DELETE FROM gereksinim_grubu;
DELETE FROM onkosul;
DELETE FROM mufredat_ders;
DELETE FROM ders WHERE kod NOT IN (
  'BIL101','MAT101','BIL102','MAT102','BIL201','BIL202','BIL301',
  'SEC101','SEC102','SEC103','SEC104','SEC105','SEC106'
);

UPDATE parametre SET deger = '30'   WHERE anahtar = 'akts_limit_varsayilan';
UPDATE parametre SET deger = '45'   WHERE anahtar = 'akts_limit_orta';
UPDATE parametre SET deger = '50'   WHERE anahtar = 'akts_limit_yuksek';
UPDATE parametre SET deger = '2.00' WHERE anahtar = 'mezuniyet_min_gno';
UPDATE parametre SET deger = '240'  WHERE anahtar = 'mezuniyet_toplam_akts';
UPDATE parametre SET deger = 'son'  WHERE anahtar = 'tekrar_ders_kurali';
UPDATE parametre SET deger = 'acik' WHERE anahtar = 'akts_kilidi';

UPDATE akts_limit_kural SET max_akts = 30 WHERE min_gno = 0.00;
UPDATE akts_limit_kural SET max_akts = 45 WHERE min_gno = 2.50;
UPDATE akts_limit_kural SET max_akts = 50 WHERE min_gno = 3.00;

UPDATE program SET toplam_akts = 240, min_gno = 2.00;

-- Yalnizca 3 temel test ogrencisini (ogr1, ogr2, ogr3) aktif tut
DELETE FROM ogrenci
 WHERE kisi_id NOT IN (
   SELECT kisi_id FROM kisi WHERE eposta IN ('ogr1@ornek.edu', 'ogr2@ornek.edu', 'ogr3@ornek.edu')
 );

UPDATE ogrenci
   SET ogrenci_no = '2026001',
       giris_yili = 2026,
       program_id = (SELECT program_id FROM program ORDER BY program_id LIMIT 1),
       mufredat_id = (
         SELECT mufredat_id FROM mufredat
          WHERE program_id = (SELECT program_id FROM program ORDER BY program_id LIMIT 1)
            AND giris_yili = 2026
          LIMIT 1
       )
 WHERE kisi_id = (SELECT kisi_id FROM kisi WHERE eposta = 'ogr1@ornek.edu');

UPDATE ogrenci
   SET ogrenci_no = '2025001',
       giris_yili = 2025,
       program_id = (SELECT program_id FROM program ORDER BY program_id LIMIT 1),
       mufredat_id = (
         SELECT mufredat_id FROM mufredat
          WHERE program_id = (SELECT program_id FROM program ORDER BY program_id LIMIT 1)
            AND giris_yili = 2025
          LIMIT 1
       )
 WHERE kisi_id = (SELECT kisi_id FROM kisi WHERE eposta = 'ogr2@ornek.edu');

UPDATE ogrenci
   SET ogrenci_no = '2025002',
       giris_yili = 2025,
       program_id = (SELECT program_id FROM program ORDER BY program_id LIMIT 1),
       mufredat_id = (
         SELECT mufredat_id FROM mufredat
          WHERE program_id = (SELECT program_id FROM program ORDER BY program_id LIMIT 1)
            AND giris_yili = 2025
          LIMIT 1
       )
 WHERE kisi_id = (SELECT kisi_id FROM kisi WHERE eposta = 'ogr3@ornek.edu');

INSERT INTO mufredat_ders (mufredat_id, ders_id, donem_no, tur)
SELECT m.mufredat_id, d.ders_id, v.dn, v.tur
FROM mufredat m
CROSS JOIN (VALUES
  ('BIL101',1,'zorunlu'), ('MAT101',1,'zorunlu'), ('BIL102',2,'zorunlu'),
  ('MAT102',2,'zorunlu'), ('BIL201',3,'zorunlu'), ('BIL202',4,'zorunlu'),
  ('BIL301',5,'zorunlu'),
  ('SEC101',3,'secmeli'), ('SEC102',3,'secmeli'), ('SEC103',3,'secmeli'),
  ('SEC104',3,'secmeli'), ('SEC105',3,'secmeli'), ('SEC106',3,'secmeli')
) v(kod, dn, tur)
JOIN ders d ON d.kod = v.kod;

INSERT INTO onkosul (ders_id, onkosul_ders_id, min_harf)
SELECT a.ders_id, b.ders_id, v.min_harf
FROM (VALUES
  ('BIL102','BIL101','DD'), ('MAT102','MAT101','DD'), ('BIL201','BIL102','CC'),
  ('BIL202','BIL201','DD'), ('BIL301','BIL201','DD')
) v(ders, onk, min_harf)
JOIN ders a ON a.kod = v.ders
JOIN ders b ON b.kod = v.onk;

INSERT INTO gereksinim_grubu (mufredat_id, ad, tur, min_ders, min_akts, oncelik)
SELECT mufredat_id, 'Zorunlu Çekirdek', 'zorunlu', 7, 42, 10 FROM mufredat
UNION ALL
SELECT mufredat_id, 'Seçmeli Havuz', 'secmeli_havuz', 2, 12, 20 FROM mufredat;

INSERT INTO gereksinim_grubu_ders (grup_id, ders_id)
SELECT g.grup_id, md.ders_id
FROM gereksinim_grubu g
JOIN mufredat_ders md ON md.mufredat_id = g.mufredat_id
WHERE (g.tur = 'zorunlu' AND md.tur = 'zorunlu')
   OR (g.tur = 'secmeli_havuz' AND md.tur = 'secmeli');

INSERT INTO danismanlik (ogrenci_id, danisman_id, gecerlilik)
SELECT o.kisi_id, (SELECT kisi_id FROM kisi WHERE eposta = 'hoca1@ornek.edu'), daterange('2025-09-01', NULL)
FROM ogrenci o;

INSERT INTO sube (ders_id, donem_id, sube_no, ogretim_uyesi_id)
SELECT d.ders_id, dn.donem_id, v.no, (SELECT kisi_id FROM kisi WHERE eposta = v.hoca)
FROM (VALUES
  ('BIL101',2025,'guz',  1,'hoca1@ornek.edu'), ('MAT101',2025,'guz',  1,'hoca2@ornek.edu'),
  ('BIL102',2025,'bahar',1,'hoca1@ornek.edu'), ('MAT102',2025,'bahar',1,'hoca2@ornek.edu'),
  ('BIL101',2026,'guz',  1,'hoca1@ornek.edu'), ('MAT101',2026,'guz',  1,'hoca2@ornek.edu'),
  ('BIL201',2026,'guz',  1,'hoca1@ornek.edu'), ('BIL201',2026,'guz',  2,'hoca2@ornek.edu'),
  ('BIL202',2026,'guz',  1,'hoca1@ornek.edu'), ('BIL301',2026,'guz',  1,'hoca2@ornek.edu'),
  ('MAT102',2026,'guz',  1,'hoca2@ornek.edu'),
  ('SEC101',2026,'guz',  1,'hoca1@ornek.edu'), ('SEC102',2026,'guz',  1,'hoca1@ornek.edu'),
  ('SEC103',2026,'guz',  1,'hoca2@ornek.edu'), ('SEC104',2026,'guz',  1,'hoca1@ornek.edu'),
  ('SEC105',2026,'guz',  1,'hoca2@ornek.edu'), ('SEC106',2026,'guz',  1,'hoca1@ornek.edu')
) v(kod, yil, tur, no, hoca)
JOIN ders d   ON d.kod = v.kod
JOIN donem dn ON dn.yil = v.yil AND dn.tur = v.tur;

INSERT INTO sube_saat (sube_id, gun, ders_saati)
SELECT s.sube_id, v.gun, v.saat
FROM (VALUES
  ('BIL101',1,5,1), ('BIL101',1,5,2), ('BIL101',1,5,3),
  ('MAT101',1,5,4), ('MAT101',1,5,5), ('MAT101',1,5,6),
  ('BIL201',1,1,1), ('BIL201',1,1,2),
  ('BIL201',2,2,5), ('BIL201',2,2,6),
  ('BIL202',1,1,3), ('BIL202',1,1,4),
  ('BIL301',1,3,1), ('BIL301',1,3,2),
  ('MAT102',1,2,1), ('MAT102',1,2,2),
  ('SEC101',1,1,2),
  ('SEC102',1,2,3), ('SEC103',1,3,3), ('SEC104',1,4,1), ('SEC105',1,4,2), ('SEC106',1,4,3)
) v(kod, no, gun, saat)
JOIN ders d   ON d.kod = v.kod
JOIN donem dn ON dn.yil = 2026 AND dn.tur = 'guz'
JOIN sube s   ON s.ders_id = d.ders_id AND s.donem_id = dn.donem_id AND s.sube_no = v.no;

INSERT INTO kayit (ogrenci_id, sube_id, ders_id, donem_id, durum)
SELECT o.kisi_id, s.sube_id, s.ders_id, s.donem_id, 'onayli'
FROM (VALUES
  ('2025001','BIL101',2025,'guz'),  ('2025001','MAT101',2025,'guz'),  ('2025001','BIL102',2025,'bahar'),
  ('2025002','BIL101',2025,'guz'),  ('2025002','MAT101',2025,'guz'),
  ('2025002','BIL102',2025,'bahar'),('2025002','MAT102',2025,'bahar')
) v(no, kod, yil, tur)
JOIN ogrenci o ON o.ogrenci_no = v.no
JOIN ders d    ON d.kod = v.kod
JOIN donem dn  ON dn.yil = v.yil AND dn.tur = v.tur
JOIN sube s    ON s.ders_id = d.ders_id AND s.donem_id = dn.donem_id AND s.sube_no = 1;

INSERT INTO kayit_sonuc (kayit_id, ortalama_puan, harf, durum)
SELECT k.kayit_id, v.puan, v.harf, CASE WHEN h.gecer_mi THEN 'gecti' ELSE 'kaldi' END
FROM (VALUES
  ('2025001','BIL101',92,'AA'), ('2025001','MAT101',25,'FF'), ('2025001','BIL102',82,'BB'),
  ('2025002','BIL101',95,'AA'), ('2025002','MAT101',91,'AA'),
  ('2025002','BIL102',93,'AA'), ('2025002','MAT102',90,'AA')
) v(no, kod, puan, harf)
JOIN ogrenci o ON o.ogrenci_no = v.no
JOIN ders d    ON d.kod = v.kod
JOIN kayit k   ON k.ogrenci_id = o.kisi_id AND k.ders_id = d.ders_id
JOIN harf_notu_aralik h ON h.harf = v.harf;

SET LOCAL session_replication_role = origin;
