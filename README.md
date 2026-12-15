# Öğrenci Bilgi Sistemi (OBS)

PostgreSQL 16+ ve Python (PySide6) kullanılarak geliştirilmiş masaüstü Öğrenci Bilgi Sistemi projesi. Ders kaydı, önkoşul kontrolü, saat çakışması, AKTS limiti, danışman onayı, not girişi, transkript ve mezuniyet takibi gibi iş kuralları doğrudan veritabanı katmanında (kısıtlar, tetikleyiciler, fonksiyonlar ve RLS politikaları) çalışır.

## 1. Kurulum ve Çalıştırma

Gereksinimler:
- PostgreSQL 16+
- Python 3.11+ (`PySide6`, `psycopg[binary]`, `python-dotenv`)

```bash
# 1) Veritabanını sıfırdan kur (001..009 SQL dosyalarını sırayla yükler)
make db-reset

# 2) SQL ve Python testlerini çalıştır
make test

# 3) Masaüstü arayüzünü başlat
make gui
```

Yardımcı deneme betikleri:

```bash
make train-risk     # Lojistik regresyon risk modelini eğitir ve veritabanına kaydeder
make demo-explain   # Sentetik veri üzerinde indeks öncesi/sonrası EXPLAIN ANALYZE ölçümü
make demo-deadlock  # Yalıtım düzeyleri (RC / RR / SERIALIZABLE) ve deadlock (40P01) deneyi
make backup         # pg_dump ile yedekleme ve denetim logundan silinen notu geri alma testi
```

## 2. Örnek Giriş Hesapları

Şifreler `pgcrypto` (`bcrypt`) ile özetlenmiş olarak saklanır ve `fn_kimlik_dogrula` fonksiyonu ile doğrulanır. Tüm örnek hesapların şifresi: **`123456`**.

| Giriş Türü | Numara | Ad Soyad | Rol | Açıklama |
|---|---|---|---|---|
| Öğrenci | `23101` | Ali Veli | `rol_ogrenci` | Yüksek GNO, üst kademe AKTS limiti |
| Öğrenci | `23102` | Ayşe Demir | `rol_ogrenci` | Normal akademik profil, ders seçimi ve sepet |
| Öğrenci | `23103` | Mehmet Kaya | `rol_ogrenci` | Düşük GNO, akademik risk senaryosu |
| Öğrenci | `24101` | Elif Yıldız | `rol_ogrenci` | Önkoşul grafiği ve transkript doğrulama |
| Akademisyen | `10101` | Prof. Dr. Ahmet Yılmaz | `rol_danisman`, `rol_ogretim_uyesi` | Danışman onay kuyruğu, risk ekranı ve şube not girişi |
| Akademisyen | `10001` | Selin Arslan | `rol_sekreter` | Danışman atama ve geçerlilik aralığı takibi |
| Akademisyen | `10000` | Yavuz Yönetici | `rol_yonetici` | Sistem parametreleri, denetim logu, öğrenci/hoca/ders/şube ekleme |

## 3. Klasör Yapısı

- `sql/`: Veritabanı şeması, kurallar, örnek veriler, mezuniyet fonksiyonları, indeksler, API görünümleri ve RLS yetkileri (`001`..`009`)
- `app/cekirdek/`: Veritabanı bağlantısı (`baglanti.py`), oturum bilgisi (`oturum.py`) ve hata mesajı çevirisi (`hatalar.py`)
- `app/tema/` ve `app/bilesenler/`: Açık/koyu tema renkleri, QSS stilleri, SVG ikonlar ve ortak kart/grafik bileşenleri
- `app/ekranlar/`: Rol bazlı ekranlar (`ogrenci/`, `danisman/`, `ogretim_uyesi/`, `sekreter/`, `yonetici/`, `laboratuvar/`)
- `app/ai/`: Açıklanabilir lojistik regresyon risk hesabı, ders programı önerisi ve şablon tabanlı doğal dil sorgu asistanı
- `app/pencere/`: Giriş penceresi ve ana pencere
- `betikler/`: Model eğitimi, `EXPLAIN ANALYZE`, yalıtım/deadlock ve yedekleme betikleri
- `tests/`: SQL (`001`, `002`, `004`, `005`) ve Python (`006`, `007`) test dosyaları
- `docs/`: Tasarım notları (`TASARIM.md`), API ve ekran özeti (`VERITABANI_API_VE_EKRANLAR.md`) ve proje raporu (`PROJE_RAPORU.md`)

## 4. SQL Dosyaları (`sql/`)

| Sıra | Dosya | İçerik |
|---|---|---|
| 1 | `sql/001_sema.sql` | 31 tablo, birincil/yabancı anahtarlar, `EXCLUDE` kısıtları ve tablo açıklamaları |
| 2 | `sql/002_kurallar.sql` | Önkoşul döngü engeli, saat çakışması, AKTS limiti, harf notu hesabı ve SHA-256 denetim logu |
| 3 | `sql/003_ornek_veri.sql` | Temel bölüm, program, müfredat, dönem, ders ve örnek kişiler |
| 4 | `sql/004_mezuniyet.sql` | Mezuniyet denetimi (`fn_mezuniyet_denetim`), What-If ve ders planlama fonksiyonları |
| 5 | `sql/005_indeksler.sql` | Yabancı anahtar ve arama sütunları için B-Tree indeksleri |
| 6 | `sql/006_api.sql` | Uygulama okuma görünümleri (`security_invoker`) ve yazma fonksiyonları (`SECURITY DEFINER`) |
| 7 | `sql/007_yetki.sql` | Veritabanı rolleri, Satır Düzeyi Güvenlik (RLS) politikaları ve tablo/fonksiyon yetkileri |
| 8 | `sql/008_kurumsal_veri_ve_giris.sql` | 3 bölüm, 20 öğrenci, geçmiş dönem notları, `pgcrypto` şifre özetleme ve `fn_kimlik_dogrula` |
| 9 | `sql/009_yonetici_ekleme_ve_optimizasyon.sql` | Yönetici öğrenci/hoca/ders ekleme, `fn_not_sil`, `fn_not_geri_al` ve `fn_toplu_kayit_kilitle` |
