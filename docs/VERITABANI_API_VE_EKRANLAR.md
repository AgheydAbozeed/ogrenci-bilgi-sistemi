# Veritabanı API Sözleşmesi ve Ekran Mimarisi

PySide6 masaüstü uygulaması veritabanı tablolarına doğrudan yazmaz; yalnızca bu belgede tanımlanan **okuma görünümlerini** sorgular ve **`SECURITY DEFINER` yazma fonksiyonlarını** çağırır.

---

## 1. Veritabanı Erişim İlkeleri

- **Bağlantı ve Rol İzolasyonu:** Uygulama `obs_app` (`NOINHERIT`) rolüyle bağlanır. `app/cekirdek/baglanti.py` içindeki `Veritabani` sınıfı her işlemde `SET LOCAL ROLE <aktif_rol>` ve `set_config('app.kullanici_id', '<kisi_id>', true)` ayarlarını uygular.
- **Okuma Katmanı:** Görünümler `WITH (security_invoker = true)` seçeneğiyle tanımlanmıştır (`v_demo_kullanicilar` giriş ekranında hesap seçimi için şifre sütunu olmaksızın sahip yetkisiyle okunur). Satır Düzeyi Güvenlik (RLS) politikaları satırları oturumdaki kullanıcıya göre otomatik süzer; ayrıca uygulama rollerinin `kisi.sifre` sütununu okuması kolon düzeyinde (`REVOKE SELECT` + kolon bazlı `GRANT SELECT`) engellenmiştir.
- **Yazma Katmanı:** Yazma fonksiyonları `SECURITY DEFINER` ve `SET search_path = public` ile çalışır; kimliği parametre olarak almak yerine `fn_oturum_kisi_id()` üzerinden doğrular.
- **Kimlik Doğrulama:** `kisi.sifre` sütunu `pgcrypto` (`crypt(..., gen_salt('bf', 10))`) ile özetlenmiştir. Giriş doğrulaması `fn_kimlik_dogrula(p_giris_turu, p_kullanici_no, p_sifre)` fonksiyonuyla yapılır; bilinmeyen kullanıcı numarası ile yanlış şifre aynı hata iletisini (`KIMLIK_HATASI: kullanici numarasi veya sifre hatali`) ve sabit zamanlı sahte özet doğrulamasını çalıştırır.
- **Standart Hata Biçimi:** İş kuralı ihlalleri `RAISE EXCEPTION 'KOD: açıklama'` biçiminde fırlatılır, `app/cekirdek/hatalar.py` (`hata_coz`) tarafından kullanıcı diline çevrilir ve `app/pencere/hata_kutusu.py` (`hata_goster`) ile gösterilir.

## 2. Okuma Görünümleri (`sql/002_kurallar.sql`, `sql/006_api.sql`, `sql/008`–`009`)

