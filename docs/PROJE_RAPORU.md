# Öğrenci Bilgi Sistemi (OBS) — Proje Raporu

## 1. Giriş ve Amaç

Bu projede bir üniversitenin temel akademik süreçlerini (ders kaydı, danışman onayı, not girişi, transkript üretimi ve mezuniyet takibi) yöneten masaüstü tabanlı bir Öğrenci Bilgi Sistemi (OBS) geliştirilmiştir. Projenin temel tasarım kararı, iş kurallarını arayüz kodunda değil doğrudan **PostgreSQL** içinde (kısıtlar, tetikleyiciler, fonksiyonlar ve satır düzeyi güvenlik politikalarıyla) çalıştırmaktır. Böylece veritabanına hangi istemciyle bağlanılırsa bağlanılsın veri bütünlüğü korunur.

## 2. Kapsam

**Sistemde yer alan özellikler:**
- `pgcrypto` (`bcrypt`) ile şifre doğrulama (`fn_kimlik_dogrula`) ve 5 farklı rol (`rol_ogrenci`, `rol_danisman`, `rol_ogretim_uyesi`, `rol_sekreter`, `rol_yonetici`)
- Önkoşul kontrolü, haftalık programda saat çakışması engeli, GNO'ya göre değişen AKTS üst sınırı ve sepetten ders kesinleştirme
- Danışman onay/ret akışı (`fn_danisman_karar_ben`)
- Şube değerlendirme bileşenleri (toplam ağırlık = 100), not girişi, ilan, gerekçeli düzeltme (`fn_not_duzelt`) ve silinen notu denetim logundan geri alma (`fn_not_geri_al`)
- Mezuniyet gereksinim grubu denetimi, farklı müfredata göre What-If analizi (`fn_mezuniyet_denetim`) ve kalan zorunlu dersler için dönem planı (`fn_ders_plani`)
- Danışman ekranında erken uyarı amaçlı açıklanabilir lojistik regresyon risk skoru ve öğrenci için ders programı önerisi

**Kapsam dışı bırakılanlar:** Ders kontenjanı/yedek liste, harç ödemeleri, staj/yurt işlemleri ve dış bulut LLM servisleri.

## 3. Veritabanı Şeması ve ER Diyagramı

Veritabanı 31 ilişkisel tablodan oluşmaktadır. `kisi` tablosu ortak kimlik bilgilerini tutarken, `ogrenci` ve `ogretim_uyesi` tabloları aynı `kisi_id` birincil anahtarını paylaşan alt tablolar olarak tasarlanmıştır.

```mermaid
erDiagram
  BOLUM ||--o{ PROGRAM : icerir
  PROGRAM ||--o{ MUFREDAT : sahiptir
  MUFREDAT ||--o{ MUFREDAT_DERS : listeler
  DERS ||--o{ MUFREDAT_DERS : yer_alir
  DERS ||--o{ ONKOSUL : gerektirir
  DERS ||--o{ ONKOSUL : onkosuldur
  MUFREDAT ||--o{ GEREKSINIM_GRUBU : tanimlar
  GEREKSINIM_GRUBU ||--o{ GEREKSINIM_GRUBU_DERS : kapsar
  DERS ||--o{ GEREKSINIM_GRUBU_DERS : sayilir
  KISI ||--o| OGRENCI : alt_tur
  KISI ||--o| OGRETIM_UYESI : alt_tur
  KISI ||--o{ KISI_ROL : rolu
  PROGRAM ||--o{ OGRENCI : kayitli
  MUFREDAT ||--o{ OGRENCI : tabi
  OGRENCI ||--o{ DANISMANLIK : danisan
  OGRETIM_UYESI ||--o{ DANISMANLIK : danisman
  DERS ||--o{ SUBE : acilir
  DONEM ||--o{ SUBE : icinde
  OGRETIM_UYESI ||--o{ SUBE : verir
  SUBE ||--o{ SUBE_SAAT : saatleri
  OGRENCI ||--o{ KAYIT : yapar
  SUBE ||--o{ KAYIT : icin
  KAYIT ||--o{ KAYIT_ONAY : kararlari
  KAYIT ||--o{ OGRENCI_SLOT : tutar
  SUBE ||--o{ DEGERLENDIRME_BILESENI : icerir
  KAYIT ||--o{ NOT_KAYDI : puanlari
  DEGERLENDIRME_BILESENI ||--o{ NOT_KAYDI : puanlanir
  KAYIT ||--o| KAYIT_SONUC : sonuclanir
  KAYIT ||--o{ YOKLAMA : devam
  OGRENCI ||--o{ RISK_TAHMIN : tahmin
  MODEL_SURUM ||--o{ RISK_TAHMIN : uretir
  OGRENCI ||--o{ BELGE : belge
```

