"""Sistem yönetimi ekranı: parametreler, SHA-256 denetim logu, mantıksal geri alma ve DB laboratuvarı."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.bilesenler import bilgi_karti
from app.cekirdek import Veritabani
from app.pencere.hata_kutusu import hata_goster
from app.ekranlar.laboratuvar import AcidDeneGeriAlDialog, CanliEszamanlilikDialog
from app.tema import OLCULER, aktif_palet


def _kartlari_temizle(lay: QHBoxLayout):
    while lay.count():
        it = lay.takeAt(0)
        if it.widget():
            it.widget().deleteLater()


def _denetim_ozeti_formatla(eski, yeni, gerekce: str | None = None) -> str:
    """Denetim logundaki eski/yeni JSON nesnelerini okunaklı 'eski -> yeni' metnine dönüştürür."""
    eski_temiz = {k: v for k, v in eski.items() if k != "_gerekce"} if isinstance(eski, dict) else eski
    yeni_temiz = {k: v for k, v in yeni.items() if k != "_gerekce"} if isinstance(yeni, dict) else yeni

    parcalar: list[str] = []
    if isinstance(eski_temiz, dict) and isinstance(yeni_temiz, dict) and eski_temiz and yeni_temiz:
        tum_anahtarlar = list(dict.fromkeys(list(eski_temiz.keys()) + list(yeni_temiz.keys())))
        for k in tum_anahtarlar:
            e_val = eski_temiz.get(k)
            y_val = yeni_temiz.get(k)
            if e_val != y_val:
                parcalar.append(f"{k}: {e_val} -> {y_val}")
        if not parcalar:
            parcalar = [f"{k}={v}" for k, v in list(yeni_temiz.items())[:3]]
    elif isinstance(eski_temiz, dict) and eski_temiz and not yeni_temiz:
        parcalar = [f"Silindi ({k}: {v})" for k, v in list(eski_temiz.items())[:3] if v is not None]
    elif isinstance(yeni_temiz, dict) and yeni_temiz:
        parcalar = [f"{k}: {v}" for k, v in list(yeni_temiz.items())[:4] if v is not None]
    elif eski_temiz is not None and yeni_temiz is not None and eski_temiz != yeni_temiz:
        parcalar.append(f"{eski_temiz} -> {yeni_temiz}")
    elif yeni_temiz is not None and yeni_temiz != {}:
        parcalar.append(str(yeni_temiz))
    elif eski_temiz is not None:
        parcalar.append(str(eski_temiz))

    ozet = ", ".join(parcalar) if parcalar else "-"
    if gerekce:
        ozet = f"{ozet} (Gerekçe: {gerekce})" if ozet != "-" else f"Gerekçe: {gerekce}"
    return ozet


class YoneticiPaneli(QWidget):
    def __init__(self, db: Veritabani, sekme_gecis_cb=None):
        super().__init__()
        self.db = db
        self.sekme_gecis_cb = sekme_gecis_cb
        self._log_satirlari: list[dict] = []
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(18, 16, 18, 16)
        self.lay.setSpacing(12)

        ust = QHBoxLayout()
        baslik = QLabel("Sistem Yönetimi: Parametreler ve SHA-256 Denetim Logu")
        baslik.setObjectName("SayfaBaslik")
        ust.addWidget(baslik)
        ust.addStretch()

        if self.sekme_gecis_cb:
            btn_ekle_gec = QPushButton("+ Öğrenci / Hoca / Ders Ekle")
            btn_ekle_gec.setToolTip("Kurumsal kayıt ekleme sekmesine geç (Ctrl+2)")
            btn_ekle_gec.setObjectName("IkincilBtn")
            btn_ekle_gec.clicked.connect(lambda: self.sekme_gecis_cb(1))
            ust.addWidget(btn_ekle_gec)

        btn_lab = QPushButton("Eşzamanlılık ve Kilit Lab.")
        btn_lab.setToolTip("FOR UPDATE, MVCC yalıtım düzeyleri ve Deadlock (40P01) laboratuvarı")
        btn_lab.setObjectName("IkincilBtn")
        btn_lab.clicked.connect(lambda: CanliEszamanlilikDialog(self.db, self).exec())
        ust.addWidget(btn_lab)

        btn_acid = QPushButton("ACID Simülatörü")
        btn_acid.setToolTip("SAVEPOINT ve ROLLBACK hareket simülatörü")
        btn_acid.setObjectName("IkincilBtn")
        btn_acid.clicked.connect(lambda: AcidDeneGeriAlDialog(self.db, self).exec())
        ust.addWidget(btn_acid)

        btn_zincir = QPushButton("SHA-256 Log Zincirini Doğrula")
        btn_zincir.setObjectName("BirincilBtn")
        btn_zincir.clicked.connect(self.zincir_dogrula)
        ust.addWidget(btn_zincir)

        btn_yenile = QPushButton("↻ Yenile")
        btn_yenile.setToolTip("Kısayol: F5")
        btn_yenile.setObjectName("IkincilBtn")
        btn_yenile.clicked.connect(self.yenile)
        ust.addWidget(btn_yenile)
        self.lay.addLayout(ust)

        self.kart_lay = QHBoxLayout()
        self.kart_lay.setSpacing(12)
        self.lay.addLayout(self.kart_lay)

        splitter = QSplitter(Qt.Vertical)

        w_p = QFrame()
        w_p.setObjectName("PortalKart")
        l_p = QVBoxLayout(w_p)
        l_p.setContentsMargins(14, 10, 14, 10)
        l_p.addWidget(QLabel("<b>Sistem Parametreleri (v_parametreler)</b>"))
        self.tbl_param = QTableWidget(0, 4)
        self.tbl_param.setHorizontalHeaderLabels(["Anahtar", "Değer", "Açıklama", "İşlem"])
        self.tbl_param.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl_param.verticalHeader().setDefaultSectionSize(OLCULER["tablo_satir_yukseklik"])
        self.tbl_param.setEditTriggers(QTableWidget.NoEditTriggers)
        l_p.addWidget(self.tbl_param)
        splitter.addWidget(w_p)

        w_log = QFrame()
        w_log.setObjectName("PortalKart")
        l_log = QVBoxLayout(w_log)
        l_log.setContentsMargins(14, 10, 14, 10)

        log_ust = QHBoxLayout()
        log_ust.addWidget(QLabel("<b>Değiştirilemez Denetim Logu (v_denetim_log)</b>"))
        log_ust.addStretch()
        btn_geri_al = QPushButton("Seçili Not Logunu Geri Al (fn_not_geri_al)")
        btn_geri_al.setToolTip(
            "Silinen veya değiştirilen bir not_kaydi satırını denetim logundaki eski JSONB görüntüsünden geri yükler"
        )
        btn_geri_al.setObjectName("IkincilBtn")
        btn_geri_al.clicked.connect(self.secili_notu_geri_al)
        log_ust.addWidget(btn_geri_al)
        l_log.addLayout(log_ust)

        self.tbl_log = QTableWidget(0, 6)
        self.tbl_log.setHorizontalHeaderLabels(["Log #", "Zaman", "Kullanıcı", "Tablo / İşlem", "PK", "Eski -> Yeni / Gerekçe"])
        self.tbl_log.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl_log.verticalHeader().setDefaultSectionSize(OLCULER["tablo_satir_yukseklik"])
        self.tbl_log.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl_log.setSelectionBehavior(QTableWidget.SelectRows)
        l_log.addWidget(self.tbl_log)
        splitter.addWidget(w_log)

        self.lay.addWidget(splitter, 1)
        self.yenile()

    def yenile(self):
        self.tbl_param.setUpdatesEnabled(False)
        self.tbl_param.setRowCount(0)
        for p in self.db.sorgula("SELECT * FROM v_parametreler ORDER BY anahtar"):
            r = self.tbl_param.rowCount()
            self.tbl_param.insertRow(r)
            self.tbl_param.setItem(r, 0, QTableWidgetItem(str(p["anahtar"])))
            self.tbl_param.setItem(r, 1, QTableWidgetItem(str(p["deger"])))
            self.tbl_param.setItem(r, 2, QTableWidgetItem(str(p.get("aciklama") or "")))
            btn = QPushButton("Değiştir")
            btn.setObjectName("IkincilBtn")
            anahtar, mevcut = p["anahtar"], p["deger"]
            btn.clicked.connect(lambda _, a=anahtar, m=mevcut: self.param_degistir(a, m))
            self.tbl_param.setCellWidget(r, 3, btn)
        self.tbl_param.setUpdatesEnabled(True)

        self._log_satirlari = self.db.sorgula("SELECT * FROM v_denetim_log ORDER BY log_id DESC LIMIT 60")
        self.tbl_log.setUpdatesEnabled(False)
        self.tbl_log.setRowCount(0)
        for lg in self._log_satirlari:
            r = self.tbl_log.rowCount()
            self.tbl_log.insertRow(r)
            self.tbl_log.setItem(r, 0, QTableWidgetItem(str(lg["log_id"])))
            self.tbl_log.setItem(r, 1, QTableWidgetItem(str(lg["zaman"])[:19]))
            self.tbl_log.setItem(r, 2, QTableWidgetItem(str(lg["kullanici"])))
            self.tbl_log.setItem(r, 3, QTableWidgetItem(f"{lg['tablo']} ({lg['islem']})"))
            self.tbl_log.setItem(r, 4, QTableWidgetItem(str(lg["kayit_pk"])))
            ozet_str = _denetim_ozeti_formatla(lg.get("eski"), lg.get("yeni"), lg.get("gerekce"))
            it_ozet = QTableWidgetItem(ozet_str)
            it_ozet.setToolTip(f"Eski: {lg.get('eski')}\nYeni: {lg.get('yeni')}")
            self.tbl_log.setItem(r, 5, it_ozet)
        self.tbl_log.setUpdatesEnabled(True)

        pal = aktif_palet()
        _kartlari_temizle(self.kart_lay)
        self.kart_lay.addWidget(bilgi_karti("Sistem Parametresi", f"{self.tbl_param.rowCount()} Anahtar", "PRM", pal["vurgu"]))
        self.kart_lay.addWidget(bilgi_karti("Denetim Log Kaydı", f"{self.tbl_log.rowCount()} İşlem", "LOG", pal["vurgu"]))
        self.kart_lay.addWidget(bilgi_karti("SHA-256 Log Zinciri", "Aktif ve Korumalı", "SHA", pal["basari_metin"]))

    def param_degistir(self, anahtar: str, mevcut: str):
        secenekler = {
            "tekrar_ders_kurali": ["son", "en_yuksek"],
            "akts_kilidi": ["acik", "kapali"],
        }
        if anahtar in secenekler:
            liste = secenekler[anahtar]
            idx = liste.index(mevcut) if mevcut in liste else 0
            yeni, ok = QInputDialog.getItem(
                self, "Parametre Güncelle", f"'{anahtar}' için yeni değer seçin:", liste, idx, False
            )
        else:
            yeni, ok = QInputDialog.getText(
                self, "Parametre Güncelle", f"'{anahtar}' için yeni değer:", text=mevcut
            )
        if not ok:
            return
        try:
            self.db.calistir("SELECT fn_parametre_guncelle(%s, %s)", (anahtar, yeni))
            self.yenile()
            QMessageBox.information(
                self,
                "Parametre Güncellendi",
                f"'{anahtar}' parametresi '{yeni}' olarak güncellendi.\n\n"
                "İlgili AKTS limit kuralları, program mezuniyet eşikleri ve SHA-256 denetim logu otomatik olarak senkronize edildi.",
            )
        except Exception as e:
            hata_goster(self, "Hata", e)

    def secili_notu_geri_al(self):
        secili = self.tbl_log.currentRow()
        hedef_log_id: int | None = None

        if 0 <= secili < len(self._log_satirlari):
            satir = self._log_satirlari[secili]
            if satir.get("tablo") == "not_kaydi" and satir.get("eski") is not None:
                hedef_log_id = int(satir["log_id"])

        if hedef_log_id is None:
            adaylar = [
                lg for lg in self._log_satirlari
                if lg.get("tablo") == "not_kaydi" and lg.get("eski") is not None
            ]
            if not adaylar:
                QMessageBox.information(
                    self,
                    "Geri Alınabilir Not Logu Yok",
                    "Denetim logunda henüz silinmiş (D) veya değiştirilmiş (U) bir not_kaydi satırı bulunmuyor.\n"
                    "Önce Öğretim Üyesi ekranından bir notu düzeltip veya silip bu ekrandan geri alabilirsiniz.",
                )
                return
            etiketler = [
                f"Log #{a['log_id']} | {a['islem']} | PK={a['kayit_pk']} | Eski Puan={a['eski'].get('puan')}"
                for a in adaylar
            ]
            secim, ok = QInputDialog.getItem(
                self,
                "Not Logunu Geri Al",
                "Geri yüklenecek not_kaydi denetim kaydını seçin:",
                etiketler,
                0,
                False,
            )
            if not ok:
                return
            hedef_log_id = int(adaylar[etiketler.index(secim)]["log_id"])

        try:
            sonuc = self.db.calistir("SELECT * FROM fn_not_geri_al(%s::bigint)", (hedef_log_id,))[0]
            self.yenile()
            QMessageBox.information(
                self,
                "Not Geri Yüklendi",
                f"Log #{hedef_log_id} kaydındaki eski görüntü başarıyla geri yüklendi:\n\n"
                f"• Kayıt #: {sonuc['kayit_id']}\n"
                f"• Bileşen #: {sonuc['bilesen_id']}\n"
                f"• Geri Yüklenen Puan: {sonuc['geri_yuklenen_puan']}\n\n"
                "İşlem denetim_log zincirine yeni bir kayıt olarak eklendi (geçmiş silinmedi).",
            )
        except Exception as e:
            hata_goster(self, "Geri Alma Hatası", e)

    def zincir_dogrula(self):
        try:
            satirlar = self.db.sorgula("SELECT * FROM fn_denetim_dogrula()")
            bozuk = [r for r in satirlar if any(v is not None for v in r.values())]
            if not bozuk:
                QMessageBox.information(
                    self,
                    "Zincir Sağlam",
                    "Tüm denetim_log satırlarının SHA-256 özet zinciri doğrulandı.\nHiçbir kırılma veya müdahale tespit edilmedi.",
                )
            else:
                QMessageBox.critical(self, "Zincir Kırık", f"Bozulan log satırları: {bozuk}")
        except Exception as e:
            hata_goster(self, "Hata", e)
