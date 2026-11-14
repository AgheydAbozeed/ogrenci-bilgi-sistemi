"""İnteraktif önkoşul DAG haritası (QGraphicsScene tabanlı ders bağımlılık grafiği)."""

from __future__ import annotations

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QGraphicsRectItem,
    QGraphicsScene,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.bilesenler import YaklasimGraphicsView
from app.cekirdek import HATA_SABLONLARI, Veritabani
from app.tema import aktif_palet


class DersDugumuItem(QGraphicsRectItem):
    """
    Önkoşul Haritası (QGraphicsScene) üzerindeki 120×44 px ders düğümü.
    Tıklanınca eksik önkoşul zincirini vurgular.
    """

    def __init__(self, ders_id: int, kod: str, ad: str, durum: str, x: float, y: float, tiklama_cb):
        super().__init__(0, 0, 120, 44)
        self.setPos(x, y)
        self.ders_id = ders_id
        self.kod = kod
        self.ad = ad
        self.durum = durum  # 'gecildi', 'alinabilir', 'kilitli'
        self.tiklama_cb = tiklama_cb
        self.vurgulu = False
        self.secili = False
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(f"{kod} — {ad}\nDurum: {durum.upper()}\n(Eksik önkoşul zincirini görmek için tıklayın)")

    def paint(self, painter: QPainter, option, widget=None):
        painter.setRenderHint(QPainter.Antialiasing)
        r = self.rect()
        p = aktif_palet()

        if self.vurgulu:
            bg = QColor(p["hata_zemin"])
            border = QColor(p["hata_metin"])
            fg = QColor(p["hata_metin"])
            kalinlik = 3.0
            ikon = "⊘"
        elif self.durum == "gecildi":
            bg = QColor(p["basari_zemin"])
            border = QColor(p["basari_metin"])
            fg = QColor(p["basari_metin"])
            kalinlik = 2.0
            ikon = "✔"
        elif self.durum == "alinabilir":
            bg = QColor(p["kart_zemin"])
            border = QColor(p["vurgu"])
            fg = QColor(p["vurgu"])
            kalinlik = 2.5
            ikon = "○"
        else:
            bg = QColor(p["zebra_zemin"])
            border = QColor(p["kenarlik"])
            fg = QColor(p["ikincil_metin"])
            kalinlik = 1.5
            ikon = "⊘"

        if self.secili:
            kalinlik = 3.5

        painter.setBrush(QBrush(bg))
        painter.setPen(QPen(border, kalinlik))
        painter.drawRoundedRect(r, 8, 8)

        f_kod = QFont()
        f_kod.setPointSize(9)
        f_kod.setBold(True)
        painter.setFont(f_kod)
        painter.setPen(fg)
        painter.drawText(r.adjusted(6, 4, -6, -20), Qt.AlignCenter, f"{ikon} {self.kod}")

        f_ad = QFont()
        f_ad.setPointSize(7)
        painter.setFont(f_ad)
        painter.setPen(QColor(p["metin"]) if self.durum != "kilitli" else QColor(p["ikincil_metin"]))
        kisa_ad = self.ad if len(self.ad) <= 18 else self.ad[:16] + "…"
        painter.drawText(r.adjusted(4, 22, -4, -4), Qt.AlignCenter, kisa_ad)

    def mousePressEvent(self, event):
        if self.tiklama_cb:
            self.tiklama_cb(self.ders_id)
        super().mousePressEvent(event)


