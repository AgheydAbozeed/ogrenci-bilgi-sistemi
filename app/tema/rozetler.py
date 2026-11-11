"""Ders kaydı durum rozetleri ve AKTS yük çubuğu kuralları."""

from __future__ import annotations

from app.tema.palet import aktif_palet, aktif_tema_adi

DURUM_ROZETLERI = {
    "alinabilir": {
        "metin": "Alınabilir",
        "ikon": "✔",
        "fg": "#15803D",
        "bg": "#DCFCE7",
        "koyu_fg": "#4ADE80",
        "koyu_bg": "#064E3B",
    },
    "sepette": {
        "metin": "Sepette",
        "ikon": "•",
        "fg": "#2563EB",
        "bg": "#DBEAFE",
        "koyu_fg": "#60A5FA",
        "koyu_bg": "#1E3A8A",
    },
    "sepet": {
        "metin": "Sepette",
        "ikon": "•",
        "fg": "#2563EB",
        "bg": "#DBEAFE",
        "koyu_fg": "#60A5FA",
        "koyu_bg": "#1E3A8A",
    },
    "kayitli": {
        "metin": "Kayıtlı",
        "ikon": "✔",
        "fg": "#FFFFFF",
        "bg": "#15803D",
        "koyu_fg": "#0B1220",
        "koyu_bg": "#4ADE80",
    },
    "onayli": {
        "metin": "Kayıtlı (Onaylı)",
        "ikon": "✔",
        "fg": "#FFFFFF",
        "bg": "#15803D",
        "koyu_fg": "#0B1220",
        "koyu_bg": "#4ADE80",
    },
    "onay_bekliyor": {
        "metin": "Onay Bekliyor",
        "ikon": "◷",
        "fg": "#92400E",
        "bg": "#FEF3C7",
        "koyu_fg": "#FBBF24",
        "koyu_bg": "#451A03",
    },
    "reddedildi": {
        "metin": "Reddedildi",
        "ikon": "✖",
        "fg": "#B91C1C",
        "bg": "#FEE2E2",
        "koyu_fg": "#F87171",
        "koyu_bg": "#450A0A",
    },
    "onkosul_eksik": {
        "metin": "Önkoşul Eksik",
        "ikon": "⊘",
        "fg": "#B91C1C",
        "bg": "#FEE2E2",
        "koyu_fg": "#F87171",
        "koyu_bg": "#450A0A",
    },
    "cakisiyor": {
        "metin": "Saat Çakışıyor",
        "ikon": "✖",
        "fg": "#B91C1C",
        "bg": "#FEE2E2",
        "koyu_fg": "#F87171",
        "koyu_bg": "#450A0A",
    },
    "kontenjan_dolu": {
        "metin": "Kontenjan Dolu",
        "ikon": "✖",
        "fg": "#B91C1C",
        "bg": "#FEE2E2",
        "koyu_fg": "#F87171",
        "koyu_bg": "#450A0A",
    },
    "gecildi": {
        "metin": "Geçildi",
        "ikon": "—",
        "fg": "#475569",
        "bg": "#F1F5F9",
        "koyu_fg": "#94A3B8",
        "koyu_bg": "#1E293B",
    },
    "birakti": {
        "metin": "Bırakıldı",
        "ikon": "—",
        "fg": "#475569",
        "bg": "#F1F5F9",
        "koyu_fg": "#94A3B8",
        "koyu_bg": "#1E293B",
    },
}

BOS_DURUM_MESAJLARI = {
    "sepet": "Henüz ders eklemediniz. Soldaki listeden 'Sepete Ekle' ile başlayabilirsiniz.",
    "onay_kuyrugu": "Şu anda onay bekleyen ders seçimi bulunmuyor.",
    "notlar": "Bu dönem için henüz ilan edilmiş sınav veya ödev notu bulunmuyor.",
    "transkript": "Henüz tamamlanmış dönem kaydı bulunmuyor.",
    "genel": "Gösterilecek kayıt bulunamadı.",
}


def bos_durum_mesaji(anahtar: str = "genel") -> str:
    return BOS_DURUM_MESAJLARI.get(anahtar, BOS_DURUM_MESAJLARI["genel"])


def akts_cubuk_kurali(toplam_akts: int, sinir_akts: int) -> tuple[str, str, str]:
    """
    AKTS çubuğu renk kuralı hesaplayıcısı:
    - Oran < 0.80 (%80 altı): Mavi
    - 0.80 <= Oran <= 1.00 (%80-100): Sarı
    - Oran > 1.00 (%100 üstü): Kırmızı (örn. '36 / 30, sınırı aşıyor')
    Döndürür: (metin_rengi_hex, zemin_rengi_hex, durum_etiketi)
    """
    p = aktif_palet()
    sinir = max(1, sinir_akts)
    oran = toplam_akts / sinir
    if oran > 1.0:
        return (p["hata_metin"], p["hata_zemin"], f"{toplam_akts} / {sinir_akts} AKTS - Sınırı aşıyor")
    elif oran >= 0.8:
        return (p["uyari_metin"], p["uyari_zemin"], f"{toplam_akts} / {sinir_akts} AKTS - Sınıra yakın")
    else:
        fg = "#60A5FA" if p["tema"] == "koyu" else "#2563EB"
        return (fg, p["secim_zemin"], f"{toplam_akts} / {sinir_akts} AKTS - Uygun")


def rozet_formatla(durum_kodu: str, neden: str | None = None) -> tuple[str, str, str]:
    """Durum koduna göre (bg_hex, fg_hex, 'İkon Metin (Neden)') döndürür."""
    koyu = aktif_tema_adi() == "koyu"
    bilgi = DURUM_ROZETLERI.get(
        durum_kodu,
        {
            "metin": durum_kodu,
            "ikon": "•",
            "fg": "#0F172A",
            "bg": "#F8FAFC",
            "koyu_fg": "#E5E7EB",
            "koyu_bg": "#111A2E",
        },
    )
    fg = bilgi["koyu_fg"] if koyu else bilgi["fg"]
    bg = bilgi["koyu_bg"] if koyu else bilgi["bg"]
    etiket = f"{bilgi['ikon']}  {bilgi['metin']}"
    if neden:
        etiket += f" ({neden})"
    return bg, fg, etiket
