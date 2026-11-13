"""Öğrenci portalı ekran modülleri."""

from app.ekranlar.ogrenci.ana_sayfa import OgrenciAnaSayfa
from app.ekranlar.ogrenci.ders_secimi import OgrenciDersSecimi
from app.ekranlar.ogrenci.kisisel_takvim import OgrenciKisiselVeTakvim
from app.ekranlar.ogrenci.mezuniyet import OgrenciMezuniyetSimulasyon
from app.ekranlar.ogrenci.onkosul_haritasi import (
    DersDugumuItem,
    OnkosulHaritasiWidget,
)
from app.ekranlar.ogrenci.transkript import OgrenciNotlarTranskript

__all__ = [
    "OgrenciAnaSayfa",
    "OgrenciDersSecimi",
    "OgrenciKisiselVeTakvim",
    "OgrenciNotlarTranskript",
    "OgrenciMezuniyetSimulasyon",
    "DersDugumuItem",
    "OnkosulHaritasiWidget",
]
