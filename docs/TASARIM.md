# Öğrenci Bilgi Sistemi: Sistem ve Veri Modeli Tasarımı

**Odak:** İlişkisel veritabanı tasarımı ve veri bütünlüğü. İş kuralları arayüz kodunda değil doğrudan PostgreSQL katmanında (kısıtlar, tetikleyiciler, PL/pgSQL fonksiyonları ve RLS politikaları) uygulanır.
**Durum:** 31 ilişkisel tablo, 22 görünüm, 60 fonksiyon, 41 RLS politikası, 26 ikincil B-Tree indeksi, PySide6 masaüstü arayüzü ve 126 otomatik test tamamlanıp doğrulandı.
**Platform:** Python 3, PySide6 (Qt 6) ve `psycopg` 3 tabanlı masaüstü uygulaması.

## 1. Amaç ve Kapsam

Sistem; üniversiteye kayıtlı öğrencilerin dönemlik ders seçimi, danışman onayı, değerlendirme bileşenleri ve not ilanı, resmi transkript doğrulaması, mezuniyet denetimi ve akademik risk takibi süreçlerini yönetir.

**Kapsam dışı bırakılanlar:** Kontenjan ve bekleme listesi, harç/ödeme, burs, staj, yurt, yatay geçiş, çift anadal ve harici bulut LLM servisleri.

**Bilinçli modelleme tercihleri:** Devamsızlık doğrudan kalma sebebi yerine danışman risk sinyali olarak değerlendirilir; danışman kararı bekleyen kayıtlar `onay_bekliyor` durumunda kalır; What-If analizinde müfredatlar ortak ders kataloğunu (`ders_id`) paylaşır.

## 2. Karşılaştırmalı Tasarım Kararları

| İncelenen Sistem Özelliği | Veri Modeli Karşılığı |
|---|---|
| Ders kataloğu, dönem, açılan şube ve öğrenci kaydı ayrımı (Ed-Fi standardı, İTÜ CRN yapısı) | `ders`, `donem`, `sube`, `kayit` |
| Kayıt kuralları: önkoşul, saat çakışması, GNO kademeli AKTS sınırı ve kayıt takvimi | `fn_kayit_kurallar`, `ogrenci_slot`, `akts_limit_kural`, `donem` |
| Danışman onay akışı ve gerekçeli ret/düzeltme | `kayit_onay`, `fn_danisman_karar`, `kayit_gecis` durum makinesi |
| Harf notu katsayıları, tekrar ders kuralı ve ağırlıklı GNO hesabı | `harf_notu_aralik`, `v_gecerli_sonuc`, `fn_gno` |
| Mezuniyet gereksinim grupları, seçmeli havuz asgarileri ve çift sayım kontrolü (DegreeWorks benzeri) | `gereksinim_grubu`, `gereksinim_grubu_ders`, `fn_mezuniyet_denetim` |
| Çok rollü erişim ve satır/kolon düzeyi izolasyon | `kisi_rol`, `danismanlik`, PostgreSQL RLS ve kolon yetkileri |
| Değiştirilemez işlem geçmişi ve veri kurtarma | `denetim_log` (SHA-256 zinciri), `fn_denetim_dogrula`, `fn_not_geri_al` |
| Akademik erken uyarı ve açıklanabilir risk tahmini | `v_danisan_risk_ozellik`, `model_surum`, `risk_tahmin` |

## 3. Uygulama Mimarisi

```
PySide6 Masaüstü Arayüzü (giriş + rol bazlı sekmeler, iş kuralı içermez)
   └─ app/cekirdek/baglanti.py: obs_app (NOINHERIT) bağlantısı + SET LOCAL ROLE + app.kullanici_id
        └──► PostgreSQL 16+ (kısıtlar, tetikleyiciler, SECURITY DEFINER API, RLS, SHA-256 log)
```

Temel ilkeler:
1. İş kuralları veritabanındadır; doğrudan `psql` bağlantısıyla dahi kurallar atlanamaz.
2. Uygulama tablolara doğrudan `INSERT`/`UPDATE`/`DELETE` göndermez; yalnızca yetkili API fonksiyonlarını çağırır.
3. Yönetmelik eşikleri (`akts_limit_varsayilan`, `mezuniyet_min_gno`, `tekrar_ders_kurali` vb.) `parametre` tablosundan okunur.
4. Kritik tablolardaki her yazma işlemi önceki satırın özetine bağlı SHA-256 zinciriyle `denetim_log` tablosuna kaydedilir.
5. Çekirdek katmanı (`app/cekirdek/`) PySide6 bağımlılığı taşımaz; PostgreSQL hata kodlarını `app/cekirdek/hatalar.py` üzerinden anlaşılır Türkçe mesajlara çevirir.

## 4. Veri Modeli

### 4.1 Varlık-İlişki (ER) Diyagramı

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

### 4.2 Tablo Grupları (31 Tablo)

- **Parametre ve Kurallar (4):** `harf_notu_aralik`, `akts_limit_kural`, `parametre`, `kayit_gecis`
- **Akademik Yapı (8):** `bolum`, `program`, `mufredat`, `ders`, `mufredat_ders`, `onkosul`, `gereksinim_grubu`, `gereksinim_grubu_ders`
- **Kişiler ve Yetki (5):** `kisi`, `ogrenci`, `ogretim_uyesi`, `kisi_rol`, `danismanlik`
- **Dönem ve Şube (3):** `donem`, `sube`, `sube_saat`
- **Kayıt, Değerlendirme ve Devam (7):** `kayit`, `kayit_onay`, `ogrenci_slot`, `degerlendirme_bileseni`, `not_kaydi`, `kayit_sonuc`, `yoklama`
- **Denetim, Resmi Belge ve Analitik (4):** `denetim_log`, `belge`, `model_surum`, `risk_tahmin`