## 4. Normalizasyon ve Bileşik Yabancı Anahtar Kararları

Tablolar oluşturulurken tekrarlayan gruplar ayrıştırılmış (`sube_saat`, `kisi_rol` -> 1NF), kısmi bağımlılıklar kaldırılmış (`mufredat_ders` içinde yalnızca dönem ve tür tutulup ders bilgilerinin `ders` tablosunda kalması -> 2NF) ve geçişli bağımlılıklar ayrılmıştır (`ogrenci -> program -> bolum` ve `kayit_sonuc -> harf_notu_aralik` -> 3NF/BCNF).

Üç tabloda ise sorgu ve kısıt kolaylığı için **bileşik yabancı anahtarla korunan** kontrollü sütun taşıması yapılmıştır:
1. **`ogrenci (mufredat_id, program_id) -> mufredat`:** Öğrencinin programı ile müfredatının bağlı olduğu programın birbiriyle çelişmemesi bileşik yabancı anahtarla garanti edilir.
2. **`kayit (sube_id, ders_id, donem_id) -> sube`:** Aynı dönemde aynı dersin iki farklı şubesine kayıt olunmasını `ux_kayit_aktif (ogrenci_id, ders_id, donem_id)` kısmi tekil indeksiyle engelleyebilmek için `ders_id` ve `donem_id` `kayit` tablosunda da tutulmuş, `sube` tablosuna bileşik FK ile bağlanmıştır.
3. **`not_kaydi` çift bileşik FK:** `not_kaydi (kayit_id, sube_id) -> kayit` ve `not_kaydi (bilesen_id, sube_id) -> degerlendirme_bileseni` bağları sayesinde bir öğrenciye başka bir şubenin sınav bileşeninden not girilmesi engellenmiştir.

## 5. Veritabanında Uygulanan İş Kuralları (`sql/002_kurallar.sql`)

- **Önkoşul ve Döngü Kontrolü:** `fn_onkosul_dongu` tetikleyicisi `WITH RECURSIVE` sorgusuyla `onkosul` tablosunda döngü (`A -> B -> A`) oluşmasını engeller (`ONKOSUL_DONGUSU`). Ders seçiminde öğrencinin önkoşul dersini gerekli harfle geçip geçmediği denetlenir (`ONKOSUL_EKSIK`).
- **Saat Çakışması (`ogrenci_slot`):** Öğrencinin aldığı her dersin gün ve saat dilimi `ogrenci_slot (ogrenci_id, donem_id, gun, ders_saati)` tablosuna yazılır. Birincil anahtar kısıtı aynı saatte ikinci bir dersi reddeder (`CAKISMA`).
- **Tarih ve Aralık Çakışması (`EXCLUDE USING gist`):** `danismanlik` tablosunda bir öğrencinin aynı tarihte birden fazla danışmanı olması, `akts_limit_kural` tablosunda ise GNO aralıklarının kesişmesi `EXCLUDE` kısıtıyla engellenmiştir.
- **Durum Makinesi (`kayit_gecis`):** Kayıt durumu yalnızca izin verilen geçişlerle (`sepet -> onay_bekliyor -> onayli / reddedildi / birakti`) değişebilir (`GECERSIZ_GECIS`).
- **Ertelenebilir Ağırlık Kısıtı (`ctrg_bilesen_agirlik`):** Şube bileşenlerinin ağırlık toplamı işlem sonunda (`DEFERRABLE INITIALLY DEFERRED`) `100` olmak zorundadır (`AGIRLIK_TOPLAMI`).
- **SHA-256 Denetim Logu (`denetim_log`):** Kritik tablolardaki her değişiklik bir önceki satırın `hash` değerine bağlanarak kaydedilir. Tablo üzerinde `UPDATE`, `DELETE` ve `TRUNCATE` tetikleyiciyle kapatılmıştır; `fn_denetim_dogrula()` zincirin sağlamlığını kontrol eder.

