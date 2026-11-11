"""Açık ve koyu tema renk paletleri ile QSettings tema yönetimi."""

from __future__ import annotations

try:
    from PySide6.QtCore import QSettings
except ImportError:  # pragma: no cover
    QSettings = None

ACIK_PALET = {
    "tema": "acik",
    "zemin": "#F8FAFC",
    "metin": "#0F172A",
    "kart_zemin": "#FFFFFF",
    "ikincil_metin": "#475569",
    "kenarlik": "#E2E8F0",
    "tablo_izgara": "#EEF2F6",
    "tablo_baslik_zemin": "#F8FAFC",
    "secim_zemin": "#DBEAFE",
    "secili_zemin": "#DBEAFE",
    "secim_metin": "#12355B",
    "menu_zemin": "#12355B",
    "menu_profil_zemin": "#0D2744",
    "menu_metin": "#FFFFFF",
    "menu_hover": "#1B4979",
    "ust_cubuk": "#12355B",
    "ust_cubuk_metin": "#FFFFFF",
    "vurgu": "#2563EB",
    "vurgu_hover": "#1D4ED8",
    "vurgu_metin": "#FFFFFF",
    "basari_metin": "#15803D",
    "basari_zemin": "#DCFCE7",
    "uyari_metin": "#92400E",
    "uyari_zemin": "#FEF3C7",
    "hata_metin": "#B91C1C",
    "hata_zemin": "#FEE2E2",
    "zebra_zemin": "#F4F7FB",
    "ai_dugme": "#7C3AED",
    "ai_dugme_hover": "#6D28D9",
    "ai_dugme_metin": "#FFFFFF",
    "ai_rozet_metin": "#5B21B6",
    "ai_rozet_zemin": "#F5F3FF",
    "ai_kenar": "#C4B5FD",
}

KOYU_PALET = {
    "tema": "koyu",
    "zemin": "#0B1220",
    "metin": "#E5E7EB",
    "kart_zemin": "#111A2E",
    "ikincil_metin": "#94A3B8",
    "kenarlik": "#1E293B",
    "tablo_izgara": "#1E293B",
    "tablo_baslik_zemin": "#0F172A",
    "secim_zemin": "#1E3A8A",
    "secili_zemin": "#1E3A8A",
    "secim_metin": "#E5E7EB",
    "menu_zemin": "#080E1A",
    "menu_profil_zemin": "#050911",
    "menu_metin": "#E5E7EB",
    "menu_hover": "#1E293B",
    "ust_cubuk": "#1E3A8A",
    "ust_cubuk_metin": "#FFFFFF",
    "vurgu": "#60A5FA",
    "vurgu_hover": "#3B82F6",
    "vurgu_metin": "#0B1220",
    "basari_metin": "#4ADE80",
    "basari_zemin": "#064E3B",
    "uyari_metin": "#FBBF24",
    "uyari_zemin": "#451A03",
    "hata_metin": "#F87171",
    "hata_zemin": "#450A0A",
    "zebra_zemin": "#162038",
    "ai_dugme": "#A78BFA",
    "ai_dugme_hover": "#8B5CF6",
    "ai_dugme_metin": "#0B1220",
    "ai_rozet_metin": "#DDD6FE",
    "ai_rozet_zemin": "#2E1065",
    "ai_kenar": "#6D28D9",
}

_BELLEK_TEMA = "acik"


def tema_ayarlari():
    if QSettings is None:
        return None
    return QSettings("OBS", "OgrenciBilgiSistemi")


def aktif_tema_adi() -> str:
    ayar = tema_ayarlari()
    if ayar is None:
        return _BELLEK_TEMA
    return str(ayar.value("tema", "acik"))


def tema_kaydet(tema: str):
    global _BELLEK_TEMA
    secim = tema if tema in ("acik", "koyu") else "acik"
    _BELLEK_TEMA = secim
    ayar = tema_ayarlari()
    if ayar is not None:
        ayar.setValue("tema", secim)


def aktif_palet() -> dict:
    return KOYU_PALET if aktif_tema_adi() == "koyu" else ACIK_PALET