| Görünüm | Başlıca Sütunlar | Erişen Rol(ler) | Kullanıldığı Ekran |
|---|---|---|---|
| `v_demo_kullanicilar` | `kisi_id`, `ad_soyad`, `roller`, `kullanici_no`, `giris_turu`, `program_ad` | `obs_login`, tüm roller | Giriş penceresi (`OBS_DEMO=1`) |
| `v_ana_sayfa` | `sinif`, `gecilen_akts`, `dno`, `gno`, `aktif_donem`, `kayit_acik` | `rol_ogrenci` | Öğrenci Ana Görünüm |
| `v_acik_subeler` | `sube_id`, `ders_kod`, `ders_ad`, `akts`, `sube_no`, `hoca`, `saatler`, `durum`, `neden` | `rol_ogrenci` | Ders Kayıt İşlemleri |
| `v_kayitlarim` | `kayit_id`, `ders_kod`, `ders_ad`, `akts`, `sube_no`, `durum`, `onay_gerekce` | `rol_ogrenci`, `rol_danisman` | Ders Kayıt İşlemleri |
| `v_haftalik_program` | `donem_id`, `gun`, `ders_saati`, `ders_kod`, `sube_no`, `durum` | `rol_ogrenci` | Haftalık Ders Programı |
| `v_transkript` | `ogrenci_no`, `ad_soyad`, `yil`, `donem`, `kod`, `ders_adi`, `akts`, `harf`, `katsayi`, `durum` | `rol_ogrenci`, `rol_danisman` | Not Bilgileri ve Transkript |
| `v_not_detay` | `kayit_id`, `bilesen_id`, `ders_kod`, `bilesen`, `agirlik`, `puan`, `ilan_edildi` | `rol_ogrenci`, `rol_ogretim_uyesi` | Not Bilgileri / Şube Notları |
| `v_onay_kuyrugu` | `kayit_id`, `ogrenci_id`, `ogrenci_no`, `ad_soyad`, `ders_kod`, `akts`, `gno` | `rol_danisman` | Danışman Onay Kuyruğu |
| `v_danisanlarim` | `ogrenci_id`, `ogrenci_no`, `ad_soyad`, `gno`, `gecilen_akts` | `rol_danisman` | Danışanlarım ve Risk Paneli |
| `v_danisan_risk_ozellik` | `ogrenci_id`, `gno`, `basarisiz_ders_sayisi`, `katilim_yuzde`, `odev_ort_puan`, `aktif_donem_akts`, `kayitli_skor` | `rol_danisman`, `rol_yonetici` | AI Merkezi ve Risk Motoru |
| `v_sube_listem` | `sube_id`, `donem_id`, `ders_kod`, `ders_ad`, `sube_no`, `ogrenci_sayisi` | `rol_ogretim_uyesi` | Şubelerim ve Notlar |
| `v_sube_ogrencileri` | `sube_id`, `kayit_id`, `ogrenci_no`, `ad_soyad`, `durum`, `ortalama_puan`, `harf` | `rol_ogretim_uyesi` | Şubelerim ve Notlar |
| `v_bilesenler` | `sube_id`, `bilesen_id`, `ad`, `agirlik` | `rol_ogretim_uyesi`, `rol_ogrenci` | Şubelerim ve Notlar |
| `v_mufredat_listesi` | `mufredat_id`, `program`, `giris_yili` | tüm roller | Mezuniyet ve What-If |
| `v_parametreler` | `anahtar`, `deger`, `aciklama` | tüm roller | Yönetici Paneli |
| `v_denetim_log` | `log_id`, `zaman`, `kullanici`, `tablo`, `islem`, `kayit_pk`, `eski`, `yeni`, `gerekce` | `rol_yonetici` | Yönetici Denetim Günlüğü |
| `v_silinen_notlar` | `log_id`, `zaman`, `kullanici`, `kayit_pk`, `eski` | `rol_yonetici` | Not Kurtarma |
| `v_yonetici_ogrenciler` | `kisi_id`, `ogrenci_no`, `ad_soyad`, `program_ad`, `giris_yili`, `gno`, `danisman_ad` | `rol_yonetici`, `rol_sekreter` | Kayıt Ekleme Paneli |
| `v_yonetici_akademisyenler` | `kisi_id`, `kullanici_no`, `unvan`, `ad_soyad`, `bolum_ad`, `aktif_sube_sayisi`, `danisan_sayisi` | `rol_yonetici`, `rol_sekreter` | Kayıt Ekleme Paneli |
| `v_yonetici_dersler` | `ders_id`, `kod`, `ad`, `akts`, `onkosullar`, `aktif_sube_sayisi` | `rol_yonetici`, `rol_sekreter` | Kayıt Ekleme Paneli |

## 3. Yazma ve Hesaplama Fonksiyonları