## 6. Yetkilendirme ve Satır Düzeyi Güvenlik (RLS)

Uygulama veritabanına `obs_app` (`NOINHERIT`) kullanıcısıyla bağlanır ve her sorgudan önce `SET LOCAL ROLE <aktif_rol>` ile `set_config('app.kullanici_id', '<kisi_id>', true)` çalıştırır (`app/cekirdek/baglanti.py`).

- **Okuma:** `security_invoker = true` görünümler ve 41 RLS politikası sayesinde öğrenci yalnızca kendi kayıtlarını, danışman kendi danışanlarını, öğretim üyesi kendi şubelerini, yönetici ise tüm kayıtları ve denetim logunu görebilir.
- **Şifre Gizliliği:** Uygulama rollerinin `kisi` tablosundaki `sifre` sütununu okuması kolon düzeyinde (`REVOKE SELECT` + kolon bazlı `GRANT SELECT`) kapatılmıştır. Giriş kontrolü yalnızca `fn_kimlik_dogrula` üzerinden yapılır.

## 7. İndeksleme ve Sorgu Optimizasyonu (`make demo-explain`)

Yabancı anahtar sütunları ve sık sorgulanan alanlar için `sql/005_indeksler.sql` içinde 26 adet B-Tree indeksi tanımlanmıştır. `betikler/veri_uret_ve_explain.py` betiği hareket içinde (`BEGIN ... ROLLBACK`) 800 ek öğrenci, 12.287 `kayit` satırı ve 23.544 `not_kaydi` satırı üreterek indeks öncesi ve sonrası `EXPLAIN (ANALYZE, BUFFERS)` planlarını karşılaştırır:

- **Fiziksel Boyutlar (`pg_size_pretty`):** `not_kaydi` tablosu `1.208 kB` yığın + `1.648 kB` indeks (`2.880 kB` toplam), `kayit` tablosu `824 kB` yığın + `1.560 kB` indeks (`2.416 kB` toplam) yer kaplar.
- **Tek Tablo Sorgusu (`kayit WHERE sube_id = ?`, 400 satır):** İndeks yokken `Seq Scan` ile `103` blok okunup `0,730 ms` sürerken, `ix_kayit_sube` indeksiyle `Index Scan` seçilmiş, okunan blok sayısı `9` bloğa ve süre `0,101 ms`'ye düşmüştür.
- **4 Tablolu Şube Not Birleşimi (`kayit ⋈ ogrenci ⋈ not_kaydi ⋈ degerlendirme_bileseni`):** İndeks yokken `265` paylaşımlı blok okunup `2,403 ms` sürerken, `ix_kayit_sube` ve `ix_not_sube` indeksleriyle okunan blok sayısı `26` bloğa ve süre `0,736 ms`'ye inmiştir.
- **Düşük Seçicilik Örneği (`WHERE durum = 'onayli'`):** Tablonun `%96`'sı eşleştiği için `kayit(durum)` üzerinde indeks bulunsa bile PostgreSQL maliyet modeli rastgele sayfa erişimi yerine doğrudan `Seq Scan` (`103` blok) seçmiştir.

## 8. Eşzamanlılık, Yalıtım Düzeyleri ve Deadlock (`make demo-deadlock`)

1. **`FOR UPDATE` ile AKTS Yarışı (`tests/006_eszamanlilik_testi.py`):** AKTS limiti `8` olan bir öğrenci için iki paralel iş parçacığı aynı anda `6` AKTS'lik iki dersi kesinleştirmeye çalıştığında, `fn_kayit_kurallar` içindeki `FOR UPDATE` satır kilidi işlemleri sıraya sokar; biri onay beklemeye geçerken diğeri `AKTS_ASIMI` hatası alır (`6/8 AKTS`).
2. **Yalıtım Düzeyleri (`betikler/izolasyon_ve_deadlock_demo.py`):** İki paralel oturumda `READ COMMITTED` düzeyinde diğer oturumun `COMMIT` ettiği güncelleme hemen görülürken (Non-Repeatable Read), `REPEATABLE READ` düzeyinde ilk okunan anlık görüntü korunur. `SERIALIZABLE` düzeyinde ise iki oturum aynı anda devamsızlık sayısını kontrol edip kayıt eklediğinde (Write Skew) ikinci `COMMIT` `SQLSTATE 40001` ile reddedilir.
3. **Deadlock ve Sıralı Kilitleme:** İki işlem aynı iki kaydı ters sırada (`1 -> 2` ve `2 -> 1`) kilitlediğinde PostgreSQL döngüyü yakalar ve işlemlerden birini `SQLSTATE 40P01 (deadlock detected)` ile sonlandırır. Kilitler `fn_toplu_kayit_kilitle` üzerinden `ORDER BY kayit_id` sırasıyla alındığında ise kilitlenme oluşmadan her iki işlem de tamamlanır.