class OnkosulHaritasiWidget(QWidget):
    """Önkoşul zinciri ve kritik yolu gösteren etkileşimli graf bileşeni."""

    DUGUM_GEN = 120
    DUGUM_YUK = 44
    YATAY_BOSLUK = 80
    DIKEY_BOSLUK = 28

    def __init__(self, db: Veritabani):
        super().__init__()
        self.db = db
        self.dersler: dict[int, dict] = {}
        self.onkosullar: list[dict] = []
        self.dugum_itemler: dict[int, DersDugumuItem] = {}
        self.kritik_kenarlar: set[tuple[int, int]] = set()
        self.secili_ders_id: int | None = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        ust = QHBoxLayout()
        ust.setSpacing(6)
        self.lejant_etiketleri = []
        for metin in [
            "✔ Geçilen",
            "○ Alınabilir",
            "⊘ Kilitli",
            "✖ Eksik Zincir",
        ]:
            lbl = QLabel(metin)
            ust.addWidget(lbl)
            self.lejant_etiketleri.append(lbl)

        self.lbl_kritik = QLabel("━━ Kritik Yol")
        ust.addWidget(self.lbl_kritik)
        ust.addStretch()

        btn_yakin = QPushButton("+")
        btn_yakin.setObjectName("IkincilBtn")
        btn_yakin.setFixedWidth(32)
        btn_yakin.setToolTip("Yakınlaştır")
        btn_yakin.clicked.connect(lambda: self.view.scale(1.2, 1.2))
        ust.addWidget(btn_yakin)

        btn_uzak = QPushButton("−")
        btn_uzak.setObjectName("IkincilBtn")
        btn_uzak.setFixedWidth(32)
        btn_uzak.setToolTip("Uzaklaştır")
        btn_uzak.clicked.connect(lambda: self.view.scale(1 / 1.2, 1 / 1.2))
        ust.addWidget(btn_uzak)

        btn_sigdir = QPushButton("Ekrana Sığdır")
        btn_sigdir.setObjectName("IkincilBtn")
        btn_sigdir.setToolTip("Tüm önkoşul grafiğini görünür alana sığdır")
        btn_sigdir.clicked.connect(self.ekrana_sigdir)
        ust.addWidget(btn_sigdir)

        btn_sifirla = QPushButton("Vurguyu Temizle")
        btn_sifirla.setObjectName("IkincilBtn")
        btn_sifirla.clicked.connect(lambda: self.dugum_tiklandi(None))
        ust.addWidget(btn_sifirla)
        lay.addLayout(ust)

        self.scene = QGraphicsScene(self)
        self.view = YaklasimGraphicsView(self.scene, self)
        self.view.setMinimumHeight(290)
        lay.addWidget(self.view, 1)

        self.lbl_etkilesim = QLabel(
            "• Bir ders düğümüne tıkladığınızda eksik önkoşul zinciri grafikte vurgulanır (Fare tekerleği ile yakınlaştırabilirsiniz)."
        )
        lay.addWidget(self.lbl_etkilesim)
        self._lejant_renklerini_guncelle()

    def _lejant_renklerini_guncelle(self):
        p = aktif_palet()
        stiller = [
            (p["basari_zemin"], p["basari_metin"], p["basari_metin"]),
            (p["kart_zemin"], p["vurgu"], p["vurgu"]),
            (p["zebra_zemin"], p["kenarlik"], p["ikincil_metin"]),
            (p["hata_zemin"], p["hata_metin"], p["hata_metin"]),
        ]
        for lbl, (bg, border, fg) in zip(self.lejant_etiketleri, stiller):
            lbl.setStyleSheet(
                f"background:{bg}; color:{fg}; border:2px solid {border}; "
                "border-radius:6px; padding:3px 8px; font-weight:700; font-size:8.5pt;"
            )
        self.lbl_kritik.setStyleSheet(f"color:{p['vurgu']}; font-weight:800; font-size:9pt; padding-left:6px;")

    def ekrana_sigdir(self):
        self.view.resetTransform()
        rect = self.scene.sceneRect()
        if not rect.isEmpty() and self.view.viewport().width() > 80:
            self.view.fitInView(rect, Qt.KeepAspectRatio)

    def yukle(self):
        ders_satirlari = self.db.sorgula(
            """SELECT d.ders_id, d.kod, d.ad, d.akts, md.donem_no, md.tur
                 FROM ogrenci o
                 JOIN mufredat_ders md ON md.mufredat_id = o.mufredat_id
                 JOIN ders d ON d.ders_id = md.ders_id
                WHERE o.kisi_id = fn_oturum_kisi_id()
                ORDER BY md.donem_no, d.kod"""
        )
        onkosul_satirlari = self.db.sorgula(
            """SELECT ok.ders_id, ok.onkosul_ders_id, ok.min_harf,
                      d_onk.kod AS onkosul_kod, h.katsayi AS min_katsayi
                 FROM onkosul ok
                 JOIN ders d_onk ON d_onk.ders_id = ok.onkosul_ders_id
                 JOIN harf_notu_aralik h ON h.harf = ok.min_harf"""
        )
        transkript = self.db.sorgula("SELECT * FROM v_transkript")

        gecilen_katsayi: dict[str, float] = {}
        for t in transkript:
            if t.get("durum") == "gecti":
                kod = t.get("kod") or t.get("ders_kodu")
                kat = float(t.get("katsayi") or 2.0)
                gecilen_katsayi[kod] = max(gecilen_katsayi.get(kod, 0.0), kat)

        self.dersler = {d["ders_id"]: dict(d) for d in ders_satirlari}
        self.onkosullar = [
            o for o in onkosul_satirlari
            if o["ders_id"] in self.dersler and o["onkosul_ders_id"] in self.dersler
        ]

        onk_map: dict[int, list[dict]] = {did: [] for did in self.dersler}
        ardil_map: dict[int, list[int]] = {did: [] for did in self.dersler}
        for o in self.onkosullar:
            onk_map[o["ders_id"]].append(o)
            ardil_map[o["onkosul_ders_id"]].append(o["ders_id"])

        for did, d in self.dersler.items():
            kod = d["kod"]
            if kod in gecilen_katsayi:
                d["durum"] = "gecildi"
            else:
                eksik_var = False
                for o in onk_map[did]:
                    onk_kod = o["onkosul_kod"]
                    min_k = float(o["min_katsayi"] or 1.0)
                    if onk_kod not in gecilen_katsayi or gecilen_katsayi[onk_kod] < min_k:
                        eksik_var = True
                        break
                d["durum"] = "kilitli" if eksik_var else "alinabilir"

        zincir_sira: dict[int, int] = {}

        def sira_hesapla(did: int, ziyaret: set[int]) -> int:
            if did in zincir_sira:
                return zincir_sira[did]
            if did in ziyaret:
                return 0
            ziyaret.add(did)
            onler = onk_map.get(did, [])
            if not onler:
                zincir_sira[did] = 0
            else:
                zincir_sira[did] = 1 + max(sira_hesapla(o["onkosul_ders_id"], ziyaret) for o in onler)
            return zincir_sira[did]

        for did in self.dersler:
            sira_hesapla(did, set())

        ileri_uzunluk: dict[int, int] = {}
        ileri_secim: dict[int, int | None] = {}

        def ileri_hesapla(did: int, ziyaret: set[int]) -> int:
            if did in ileri_uzunluk:
                return ileri_uzunluk[did]
            if did in ziyaret:
                return 1
            ziyaret.add(did)
            ardillar = ardil_map.get(did, [])
            if not ardillar:
                ileri_uzunluk[did] = 1
                ileri_secim[did] = None
            else:
                en_iyi_ardil = max(ardillar, key=lambda a: ileri_hesapla(a, set(ziyaret)))
                ileri_uzunluk[did] = 1 + ileri_hesapla(en_iyi_ardil, set(ziyaret))
                ileri_secim[did] = en_iyi_ardil
            return ileri_uzunluk[did]

        for did in self.dersler:
            ileri_hesapla(did, set())

        self.kritik_kenarlar.clear()
        if ileri_uzunluk:
            max_uz = max(ileri_uzunluk.values())
            if max_uz > 1:
                for bas_id, uz in ileri_uzunluk.items():
                    if uz == max_uz and zincir_sira.get(bas_id, 0) == 0:
                        cur = bas_id
                        while ileri_secim.get(cur) is not None:
                            nxt = ileri_secim[cur]
                            self.kritik_kenarlar.add((cur, nxt))
                            cur = nxt

        sutun_gruplari: dict[int, list[int]] = {}
        for did, sira in zincir_sira.items():
            sutun_gruplari.setdefault(sira, []).append(did)

        self.konumlar: dict[int, tuple[float, float]] = {}
        adim_x = self.DUGUM_GEN + self.YATAY_BOSLUK
        adim_y = self.DUGUM_YUK + self.DIKEY_BOSLUK

        for sira in sorted(sutun_gruplari.keys()):
            d_list = sorted(sutun_gruplari[sira], key=lambda x: self.dersler[x]["kod"])
            for idx, did in enumerate(d_list):
                x = 30 + sira * adim_x
                y = 44 + idx * adim_y
                self.konumlar[did] = (x, y)

        self.onk_map = onk_map
        self.gecilen_katsayi = gecilen_katsayi
        self._sahneyi_ciz(vurgulu_dugumler=set(), vurgulu_kenarlar=set())

    def _eksik_zincir_bul(self, hedef_id: int) -> tuple[set[int], set[tuple[int, int]], list[str]]:
        dugumler: set[int] = set()
        kenarlar: set[tuple[int, int]] = set()
        mesajlar: list[str] = []

        def gez(did: int, ziyaret: set[int]):
            if did in ziyaret:
                return
            ziyaret.add(did)
            ders_kod = self.dersler[did]["kod"]
            for o in self.onk_map.get(did, []):
                onk_id = o["onkosul_ders_id"]
                onk_kod = o["onkosul_kod"]
                min_harf = o["min_harf"]
                min_k = float(o["min_katsayi"] or 1.0)
                if onk_kod not in self.gecilen_katsayi or self.gecilen_katsayi[onk_kod] < min_k:
                    dugumler.add(onk_id)
                    dugumler.add(did)
                    kenarlar.add((onk_id, did))
                    m_str = HATA_SABLONLARI["ONKOSUL_EKSIK"].format(
                        ders=ders_kod, onkosul=onk_kod, harf=min_harf
                    )
                    if m_str not in mesajlar:
                        mesajlar.append(m_str)
                    gez(onk_id, ziyaret)

        gez(hedef_id, set())
        return dugumler, kenarlar, mesajlar

    def dugum_tiklandi(self, ders_id: int | None):
        p = aktif_palet()
        self.secili_ders_id = ders_id
        if ders_id is None or ders_id not in self.dersler:
            self.lbl_etkilesim.setText(
                "• Bir ders düğümüne tıkladığınızda eksik önkoşul zinciri grafikte vurgulanır ve kullanıcı dilinde açıklanır."
            )
            self.lbl_etkilesim.setStyleSheet(
                f"background-color: {p['secili_zemin']}; color: {p['metin']}; border: 1px solid {p['kenarlik']}; "
                "border-radius: 6px; padding: 8px 12px; font-weight: 600;"
            )
            self._sahneyi_ciz(set(), set())
            return

        d = self.dersler[ders_id]
        v_dugumler, v_kenarlar, mesajlar = self._eksik_zincir_bul(ders_id)
        if mesajlar:
            self.lbl_etkilesim.setText("⊘  " + "  |  ".join(mesajlar))
            self.lbl_etkilesim.setStyleSheet(
                f"background-color: {p['hata_zemin']}; color: {p['hata_metin']}; border: 1px solid {p['hata_metin']}; "
                "border-radius: 6px; padding: 8px 12px; font-weight: 700;"
            )
        elif d["durum"] == "gecildi":
            self.lbl_etkilesim.setText(f"✔  {d['kod']} ({d['ad']}) dersi başarıyla geçilmiş.")
            self.lbl_etkilesim.setStyleSheet(
                f"background-color: {p['basari_zemin']}; color: {p['basari_metin']}; border: 1px solid {p['basari_metin']}; "
                "border-radius: 6px; padding: 8px 12px; font-weight: 700;"
            )
        else:
            self.lbl_etkilesim.setText(
                f"○  {d['kod']} ({d['ad']}) dersinin tüm önkoşulları tamamlanmış; bu dönem alınabilir."
            )
            self.lbl_etkilesim.setStyleSheet(
                f"background-color: {p['secili_zemin']}; color: {p['vurgu']}; border: 1px solid {p['vurgu']}; "
                "border-radius: 6px; padding: 8px 12px; font-weight: 700;"
            )
        self._sahneyi_ciz(v_dugumler, v_kenarlar)

    def _sahneyi_ciz(self, vurgulu_dugumler: set[int], vurgulu_kenarlar: set[tuple[int, int]]):
        p = aktif_palet()
        self._lejant_renklerini_guncelle()
        self.scene.clear()
        self.dugum_itemler.clear()
        self.scene.setBackgroundBrush(QBrush(QColor(p["kart_zemin"])))

        max_sira = 0
        for did, (x, _) in self.konumlar.items():
            sira = int(round((x - 30) / (self.DUGUM_GEN + self.YATAY_BOSLUK)))
            max_sira = max(max_sira, sira)

        for sira in range(max_sira + 1):
            x = 30 + sira * (self.DUGUM_GEN + self.YATAY_BOSLUK)
            baslik_item = self.scene.addText(f"{sira + 1}. Kademe (Zincir Sırası)")
            f = QFont()
            f.setPointSize(8)
            f.setBold(True)
            baslik_item.setFont(f)
            baslik_item.setDefaultTextColor(QColor(p["ikincil_metin"]))
            baslik_item.setPos(x + 4, 10)

        for o in self.onkosullar:
            u = o["onkosul_ders_id"]
            v = o["ders_id"]
            if u not in self.konumlar or v not in self.konumlar:
                continue
            ux, uy = self.konumlar[u]
            vx, vy = self.konumlar[v]
            p1 = QPointF(ux + self.DUGUM_GEN, uy + self.DUGUM_YUK / 2)
            p2 = QPointF(vx, vy + self.DUGUM_YUK / 2)

            if (u, v) in vurgulu_kenarlar:
                kalem = QPen(QColor(p["hata_metin"]), 3.5)
                ok_renk = QColor(p["hata_metin"])
            elif (u, v) in self.kritik_kenarlar:
                kalem = QPen(QColor(p["vurgu"]), 3.2)
                ok_renk = QColor(p["vurgu"])
            else:
                kalem = QPen(QColor(p["ikincil_metin"]), 1.6)
                ok_renk = QColor(p["ikincil_metin"])

            self.scene.addLine(p1.x(), p1.y(), p2.x(), p2.y(), kalem)

            ok = QPolygonF([
                p2,
                QPointF(p2.x() - 8, p2.y() - 4),
                QPointF(p2.x() - 8, p2.y() + 4),
            ])
            self.scene.addPolygon(ok, QPen(ok_renk), QBrush(ok_renk))

        for did, d in self.dersler.items():
            x, y = self.konumlar[did]
            item = DersDugumuItem(
                ders_id=did,
                kod=d["kod"],
                ad=d["ad"],
                durum=d["durum"],
                x=x,
                y=y,
                tiklama_cb=self.dugum_tiklandi,
            )
            item.vurgulu = did in vurgulu_dugumler
            item.secili = did == self.secili_ders_id
            self.scene.addItem(item)
            self.dugum_itemler[did] = item

        self.scene.setSceneRect(self.scene.itemsBoundingRect().adjusted(-20, -15, 20, 20))