| Fonksiyon | Parametreler | Dönüş | Yetkili Rol(ler) |
|---|---|---|---|
| `fn_kimlik_dogrula` | `p_giris_turu`, `p_kullanici_no`, `p_sifre` | oturum satırı | `obs_login`, tüm roller |
| `fn_sepete_ekle` | `p_sube int` | `kayit_id int` | `rol_ogrenci` |
| `fn_sepetten_cikar` | `p_kayit int` | `void` | `rol_ogrenci` |
| `fn_kesinlestir` | `p_kayit int` | `void` | `rol_ogrenci` |
| `fn_kesinlestir_hepsi` | — | `(kayit_id, sonuc, mesaj)` | `rol_ogrenci` |
| `fn_birak` | `p_kayit int` | `void` | `rol_ogrenci` |
| `fn_mezuniyet_ozet_ben` | — | özet tablosu | `rol_ogrenci` |
| `fn_mezuniyet_denetim_ben` | `p_mufredat int DEFAULT NULL` | grup denetim tablosu | `rol_ogrenci` |
| `fn_ders_plani_ben` | `p_limit int DEFAULT NULL` | dönemlik ders planı | `rol_ogrenci` |
| `fn_en_erken_mezuniyet_ben` | `p_limit int DEFAULT NULL` | kritik yol özeti | `rol_ogrenci` |
| `fn_belge_uret` | `p_tur text` | doğrulama kodu | `rol_ogrenci` |
| `fn_belge_dogrula` | `p_kod text` | `(gecerli, ogrenci_no, tur, uretim_zamani)` | tüm roller |
| `fn_danisman_karar_ben` | `p_kayit`, `p_karar`, `p_gerekce` | `void` | `rol_danisman` |
| `fn_bilesenleri_belirle` | `p_sube`, `p_adlar[]`, `p_agirliklar[]` | `int` | `rol_ogretim_uyesi` |
| `fn_not_gir` | `p_kayit`, `p_bilesen`, `p_puan` | `void` | `rol_ogretim_uyesi` |
| `fn_not_ilan_et` | `p_sube int` | `int` | `rol_ogretim_uyesi` |
| `fn_sonuclari_hesapla` | `p_sube int` | `(hesaplanan, eksik)` | `rol_ogretim_uyesi` |
| `fn_not_duzelt` | `p_kayit`, `p_bilesen`, `p_puan`, `p_gerekce` | `void` | `rol_ogretim_uyesi` |
| `fn_not_sil` | `p_kayit`, `p_bilesen`, `p_gerekce` | `void` | `rol_ogretim_uyesi`, `rol_yonetici` |
| `fn_not_geri_al` | `p_log_id bigint` | `(kayit_id, bilesen_id, geri_yuklenen_puan)` | `rol_ogretim_uyesi`, `rol_yonetici` |
| `fn_yoklama_gir` | `p_kayit`, `p_tarih`, `p_katildi` | `void` | `rol_ogretim_uyesi` |
| `fn_donem_ac`, `fn_sube_ac`, `fn_sube_saat_ekle`, `fn_danisman_ata` | dönem / şube / danışman parametreleri | `id` / `void` | `rol_sekreter`, `rol_yonetici` |
| `fn_yonetici_ogrenci_ekle`, `fn_yonetici_ders_ekle` | kayıt form alanları | yeni kayıt özeti | `rol_sekreter`, `rol_yonetici` |
| `fn_yonetici_ogretmen_ekle` | akademisyen form alanları | yeni kayıt özeti | `rol_yonetici` |
| `fn_parametre_guncelle`, `fn_denetim_dogrula` | anahtar/değer veya parametresiz | `void` / bozuk `log_id` | `rol_yonetici` |
| `fn_toplu_kayit_kilitle`, `fn_kayit_kilitle_tek` | `int[]` / `int` | kilitlenen kayıt bilgisi | tüm uygulama rolleri |

## 4. Satır ve Kolon Düzeyi Güvenlik (RLS) Özeti

| Tablo Grubu | Öğrenci | Danışman | Öğretim Üyesi | Sekreter | Yönetici |
|---|---|---|---|---|---|
| `kayit`, `kayit_onay`, `ogrenci_slot` | Yalnız kendisi | Aktif danışanları | Kendi şubeleri | Tümü | Tümü |
| `not_kaydi` | Kendisi (`ilan_edildi = true`) | Danışanları (`ilan_edildi = true`) | Kendi şubeleri | Tümü | Erişim yok |
| `kayit_sonuc`, `yoklama` | Yalnız kendisi | Aktif danışanları | Kendi şubeleri | Tümü | Erişim yok |
| `ogrenci`, `kisi` (`sifre` sütunu hariç) | Yalnız kendisi | Aktif danışanları | Şubesindeki öğrenciler | Tümü | Tümü |
| `kisi.sifre` (kolon yetkisi) | Erişim yok | Erişim yok | Erişim yok | Erişim yok | Erişim yok |
| `risk_tahmin` | Erişim yok | Aktif danışanları | Erişim yok | Erişim yok | Tümü |
| `belge` | Yalnız kendisi | Erişim yok | Erişim yok | Tümü | Tümü |
| `denetim_log` | Erişim yok | Erişim yok | Erişim yok | Erişim yok | Tümü |
| Akademik katalog ve parametre tabloları | Okuma | Okuma | Okuma | Okuma | Okuma |

## 5. Hata Kodu Eşlemeleri (`app/cekirdek/hatalar.py`)

