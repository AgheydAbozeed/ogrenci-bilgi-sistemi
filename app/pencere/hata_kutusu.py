"""Arayüz katmanı için standart veritabanı hata iletişim kutusu."""
from __future__ import annotations

from PySide6.QtWidgets import QMessageBox

from app.cekirdek.hatalar import hata_coz


def hata_goster(ebeveyn, baslik: str, exc: Exception, baglam: dict | None = None) -> None:
    kullanici_mesaji = hata_coz(exc, baglam)
    kutu = QMessageBox(ebeveyn)
    kutu.setIcon(QMessageBox.Warning)
    kutu.setWindowTitle(baslik)
    kutu.setText(kullanici_mesaji)
    kutu.setInformativeText(
        "Teknik veritabanı hata mesajını görmek için 'Ayrıntıları Göster' düğmesine tıklayabilirsiniz."
    )
    kutu.setDetailedText(str(exc))
    kutu.exec()
