"""AI bileşenleri için ortak görsel kimlik, rozet ve kontrast yardımcıları."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QWidget

from app.tema import ACIK_PALET, KOYU_PALET, kontrast_orani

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


def ai_kontrast_raporu() -> dict[str, dict[str, float | bool]]:
    """AI görsel kimlik renk çiftlerinin WCAG 2.x AA (4.5:1) kontrast denetimini döndürür."""
    ciftler = {
        "acik_dugme": (ACIK_PALET["ai_dugme_metin"], ACIK_PALET["ai_dugme"]),
        "acik_rozet": (ACIK_PALET["ai_rozet_metin"], ACIK_PALET["ai_rozet_zemin"]),
        "koyu_rozet": (KOYU_PALET["ai_rozet_metin"], KOYU_PALET["ai_rozet_zemin"]),
    }
    rapor: dict[str, dict[str, float | bool]] = {}
    for ad, (fg, bg) in ciftler.items():
        oran = round(kontrast_orani(fg, bg), 1)
        rapor[ad] = {
            "oran": oran,
            "wcag_aa": oran >= 4.5,
        }
    return rapor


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


def ai_baslik_satiri(
    baslik: str,
    model: str = VARSAYILAN_MODEL_SURUM,
    guven: int | float | None = None,
    demo_goster: bool = True,
    parent: QWidget | None = None,
) -> tuple[QWidget, AIRozet]:
    """Başlık, AIRozet ve AIDemoEtiket içeren üst şerit bileşeni döndürür."""
    kapsayici = QWidget(parent)
    yerlesim = QHBoxLayout(kapsayici)
    yerlesim.setContentsMargins(0, 0, 0, 0)
    yerlesim.setSpacing(8)

    lbl_baslik = QLabel(f"<b>{baslik}</b>")
    yerlesim.addWidget(lbl_baslik)

    rozet = AIRozet(model=model, guven=guven, parent=kapsayici)
    yerlesim.addWidget(rozet)

    if demo_goster:
        yerlesim.addWidget(AIDemoEtiket(parent=kapsayici))

    yerlesim.addStretch()
    return kapsayici, rozet
