"""Uygulama giriş noktası."""

from __future__ import annotations

import logging
from pathlib import Path
import sys

from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from app.cekirdek import Veritabani
from app.pencere import ROL_ADLARI, AnaPencere, GirisPenceresi
from app.tema import stil_uret

__all__ = ["ROL_ADLARI", "GirisPenceresi", "AnaPencere", "main"]


def _loglama_kur() -> None:
    log_dizin = Path(__file__).resolve().parent.parent / "logs"
    log_dizin.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=str(log_dizin / "obs.log"),
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def main():
    _loglama_kur()
    app = QApplication(sys.argv)
    app.setStyleSheet(stil_uret())
    db = Veritabani()
    try:
        dlg = GirisPenceresi(db)
    except Exception as e:
        logging.getLogger(__name__).exception("Veritabanı bağlantı hatası")
        QMessageBox.critical(None, "Veritabanı Bağlantı Hatası", str(e))
        sys.exit(1)

    if dlg.exec() == QDialog.Accepted:
        pencere = AnaPencere(db)
        pencere.show()
        sys.exit(app.exec())


if __name__ == "__main__":
    main()
