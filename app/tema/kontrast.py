"""WCAG 2.x AA renk kontrast hesaplaması."""

from __future__ import annotations

from app.tema.palet import ACIK_PALET, KOYU_PALET


def bagil_parlaklik(hex_kod: str) -> float:
    """WCAG 2.x bağıl parlaklık (relative luminance) formülü."""
    h = hex_kod.lstrip("#")
    if len(h) != 6:
        return 0.0
    r, g, b = (int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))
    kanallar = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    return 0.2126 * kanallar[0] + 0.7152 * kanallar[1] + 0.0722 * kanallar[2]


def kontrast_orani(on_plan_hex: str, zemin_hex: str) -> float:
    """WCAG 2.x kontrast oranı hesaplayıcısı (AA eşiği normal metin için 4.5:1)."""
    l1 = bagil_parlaklik(on_plan_hex)
    l2 = bagil_parlaklik(zemin_hex)
    parlak, koyu = max(l1, l2), min(l1, l2)
    return (parlak + 0.05) / (koyu + 0.05)


def tum_palet_kontrast_raporu() -> list[dict]:
    """Açık ve koyu temadaki tüm ana metin/zemin çiftlerinin WCAG AA (4.5:1) uyumunu denetler."""
    ciftler = [
        ("Açık: Ana Metin / Zemin", ACIK_PALET["metin"], ACIK_PALET["zemin"]),
        ("Açık: Ana Metin / Kart", ACIK_PALET["metin"], ACIK_PALET["kart_zemin"]),
        ("Açık: İkincil Metin / Kart", ACIK_PALET["ikincil_metin"], ACIK_PALET["kart_zemin"]),
        ("Açık: Vurgu Düğme", ACIK_PALET["vurgu_metin"], ACIK_PALET["vurgu"]),
        ("Açık: Başarı Rozet", ACIK_PALET["basari_metin"], ACIK_PALET["basari_zemin"]),
        ("Açık: Uyarı Rozet", ACIK_PALET["uyari_metin"], ACIK_PALET["uyari_zemin"]),
        ("Açık: Hata Rozet", ACIK_PALET["hata_metin"], ACIK_PALET["hata_zemin"]),
        ("Açık: AI Düğme", ACIK_PALET["ai_dugme_metin"], ACIK_PALET["ai_dugme"]),
        ("Açık: AI Rozet", ACIK_PALET["ai_rozet_metin"], ACIK_PALET["ai_rozet_zemin"]),
        ("Koyu: Ana Metin / Zemin", KOYU_PALET["metin"], KOYU_PALET["zemin"]),
        ("Koyu: Ana Metin / Kart", KOYU_PALET["metin"], KOYU_PALET["kart_zemin"]),
        ("Koyu: İkincil Metin / Kart", KOYU_PALET["ikincil_metin"], KOYU_PALET["kart_zemin"]),
        ("Koyu: Vurgu Düğme", KOYU_PALET["vurgu_metin"], KOYU_PALET["vurgu"]),
        ("Koyu: Başarı Metin", KOYU_PALET["basari_metin"], KOYU_PALET["basari_zemin"]),
        ("Koyu: Uyarı Metin", KOYU_PALET["uyari_metin"], KOYU_PALET["uyari_zemin"]),
        ("Koyu: Hata Metin", KOYU_PALET["hata_metin"], KOYU_PALET["hata_zemin"]),
        ("Koyu: AI Düğme", KOYU_PALET["ai_dugme_metin"], KOYU_PALET["ai_dugme"]),
        ("Koyu: AI Rozet", KOYU_PALET["ai_rozet_metin"], KOYU_PALET["ai_rozet_zemin"]),
    ]
    sonuclar = []
    for ad, fg, bg in ciftler:
        oran = round(kontrast_orani(fg, bg), 2)
        sonuclar.append({"ad": ad, "fg": fg, "bg": bg, "oran": oran, "gecer_mi": oran >= 4.5})
    return sonuclar