| Veritabanı Kodu / SQLSTATE | Kullanıcıya Gösterilen Mesaj Özeti |
|---|---|
| `KIMLIK_HATASI` / `TUR_UYUSMAZLIGI` | Kullanıcı numarası veya şifre hatası / giriş türü uyumsuzluğu |
| `DONEM_KAPALI` | Kayıt veya ekle-bırak takvimi kapalı |
| `ONKOSUL_EKSIK` | Eksik önkoşul derslerinin listesiyle birlikte engel açıklaması |
| `CAKISMA` | Haftalık ders programında saat dilimi çakışması |
| `AKTS_ASIMI` | Mevcut AKTS, eklenmek istenen kredi ve GNO bazlı üst sınır bilgisi |
| `MUFREDAT_DISI` | Seçilen dersin öğrencinin müfredatında yer almaması |
| `YETKISIZ` | Oturum rolünün veya sahipliğin işleme izin vermemesi |
| `GECERSIZ_GECIS` | Kayıt durum makinesinde izin verilmeyen geçiş denemesi |
| `GEREKCE_ZORUNLU` | Ret, not düzeltme veya not silme işleminde boş gerekçe |
| `AGIRLIK_TOPLAMI` | Şube değerlendirme bileşenlerinin toplamının 100 olmaması |
| `NOT_ILAN_EDILDI` / `NOT_EKSIK` | İlan edilmiş nota doğrudan yazma engeli / eksik bileşen uyarısı |
| `ONKOSUL_DONGUSU` | Önkoşul grafında döngü oluşturacak bağlantı engeli |
| `DENETIM_LOGU_DEGISTIRILEMEZ` | `denetim_log` üzerinde `UPDATE`/`DELETE`/`TRUNCATE` yasağı |
| `40P01` (`DeadlockDetected`) | Kilitlenme algılandı ve kurban hareket geri alındı |
| `40001` (`SerializationFailure`) | Eşzamanlı serileştirme çakışması, işlemin yinelenmesi gerekir |

## 6. Rol Bazlı Ekran Modülleri (`app/ekranlar/`)

1. **Giriş (`app/pencere/giris.py`):** Öğrenci / Akademisyen sekmesi, `fn_kimlik_dogrula` doğrulaması ve `OBS_DEMO=1` kipinde hızlı demo hesabı seçici.
2. **Öğrenci Ekranları (`app/ekranlar/ogrenci/`):**
   - `ana_sayfa.py`: Profil kartı, GNO/AKTS özetleri, dönem zaman çizelgesi ve ACID simülatörü erişimi.
   - `ders_secimi.py`: Açık şube listesi, haftalık ızgarada üzerine gelince (hover) saat ve çakışma önizlemesi, sepet yönetimi ve alternatif ders planı önerici.
   - `transkript.py`: Dönemlik not dökümü, bileşen kırılımı, PDF dışa aktarım ve 12 haneli SHA-256 belge doğrulama.
   - `mezuniyet.py` ve `onkosul_haritasi.py`: Gereksinim grubu denetimi, What-If müfredat karşılaştırması ve yakınlaştırılabilir önkoşul DAG haritası.
   - `kisisel_takvim.py`: Kimlik, danışman ve dönem kayıt takvimi bilgileri.
3. **Danışman Ekranları (`app/ekranlar/danisman/`):** `onay_kuyrugu.py` (tekil/toplu onay, gerekçeli ret, düşük GNO vurgusu) ve `risk_paneli.py` (danışan risk analizi ve mezuniyet denetimi).
4. **Öğretim Üyesi Ekranı (`app/ekranlar/ogretim_uyesi/panel.py`):** Değerlendirme bileşeni tanımlama, not girişi, ilan, gerekçeli düzeltme, gerekçeli not silme (`fn_not_sil`) ve yoklama kaydı.
5. **Sekreterlik Ekranı (`app/ekranlar/sekreter/panel.py`):** `daterange EXCLUDE` korumalı danışman atama ve danışmanlık geçerlilik geçmişi takibi.
6. **Yönetici ve Laboratuvar Ekranları (`app/ekranlar/yonetici/`, `app/ekranlar/laboratuvar/`):** Sistem parametreleri, SHA-256 denetim günlüğü doğrulama, silinen notu logdan geri alma (`fn_not_geri_al`), canlı öğrenci/akademisyen/ders/şube ekleme, ACID `SAVEPOINT`/`ROLLBACK` simülatörü ve 3 sekmeli eşzamanlılık/MVCC/deadlock laboratuvarı.
