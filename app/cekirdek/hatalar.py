"""PostgreSQL kural ve kısıt hatalarını Türkçe kullanıcı mesajlarına çevirir."""
from __future__ import annotations

import re

HATA_ACIKLAMALARI: dict[str, str] = {
    "ONKOSUL_EKSIK": "Bu dersin önkoşulu olan dersi henüz başarmadığınız için sepete ekleyemezsiniz.",
    "ONKOSUL_DONGUSU": "Önkoşul tanımı döngü oluşturuyor (A -> B -> A). İşlem reddedildi.",
    "CAKISMA": "Seçtiğiniz şubenin ders saatleri mevcut programınızdaki başka bir dersle çakışıyor.",
    "AKTS_ASIMI": "Dönemlik AKTS üst sınırınızı aşıyorsunuz.",
    "DONEM_KAPALI": "Bu dönem için ders kayıt / ekle-bırak takvim penceresi kapalıdır.",
    "GECERSIZ_GECIS": "Kayıt durumu bu aşamaya doğrudan geçirilemez (sepet -> onay_bekliyor -> onaylı).",
    "YETKISIZ": "Bu işlemi gerçekleştirme yetkiniz bulunmuyor.",
    "NOT_ILAN_EDILDI": "İlan edilmiş not doğrudan değiştirilemez. 'Gerekçeli Not Düzelt' işlemini kullanın.",
    "GEREKCE_ZORUNLU": "Bu işlem için geçerli bir gerekçe girilmesi zorunludur.",
    "AGIRLIK_TOPLAMI": "Şube değerlendirme bileşenlerinin ağırlık toplamı tam 100 olmalıdır.",
    "NOT_EKSIK": "Tüm bileşen notları girilip ilan edilmeden harf notu hesaplanamaz.",
    "MUFREDAT_DISI": "Bu ders kendi müfredatınızda yer almıyor.",
    "DENETIM_LOGU_DEGISTIRILEMEZ": "Denetim logu kayıtları değiştirilemez ve silinemez.",
    "PLAN_KURULAMADI": "Verilen AKTS limiti tek bir dersi bile almaya yetmiyor.",
    "OGRENCI_BULUNAMADI": "Belirtilen öğrenci kaydı bulunamadı.",
    "ux_kayit_aktif": "Bu derse bu dönemde zaten aktif bir kaydınız veya sepette şubeniz bulunuyor.",
}

HATA_SABLONLARI: dict[str, str] = {
    "AKTS_ASIMI": "AKTS sınırınızı ({limit}) aşıyorsunuz: seçilen toplam {toplam} AKTS.",
    "ONKOSUL_EKSIK": "{ders} için önce {onkosul} dersini en az {harf} ile geçmelisiniz.",
    "CAKISMA": "{ders}, {gun} {saat}. saatte {diger} ile çakışıyor.",
    "BOS_SEPET": "Sepetiniz boş. Sol listeden uygun bir şubeyi sepete ekleyebilirsiniz.",
}


def hata_coz(exc: Exception, baglam: dict | None = None) -> str:
    """PostgreSQL hata nesnesini okunaklı Türkçe açıklamaya dönüştürür."""
    baglam = baglam or {}
    diag = getattr(exc, "diag", None)
    parcalar = [str(exc)]
    if diag is not None:
        for attr in ("message_primary", "message_detail", "message_hint", "constraint_name"):
            deger = getattr(diag, attr, None)
            if deger:
                parcalar.append(str(deger))
    ham = " | ".join(parcalar)

    if "AKTS_ASIMI" in ham:
        eslesme = re.search(r"AKTS_ASIMI:\s*(\d+)\s*\+\s*(\d+)\s*>\s*limit\s*(\d+)", ham)
        if eslesme:
            toplam = int(eslesme.group(1)) + int(eslesme.group(2))
            limit = int(eslesme.group(3))
            return HATA_SABLONLARI["AKTS_ASIMI"].format(limit=limit, toplam=toplam)
        if "limit" in baglam and "toplam" in baglam:
            return HATA_SABLONLARI["AKTS_ASIMI"].format(limit=baglam["limit"], toplam=baglam["toplam"])
        return HATA_ACIKLAMALARI["AKTS_ASIMI"]

    if "ONKOSUL_EKSIK" in ham:
        kodlar = re.findall(r"\b([A-ZÇĞİÖŞÜ]{2,4}\d{3})\b", ham)
        ders = baglam.get("ders") or "Seçilen ders"
        if "onkosul" in baglam:
            onkosul = baglam["onkosul"]
        elif len(kodlar) >= 2 and "ders" not in baglam:
            ders, onkosul = kodlar[0], kodlar[1]
        elif kodlar:
            onkosul = ", ".join(dict.fromkeys(kodlar))
        else:
            onkosul = "önkoşul"
        harf = baglam.get("harf") or "DD"
        return HATA_SABLONLARI["ONKOSUL_EKSIK"].format(ders=ders, onkosul=onkosul, harf=harf)

    if "CAKISMA" in ham:
        if all(k in baglam for k in ("ders", "gun", "saat", "diger")):
            return HATA_SABLONLARI["CAKISMA"].format(**baglam)
        kodlar = re.findall(r"\b([A-ZÇĞİÖŞÜ]{2,4}\d{3})\b", ham)
        if len(kodlar) >= 2:
            return f"{kodlar[0]} dersi, mevcut programınızdaki {kodlar[1]} dersi ile aynı gün/saatte çakışıyor."

    for kod, aciklama in HATA_ACIKLAMALARI.items():
        if kod in ham:
            return aciklama
    return f"Veritabanı kuralı işlemi engelledi:\n{str(exc).splitlines()[0]}"
