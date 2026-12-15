"""AI bileşenleri için ortak görsel kimlik ve rozet bileşenleri."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QPushButton, QSizePolicy, QWidget

VARSAYILAN_MODEL_SURUM = "model v1"


def ai_rozet_metni(
    model: str = VARSAYILAN_MODEL_SURUM,
    guven: int | float | None = None,
) -> str:
    """'AI - model v1' biçiminde standart model rozet metni üretir."""
    temiz_model = (model or VARSAYILAN_MODEL_SURUM).strip()
    if len(temiz_model) > 12:
        temiz_model = VARSAYILAN_MODEL_SURUM
    metin = f"AI - {temiz_model}"
    if guven is not None:
        yuzde = max(0, min(100, int(round(float(guven)))))
        metin += f" - karar marjı %{yuzde}"
    return metin


class AIRozet(QLabel):
    """AI çıktısının yanında gösterilen model sürümü ve güven rozeti."""

    def __init__(
        self,
        model: str = VARSAYILAN_MODEL_SURUM,
        guven: int | float | None = None,
        parent: QWidget | None = None,
    ):
        super().__init__(ai_rozet_metni(model, guven), parent)
        self.setObjectName("AIRozet")
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.setAlignment(Qt.AlignCenter)
        self.setToolTip(
            "Bu çıktı öneri amacıyla üretilmiştir; "
            "nihai karar veritabanı kurallarına ve danışmana aittir."
        )
        self._boyut_guncelle()

    def _boyut_guncelle(self):
        genislik = self.fontMetrics().horizontalAdvance(self.text()) + 22
        self.setMinimumWidth(genislik)
        self.setFixedHeight(24)

    def guncelle(
        self,
        model: str = VARSAYILAN_MODEL_SURUM,
        guven: int | float | None = None,
    ):
        self.setText(ai_rozet_metni(model, guven))
        self._boyut_guncelle()


class AIDemoEtiket(QLabel):
    """Sentetik veri uyarısı için eklenen 'demo verisi' etiketi."""

    def __init__(self, metin: str = "demo verisi", parent: QWidget | None = None):
        super().__init__(metin, parent)
        self.setObjectName("AIDemoEtiket")
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.setAlignment(Qt.AlignCenter)
        self.setToolTip(
            "Veriler sentetiktir (demo verisi). AI yalnızca öneri sunar, "
            "otomatik akademik karar vermez."
        )
        genislik = self.fontMetrics().horizontalAdvance(metin) + 20
        self.setMinimumWidth(genislik)
        self.setFixedHeight(24)


class AIDugme(QPushButton):
    """AI eylem düğmesi."""

    def __init__(self, metin: str, parent: QWidget | None = None):
        etiket = metin.strip()
        super().__init__(etiket, parent)
        self.setObjectName("AIDugme")
        self.setCursor(Qt.PointingHandCursor)