### 4.3 Veri Bütünlüğü Teknikleri

| Teknik | Uygulandığı Yer | Sağladığı Garanti |
|---|---|---|
| Bileşik yabancı anahtar (Program-Müfredat) | `ogrenci (mufredat_id, program_id) -> mufredat` | Öğrencinin kayıtlı olduğu program ile müfredatının programı birbiriyle çelişemez |
| Bileşik yabancı anahtar (Şube-Kayıt) | `kayit (sube_id, ders_id, donem_id) -> sube` | Kaydın ders ve dönem bilgisi şubeyle çelişemez |
| Çift bileşik yabancı anahtar | `not_kaydi -> kayit` ve `degerlendirme_bileseni` | Girilen puanın bileşeni ile öğrencinin kayıtlı olduğu şube aynı olmak zorundadır |
| Kısmi tekil indeks | `ux_kayit_aktif` | Aynı dönemde aynı dersin iki aktif şubesine kayıt yapılamaz |
| Birincil anahtar tabanlı zaman kilidi | `ogrenci_slot (ogrenci_id, donem_id, gun, ders_saati)` | Paralel işlemlerde dahi aynı gün ve saatte iki ders alınamaz |
| GiST `EXCLUDE` kısıtı | `danismanlik`, `akts_limit_kural` | Bir öğrencinin çakışan tarihlerde iki danışmanı olamaz; GNO aralıkları kesişemez |
| Durum geçiş tablosu | `kayit_gecis` + `fn_kayit_kurallar` | Yalnızca izinli kayıt durumu geçişleri (`sepet -> onay_bekliyor -> onayli` vb.) çalışır |
| Ertelenebilir kısıt tetikleyicisi | `ctrg_bilesen_agirlik` (`DEFERRABLE INITIALLY DEFERRED`) | Değerlendirme bileşenlerinin ağırlık toplamı hareket sonunda tam `100` olmalıdır |
| Satır kilitleme (`FOR UPDATE`) | `fn_kayit_kurallar`, `fn_toplu_kayit_kilitle` | Eşzamanlı kesinleştirmede AKTS aşımını ve ters sıralı kilitlenmeyi önler |
| Özyinelemeli CTE (`WITH RECURSIVE`) | `fn_onkosul_dongu` | Önkoşul grafında döngü (cycle) oluşmasını engeller |
| Kriptografik özet zinciri | `denetim_log`, `fn_denetim_dogrula` | Log satırlarının silinmesini veya değiştirilmesini engeller ve bütünlüğü doğrular |

## 5. Algoritmalar ve Analitik Katman

- **Mezuniyet Denetimi (`fn_mezuniyet_denetim`):** Başarılan dersleri gereksinim gruplarına öncelik sırasıyla eşleştirir; `cift_sayim = false` olan gruplarda kullanılan dersleri tüketir. İkinci parametre ile farklı bir müfredata karşı What-If simülasyonu çalıştırır.
- **Topolojik Ders Planlama ve Kritik Yol (`fn_ders_plani`, `fn_en_erken_mezuniyet`):** Kalan zorunlu dersleri önkoşul bağımlılıkları ve dönemlik AKTS sınırı altında dönemlere yerleştirir; DAG üzerindeki en uzun bağımlılık zincirini hesaplar.
- **Açıklanabilir Akademik Risk Motoru (`app/ai/risk_motor.py`, `betikler/risk_modeli_egit.py`):** Sentetik eğitim/test ayrımı (`%70 / %30`, sabit tohum `42`) ile eğitilen standartlaştırılmış lojistik regresyon modelinin katsayılarını ve değerlendirme metriklerini `model_surum` tablosunda saklar; öğrenci bazlı tahminleri `risk_tahmin` tablosuna yazar.
- **3 Katmanlı Doğal Dil SQL Koruması (`app/ai/sql_koruma.py`):** Yalnızca izinli okuma görünümlerine ve tekil `SELECT` ifadelerine izin verir; sistem kataloglarını, kilitleme ifadelerini ve veri değiştirme komutlarını reddeder.

## 6. Doğrulama ve Laboratuvar Senaryoları

| Senaryo | Yöntem / Komut | Doğrulanan Davranış |
|---|---|---|
| AKTS yarış durumu | `tests/006_eszamanlilik_testi.py` ve GUI Yarış Sekmesi | `FOR UPDATE` açıkken paralel isteklerden yalnız biri geçer, diğeri `AKTS_ASIMI` alır |
| MVCC yalıtım düzeyleri | `make demo-deadlock` ve GUI Yalıtım Sekmesi | `READ COMMITTED`, `REPEATABLE READ` ve `SERIALIZABLE` (`SQLSTATE 40001`) farkı |
| Kilitlenme ve önleme | `make demo-deadlock` ve GUI Deadlock Sekmesi | Ters sırada `SQLSTATE 40P01`, `fn_toplu_kayit_kilitle` ile `0` kilitlenme |
| İndeks ve sorgu optimizasyonu | `make demo-explain` | Deterministik şube seçiminde `Seq Scan` -> `Index Scan` geçişi ve düşük seçicilik analizi |
| Mantıksal yedekleme ve geri alma | `make backup` ve GUI Denetim Sekmesi | `pg_dump -Fc` / `pg_restore` doğrulaması ve `fn_not_sil` -> `fn_not_geri_al` ile SHA-256 zinciri bozulmadan kurtarma |
