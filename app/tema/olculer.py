"""Tipografi, boşluk ve yerleşim sabitleri."""

from __future__ import annotations

BOSLUK_OLCEGI = {
    "xs": 4,
    "sm": 8,
    "md": 12,
    "lg": 16,
    "xl": 24,
    "2xl": 32,
}

KOSE_OLCEGI = {
    "rozet": 4,
    "dugme": 6,
    "kart": 8,
    "modal": 12,
}

YAZI_OLCEGI = {
    "baslik_1": {"boyut_px": 24, "boyut_pt": 18, "agirlik": 600, "satir_yuksekligi": 1.3},
    "baslik_2": {"boyut_px": 18, "boyut_pt": 14, "agirlik": 600, "satir_yuksekligi": 1.35},
    "baslik_3": {"boyut_px": 15, "boyut_pt": 12, "agirlik": 600, "satir_yuksekligi": 1.4},
    "govde": {"boyut_px": 13, "boyut_pt": 10, "agirlik": 400, "satir_yuksekligi": 1.5},
    "yardimci": {"boyut_px": 12, "boyut_pt": 9, "agirlik": 400, "satir_yuksekligi": 1.4},
    "kod": {
        "boyut_px": 12,
        "boyut_pt": 9,
        "agirlik": 500,
        "ailesi": '"JetBrains Mono", "SF Mono", Menlo, Consolas, monospace',
    },
}

OLCULER = {
    "yazi_yardimci_pt": 9,
    "yazi_govde_pt": 10,
    "yazi_baslik3_pt": 12,
    "yazi_baslik2_pt": 14,
    "yazi_baslik1_pt": 18,
    "yazi_tipi": '"Helvetica Neue", "Segoe UI", Roboto, Arial, sans-serif',
    "kod_yazi_tipi": '"JetBrains Mono", "SF Mono", Menlo, Consolas, monospace',
    "bosluk_1": 4,
    "bosluk_2": 8,
    "bosluk_3": 12,
    "bosluk_4": 16,
    "bosluk_5": 24,
    "bosluk_6": 32,
    "rozet_yaricap": 4,
    "kart_yaricap": 8,
    "dugme_yaricap": 6,
    "modal_yaricap": 12,
    "menu_genislik": 232,
    "tablo_satir_yukseklik": 36,
    "asgari_pencere_genislik": 1100,
    "asgari_pencere_yukseklik": 700,
    "gecis_kisa_ms": 150,
    "gecis_uzun_ms": 200,
}