## 9. Yedekleme ve Silinen Notu Geri Alma (`make backup`)

`betikler/yedekle_ve_geri_yukle.sh` betiği iki kurtarma senaryosunu doğrular:
1. **Mantıksal Yedekleme (`pg_dump` / `pg_restore`):** `pg_dump -Fc` ile alınan `yedekler/obs_tam_yedek.dump` (`384 KB`) dosyası geçici `obs_kurtarma_test` veritabanına `pg_restore` ile yüklenir, satır sayıları ve denetim zinciri doğrulandıktan sonra geçici veritabanı silinir.
2. **Denetim Logundan Not Kurtarma (`fn_not_sil` -> `fn_not_geri_al`):** Silinen bir sınav notu `denetim_log.eski` sütunundaki `JSONB` kaydından `jsonb_populate_record` ile geri yüklenir ve `fn_denetim_dogrula()` ile SHA-256 zincirinin bozulmadığı doğrulanır.

## 10. Yapay Zeka ve Doğal Dil Sorgu Koruması (`app/ai/`)

- **Açıklanabilir Risk Modeli (`app/ai/risk_motor.py`, `betikler/risk_modeli_egit.py`):** Sentetik öğrenci verisi `%70` eğitim (`420` örnek) ve `%30` test (`180` örnek) olarak ayrılıp lojistik regresyon modeli eğitilmiştir (test doğruluğu `%71,1`, ROC-AUC `0,702`, Brier skoru `0,194`). Model her öğrenci için risk olasılığını ve en çok etki eden 3 nedeni hesaplar; yalnızca danışmana öneri olarak gösterilir.
- **SQL Güvenlik Doğrulayıcısı (`app/ai/sql_koruma.py`):** Doğal dil sorgu çekmecesinde yalnızca tekil `SELECT` ifadelerine ve aktif rolün izinli görünümlerine izin verilir; tablo değiştirme komutları, `FOR UPDATE` kilitleri ve sistem katalogları engellenir.

## 11. Test Sonuçları (`make test`)

SQL testleri `BEGIN ... ROLLBACK` bloğu içinde çalıştığı için veritabanındaki mevcut veriyi bozmaz:

| Test Dosyası | Kapsam | Test Sayısı | Sonuç |
|---|---|---:|---|
| `tests/001_testler.sql` | GNO, AKTS sınırı, önkoşul, saat çakışması, durum makinesi, `EXCLUDE`, ağırlık toplamı ve denetim zinciri | 42 | **42 PASS** |
| `tests/002_mezuniyet_testleri.sql` | Gereksinim grupları, çift sayım, What-If ve ders planlama | 20 | **20 PASS** |
| `tests/004_api_testleri.sql` | API fonksiyonları, `MUFREDAT_DISI`, gerekçeli ret/düzeltme, not silme/geri alma, yönetici kayıt ekleme ve belge doğrulama | 23 | **23 PASS** |
| `tests/005_yetki_testleri.sql` | `obs_login`, `fn_kimlik_dogrula`, 5 rol için RLS görünürlüğü ve doğrudan yazma yasağı | 17 | **17 PASS** |
| `tests/006_eszamanlilik_testi.py` | İki paralel iş parçacığında `FOR UPDATE` ile AKTS yarış durumu testi | 1 | **1 PASS** |
| `tests/007_ai_sql_guvenlik_testi.py` | SQL koruma katmanı, risk modeli, ders önerisi ve hata çevirisi birim testleri | 19 | **19 PASS** |
| **Toplam** | **Tüm SQL ve Python Testleri** | **122** | **122 PASS / 0 FAIL** |
