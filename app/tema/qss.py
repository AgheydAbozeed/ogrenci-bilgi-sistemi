"""Uygulama geneli Qt StyleSheet (QSS) tanımları."""

from __future__ import annotations

from app.tema.olculer import OLCULER
from app.tema.palet import ACIK_PALET, KOYU_PALET, aktif_tema_adi


def stil_uret(tema: str | None = None) -> str:
    p = KOYU_PALET if (tema or aktif_tema_adi()) == "koyu" else ACIK_PALET
    return f"""
QMainWindow, QDialog {{
    background-color: {p['zemin']};
    font-family: {OLCULER['yazi_tipi']};
    font-size: {OLCULER['yazi_govde_pt']}pt;
    color: {p['metin']};
}}
QWidget {{
    font-family: {OLCULER['yazi_tipi']};
    font-size: {OLCULER['yazi_govde_pt']}pt;
    color: {p['metin']};
}}
#UstCubuk {{
    background-color: {p['kart_zemin']};
    border-bottom: 1px solid {p['kenarlik']};
}}
#SolMenu {{
    background-color: {p['menu_zemin']};
    border: none;
}}
#SolMenuProfil {{
    background-color: {p['menu_profil_zemin']};
    border-bottom: 1px solid #1E3A5F;
}}
#SolMenu QPushButton {{
    text-align: left;
    padding: 12px 16px;
    border: none;
    color: {p['menu_metin']};
    font-size: {OLCULER['yazi_govde_pt']}pt;
    font-weight: 500;
    background-color: transparent;
    border-radius: 0px;
}}
#SolMenu QPushButton:hover {{
    background-color: {p['menu_hover']};
    color: #FFFFFF;
}}
#SolMenu QPushButton[secili="true"] {{
    background-color: {p['zemin']};
    color: {p['vurgu']};
    font-weight: 700;
    border-left: 4px solid {p['vurgu']};
}}
QFrame#PortalKart, QFrame#Kart {{
    background-color: {p['kart_zemin']};
    border: 1px solid {p['kenarlik']};
    border-radius: {OLCULER['kart_yaricap']}px;
}}
QFrame#MetrikKutu {{
    background-color: {p['kart_zemin']};
    border: 1px solid {p['kenarlik']};
    border-radius: {OLCULER['kart_yaricap']}px;
}}
QFrame#HizmetKart {{
    background-color: {p['kart_zemin']};
    border: 1px solid {p['kenarlik']};
    border-radius: {OLCULER['kart_yaricap']}px;
}}
QFrame#HizmetKart:hover {{
    border: 1px solid {p['vurgu']};
    background-color: {p['zebra_zemin']};
}}
QPushButton#HizliIslemBtn {{
    background-color: {p['kart_zemin']};
    border: 1px solid {p['kenarlik']};
    border-radius: {OLCULER['dugme_yaricap']}px;
    padding: 12px 16px;
    text-align: left;
    font-weight: 700;
    color: {p['metin']};
    font-size: {OLCULER['yazi_govde_pt']}pt;
}}
QPushButton#HizliIslemBtn:hover {{
    border: 1px solid {p['vurgu']};
    background-color: {p['zebra_zemin']};
}}
QLabel#BolumBaslik {{
    color: {p['vurgu']};
    font-size: {OLCULER['yazi_baslik2_pt']}pt;
    font-weight: 700;
}}
QLabel#SayfaBaslik {{
    color: {p['metin']};
    font-size: {OLCULER['yazi_baslik2_pt']}pt;
    font-weight: 700;
}}
QLabel#AnaBaslik {{
    color: {p['metin']};
    font-size: {OLCULER['yazi_baslik1_pt']}pt;
    font-weight: 800;
}}
QLabel#AltBaslik {{
    color: {p['ikincil_metin']};
    font-size: {OLCULER['yazi_baslik3_pt']}pt;
    font-weight: 600;
}}
QPushButton#BirincilBtn {{
    background-color: #2563EB;
    color: #FFFFFF;
    border: none;
    border-radius: {OLCULER['dugme_yaricap']}px;
    padding: 6px 14px;
    font-weight: 600;
}}
QPushButton#BirincilBtn:hover {{
    background-color: #1D4ED8;
}}
QPushButton#BirincilBtn:disabled {{
    background-color: {p['kenarlik']};
    color: {p['ikincil_metin']};
}}
QPushButton#TehlikeBtn {{
    background-color: #B91C1C;
    color: #FFFFFF;
    border: none;
    border-radius: {OLCULER['dugme_yaricap']}px;
    padding: 6px 12px;
    font-weight: 600;
}}
QPushButton#TehlikeBtn:hover {{
    background-color: #991B1B;
}}
QPushButton#IkincilBtn, QPushButton#UstBarBtn {{
    background-color: {p['kart_zemin']};
    color: {p['metin']};
    border: 1px solid {p['kenarlik']};
    border-radius: {OLCULER['dugme_yaricap']}px;
    padding: 6px 12px;
    font-weight: 600;
}}
QPushButton#IkincilBtn:hover, QPushButton#UstBarBtn:hover {{
    border: 1px solid {p['vurgu']};
    background-color: {p['zebra_zemin']};
}}
QPushButton#AIDugme {{
    background-color: {p['ai_dugme']};
    color: {p['ai_dugme_metin']};
    border: none;
    border-radius: {OLCULER['dugme_yaricap']}px;
    padding: 6px 14px;
    font-weight: 700;
}}
QPushButton#AIDugme:hover {{
    background-color: {p['ai_dugme_hover']};
}}
QPushButton#AIDugme:disabled {{
    background-color: {p['kenarlik']};
    color: {p['ikincil_metin']};
}}
QLabel#AIRozet {{
    background-color: {p['ai_rozet_zemin']};
    color: {p['ai_rozet_metin']};
    border: 1px solid {p['ai_kenar']};
    border-radius: 9px;
    padding: 2px 9px;
    font-weight: 700;
    font-size: 8.5pt;
}}
QLabel#AIDemoEtiket {{
    background-color: {p['uyari_zemin']};
    color: {p['uyari_metin']};
    border: 1px solid {p['kenarlik']};
    border-radius: 9px;
    padding: 2px 8px;
    font-weight: 700;
    font-size: 8pt;
}}
QFrame#AIKart {{
    background-color: {p['kart_zemin']};
    border: 1px solid {p['ai_kenar']};
    border-radius: {OLCULER['kart_yaricap']}px;
}}
QLineEdit, QComboBox, QSpinBox {{
    background-color: {p['kart_zemin']};
    color: {p['metin']};
    border: 1px solid {p['kenarlik']};
    border-radius: {OLCULER['dugme_yaricap']}px;
    padding: 5px 10px;
}}
QLineEdit:focus, QSpinBox:focus {{
    border: 1.5px solid {p['vurgu']};
}}
QTableWidget {{
    background-color: {p['kart_zemin']};
    color: {p['metin']};
    border: 1px solid {p['kenarlik']};
    border-radius: {OLCULER['dugme_yaricap']}px;
    gridline-color: {p['tablo_izgara']};
    selection-background-color: {p['secim_zemin']};
    selection-color: {p['secim_metin']};
}}
QHeaderView::section {{
    background-color: {p['tablo_baslik_zemin']};
    color: {p['ikincil_metin']};
    font-weight: 700;
    padding: 8px;
    border: none;
    border-bottom: 1px solid {p['kenarlik']};
    border-right: 1px solid {p['tablo_izgara']};
}}
QTabWidget::pane {{
    border: 1px solid {p['kenarlik']};
    border-radius: {OLCULER['kart_yaricap']}px;
    background-color: {p['kart_zemin']};
}}
QTabBar::tab {{
    background-color: {p['tablo_baslik_zemin']};
    color: {p['ikincil_metin']};
    padding: 8px 16px;
    border: 1px solid {p['kenarlik']};
    border-bottom: none;
    border-top-left-radius: {OLCULER['dugme_yaricap']}px;
    border-top-right-radius: {OLCULER['dugme_yaricap']}px;
    font-weight: 600;
}}
QTabBar::tab:selected {{
    background-color: {p['kart_zemin']};
    color: {p['vurgu']};
    font-weight: 700;
}}
QDockWidget {{
    font-weight: 700;
    color: {p['metin']};
}}
QDockWidget::title {{
    background-color: {p['kart_zemin']};
    padding: 8px 12px;
    border-bottom: 1px solid {p['kenarlik']};
}}
"""


OBS_STIL = stil_uret()
