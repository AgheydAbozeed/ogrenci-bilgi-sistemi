"""Öğrenci notları, resmi transkript ve SHA-256 belge doğrulama ekranı."""

from __future__ import annotations

import html as html_mod
import os
import tempfile
from collections import OrderedDict
from datetime import datetime

from PySide6.QtCore import QMarginsF, QSize, QSizeF, Qt, QUrl
from PySide6.QtGui import (
    QBrush,
    QColor,
    QDesktopServices,
    QPageSize,
    QPdfWriter,
    QTextDocument,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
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
from app.tema import OLCULER, aktif_palet, svg_ikon


class OgrenciNotlarTranskript(QWidget):
    def __init__(self, db: Veritabani):
        super().__init__()
        self.db = db
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(18, 16, 18, 16)
        self.lay.setSpacing(12)

        ust = QHBoxLayout()
        baslik = QLabel("Not Bilgileri, Resmi Transkript ve SHA-256 Belge Doğrulama")
        baslik.setObjectName("SayfaBaslik")
        ust.addWidget(baslik)
        ust.addStretch()
        btn_yenile = QPushButton("↻  Yenile (F5)")
        btn_yenile.setObjectName("IkincilBtn")
        btn_yenile.clicked.connect(self.yenile)
        ust.addWidget(btn_yenile)
        self.lay.addLayout(ust)

        self.kart_lay = QHBoxLayout()
        self.kart_lay.setSpacing(12)
        self.lay.addLayout(self.kart_lay)

        splitter = QSplitter(Qt.Vertical)

        w_not = QFrame()
        w_not.setObjectName("PortalKart")
        l_not = QVBoxLayout(w_not)
        l_not.setContentsMargins(14, 12, 14, 12)
        l_not.addWidget(QLabel("<b>İlan Edilmiş Değerlendirme Bileşeni Notlarım (RLS Korumalı)</b>"))
        self.tbl_notlar = QTableWidget(0, 5)
        self.tbl_notlar.setHorizontalHeaderLabels(
            ["Kayıt #", "Ders Kodu", "Vize (%40)", "Final (%60)", "Ağırlıklı Ortalama"]
        )
        self.tbl_notlar.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl_notlar.verticalHeader().setDefaultSectionSize(OLCULER["tablo_satir_yukseklik"])
        self.tbl_notlar.setEditTriggers(QTableWidget.NoEditTriggers)
        l_not.addWidget(self.tbl_notlar)
        splitter.addWidget(w_not)

        w_tr = QFrame()
        w_tr.setObjectName("PortalKart")
        l_tr = QVBoxLayout(w_tr)
        l_tr.setContentsMargins(14, 12, 14, 12)
        l_tr.addWidget(QLabel("<b>Resmi Transkript Dökümü</b>"))
        self.tbl_tr = QTableWidget(0, 7)
        self.tbl_tr.setHorizontalHeaderLabels(["Yıl", "Dönem", "Ders Kodu", "Ders Adı", "AKTS", "Harf Notu", "Durum"])
        self.tbl_tr.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl_tr.verticalHeader().setDefaultSectionSize(OLCULER["tablo_satir_yukseklik"])
        self.tbl_tr.setEditTriggers(QTableWidget.NoEditTriggers)
        l_tr.addWidget(self.tbl_tr)
        splitter.addWidget(w_tr)

        self.lay.addWidget(splitter, 1)

        belge_kart = QFrame()
        belge_kart.setObjectName("PortalKart")
        b_lay = QHBoxLayout(belge_kart)
        b_lay.setContentsMargins(14, 10, 14, 10)

        btn_uret = QPushButton("  Transkript Belgesi Üret (SHA-256)")
        btn_uret.setIcon(svg_ikon("kilit", "#FFFFFF", 16))
        btn_uret.setIconSize(QSize(16, 16))
        btn_uret.setObjectName("BirincilBtn")
        btn_uret.clicked.connect(self.belge_uret)
        b_lay.addWidget(btn_uret)

        pal_ilk = aktif_palet()
        self.lbl_kod = QLabel("Doğrulama Kodu: -")
        self.lbl_kod.setStyleSheet(f"font-weight: 700; color: {pal_ilk['vurgu']};")
        b_lay.addWidget(self.lbl_kod)
        b_lay.addStretch()

        b_lay.addWidget(QLabel("Kod Sorgula:"))
        self.txt_dogrula = QLineEdit()
        self.txt_dogrula.setPlaceholderText("12 haneli doğrulama kodu...")
        self.txt_dogrula.setFixedWidth(180)
        b_lay.addWidget(self.txt_dogrula)

        btn_dogrula = QPushButton("Belgeyi Doğrula")
        btn_dogrula.setObjectName("IkincilBtn")
        btn_dogrula.clicked.connect(self.belge_dogrula)
        b_lay.addWidget(btn_dogrula)
        btn_html = QPushButton("  PDF Olarak İndir")
        btn_html.setIcon(svg_ikon("indir", pal_ilk["ikincil_metin"], 16))
        btn_html.setIconSize(QSize(16, 16))
        btn_html.setObjectName("IkincilBtn")
        btn_html.clicked.connect(self.transkript_indir)
        b_lay.addWidget(btn_html)

        self.lay.addWidget(belge_kart)
        self.yenile()

    def yenile(self):
        while self.kart_lay.count():
            item = self.kart_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        ozet = self.db.tek_satir("SELECT * FROM v_ana_sayfa") or {}
        notlar = self.db.sorgula("SELECT * FROM v_not_detay ORDER BY kayit_id DESC, bilesen")
        ham_tr = self.db.sorgula(
            "SELECT * FROM v_transkript ORDER BY yil, CASE donem WHEN 'guz' THEN 1 WHEN 'bahar' THEN 2 ELSE 3 END, kod"
        )

        tr_harita: OrderedDict[str, dict] = OrderedDict()
        for r in ham_tr:
            tr_harita[str(r["kod"])] = r
        tr = list(tr_harita.values())

        pal = aktif_palet()
        self.kart_lay.addWidget(bilgi_karti("Genel Not Ortalaması", str(ozet.get("gno") or "-"), "A+", pal["vurgu"]))
        self.kart_lay.addWidget(bilgi_karti("Dönem Not Ortalaması", str(ozet.get("dno") or "-"), "DNO", pal["vurgu"]))
        self.kart_lay.addWidget(bilgi_karti("Geçilen Toplam AKTS", f"{ozet.get('gecilen_akts', 0)} AKTS", "AKTS", pal["basari_metin"]))
        self.kart_lay.addWidget(bilgi_karti("Transkript Ders Sayısı", f"{len(tr)} Ders", "DRS", pal["vurgu"]))

        ders_not_haritasi: OrderedDict[str, dict] = OrderedDict()
        for r in notlar:
            d_kod = str(r["ders_kod"])
            k_id = int(r["kayit_id"])
            if d_kod not in ders_not_haritasi:
                ders_not_haritasi[d_kod] = {
                    "kayit_id": k_id,
                    "ders_kod": d_kod,
                    "vize": None,
                    "final": None,
                    "toplam_puan": 0.0,
                    "toplam_agirlik": 0.0,
                }
            kayit_grup = ders_not_haritasi[d_kod]
            if k_id != kayit_grup["kayit_id"]:
                continue
            b_ad = str(r.get("bilesen") or "").strip().lower()
            puan = float(r.get("puan") or 0.0)
            agirlik = float(r.get("agirlik") or 0.0)
            if "vize" in b_ad and kayit_grup["vize"] is None:
                kayit_grup["vize"] = puan
                kayit_grup["toplam_puan"] += puan * (agirlik / 100.0)
                kayit_grup["toplam_agirlik"] += agirlik
            elif "final" in b_ad and kayit_grup["final"] is None:
                kayit_grup["final"] = puan
                kayit_grup["toplam_puan"] += puan * (agirlik / 100.0)
                kayit_grup["toplam_agirlik"] += agirlik

        self.tbl_notlar.setUpdatesEnabled(False)
        self.tbl_notlar.setRowCount(0)
        for g in ders_not_haritasi.values():
            row = self.tbl_notlar.rowCount()
            self.tbl_notlar.insertRow(row)
            self.tbl_notlar.setItem(row, 0, QTableWidgetItem(str(g["kayit_id"])))
            self.tbl_notlar.setItem(row, 1, QTableWidgetItem(g["ders_kod"]))
            vize_str = f"{g['vize']:.1f}" if g["vize"] is not None else "-"
            final_str = f"{g['final']:.1f}" if g["final"] is not None else "-"
            ort_str = f"{g['toplam_puan']:.1f}" if g["toplam_agirlik"] > 0 else "-"
            self.tbl_notlar.setItem(row, 2, QTableWidgetItem(vize_str))
            self.tbl_notlar.setItem(row, 3, QTableWidgetItem(final_str))
            self.tbl_notlar.setItem(row, 4, QTableWidgetItem(ort_str))
        self.tbl_notlar.setUpdatesEnabled(True)

        pal = aktif_palet()
        self.tbl_tr.setUpdatesEnabled(False)
        self.tbl_tr.setRowCount(0)
        for r in tr:
            row = self.tbl_tr.rowCount()
            self.tbl_tr.insertRow(row)
            self.tbl_tr.setItem(row, 0, QTableWidgetItem(str(r["yil"])))
            self.tbl_tr.setItem(row, 1, QTableWidgetItem(str(r["donem"]).upper()))
            self.tbl_tr.setItem(row, 2, QTableWidgetItem(str(r["kod"])))
            self.tbl_tr.setItem(row, 3, QTableWidgetItem(str(r["ders_adi"])))
            self.tbl_tr.setItem(row, 4, QTableWidgetItem(str(r["akts"])))

            harf_item = QTableWidgetItem(str(r["harf"]))
            durum_str = "✔ Geçti" if r["durum"] == "gecti" else ("✖ Kaldı" if r["durum"] == "kaldi" else str(r["durum"]))
            durum_item = QTableWidgetItem(durum_str)
            if r["durum"] == "gecti":
                harf_item.setBackground(QBrush(QColor(pal["basari_zemin"])))
                harf_item.setForeground(QBrush(QColor(pal["basari_metin"])))
                durum_item.setBackground(QBrush(QColor(pal["basari_zemin"])))
                durum_item.setForeground(QBrush(QColor(pal["basari_metin"])))
            elif r["durum"] == "kaldi":
                harf_item.setBackground(QBrush(QColor(pal["hata_zemin"])))
                harf_item.setForeground(QBrush(QColor(pal["hata_metin"])))
                durum_item.setBackground(QBrush(QColor(pal["hata_zemin"])))
                durum_item.setForeground(QBrush(QColor(pal["hata_metin"])))
            self.tbl_tr.setItem(row, 5, harf_item)
            self.tbl_tr.setItem(row, 6, durum_item)
        self.tbl_tr.setUpdatesEnabled(True)

    def belge_uret(self):
        try:
            sonuc = self.db.calistir("SELECT fn_belge_uret('transkript') AS kod")
            kod = sonuc[0]["kod"]
            self.lbl_kod.setText(f"Doğrulama Kodu: {kod}")
            self.txt_dogrula.setText(kod)
            QMessageBox.information(self, "Belge Üretildi", f"SHA-256 imzalı belge üretildi.\nDoğrulama Kodu: {kod}")
        except Exception as e:
            hata_goster(self, "Hata", e)

    def belge_dogrula(self):
        kod = self.txt_dogrula.text().strip()
        if not kod:
            return
        try:
            r = self.db.tek_satir("SELECT * FROM fn_belge_dogrula(%s)", (kod,))
            if not r or not r.get("ogrenci_no"):
                QMessageBox.warning(self, "Geçersiz Kod", "Bu doğrulama koduna ait belge bulunamadı.")
            elif r.get("gecerli"):
                QMessageBox.information(
                    self, "Belge Geçerli ✔",
                    f"Öğrenci No: {r['ogrenci_no']}\nBelge Türü: {r['tur']}\n"
                    f"Üretim Zamanı: {r['uretim_zamani']}\n\nSHA-256 İçerik Özeti güncel transkript ile EŞLEŞİYOR."
                )
            else:
                QMessageBox.critical(
                    self, "Bütünlük Bozulmuş ✖",
                    f"Öğrenci No: {r['ogrenci_no']}\nBelge üretildikten sonra transkript notları değişmiş!"
                )
        except Exception as e:
            hata_goster(self, "Hata", e)

    def transkript_indir(self):
        kod = self.txt_dogrula.text().strip()
        if not kod:
            try:
                sonuc = self.db.calistir("SELECT fn_belge_uret('transkript') AS kod")
                kod = sonuc[0]["kod"]
                self.lbl_kod.setText(f"Doğrulama Kodu: {kod}")
                self.txt_dogrula.setText(kod)
            except Exception:
                kod = "Üretilmedi"

        profil = self.db.tek_satir(
            """SELECT o.ogrenci_no, o.giris_yili, k.ad || ' ' || k.soyad AS ad_soyad,
                      k.eposta, p.ad AS program_ad, b.ad AS bolum_ad
                 FROM ogrenci o
                 JOIN kisi k ON k.kisi_id = o.kisi_id
                 LEFT JOIN mufredat m ON m.mufredat_id = o.mufredat_id
                 LEFT JOIN program p ON p.program_id = m.program_id
                 LEFT JOIN bolum b ON b.bolum_id = p.bolum_id
                WHERE o.kisi_id = fn_oturum_kisi_id()"""
        ) or {}

        kayitlar = self.db.sorgula("SELECT * FROM v_transkript ORDER BY yil, CASE donem WHEN 'guz' THEN 1 WHEN 'bahar' THEN 2 ELSE 3 END, kod")

        katsayi_map = {"AA": 4.0, "BA": 3.5, "BB": 3.0, "CB": 2.5, "CC": 2.0, "DC": 1.5, "DD": 1.0, "FD": 0.5, "FF": 0.0}
        donem_ad = {"guz": "Güz", "bahar": "Bahar", "yaz": "Yaz"}
        giris_yili = int(profil.get("giris_yili") or (kayitlar[0]["yil"] if kayitlar else 2025))

        donemler = OrderedDict()
        okunan_donemler = self.db.sorgula(
            """SELECT yil, tur AS donem
                 FROM donem
                WHERE yil >= %s
                ORDER BY yil, CASE tur WHEN 'guz' THEN 1 WHEN 'bahar' THEN 2 ELSE 3 END""",
            (giris_yili,)
        )
        for od in okunan_donemler:
            donemler.setdefault((int(od["yil"]), str(od["donem"]).lower()), [])

        for r in kayitlar:
            k = (int(r["yil"]), str(r["donem"]).lower())
            donemler.setdefault(k, []).append(r)

        aktif_dersler = self.db.sorgula(
            """SELECT dm.yil, dm.tur AS donem, d.kod, d.ad AS ders_adi, d.akts
                 FROM kayit k
                 JOIN donem dm ON dm.donem_id = k.donem_id
                 JOIN ders d ON d.ders_id = k.ders_id
                WHERE k.ogrenci_id = fn_oturum_kisi_id()
                  AND k.durum IN ('sepet', 'onayli', 'onay_bekliyor')
                ORDER BY d.kod"""
        )
        for ad in aktif_dersler:
            k = (int(ad["yil"]), str(ad["donem"]).lower())
            mevcut_kodlar = {x["kod"] for x in donemler.get(k, [])}
            if ad["kod"] not in mevcut_kodlar:
                donemler.setdefault(k, []).append({
                    "yil": ad["yil"], "donem": ad["donem"], "kod": ad["kod"],
                    "ders_adi": ad["ders_adi"], "akts": ad["akts"], "harf": None
                })
        donemler = OrderedDict((k, v) for k, v in donemler.items() if v)

        kutular_html = []
        g_kredi = 0
        g_akts = 0
        g_puan = 0.0

        for (yil, d_tur), ders_listesi in donemler.items():
            sinif_no = max(1, yil - giris_yili + 1)
            baslik = f"{sinif_no}. Yıl {donem_ad.get(d_tur, d_tur.title())}"

            d_kredi = 0
            d_akts = 0
            d_puan = 0.0
            satir_html = ""

            for d in ders_listesi:
                akts = int(d["akts"] or 0)
                kredi = max(1, round(akts * 0.65))
                harf = d.get("harf")
                if harf in katsayi_map:
                    kat = katsayi_map[harf]
                    puan = round(akts * kat, 1)
                    d_kredi += kredi
                    d_akts += akts
                    d_puan += puan
                    not_str = f"{kat:.2f}".replace(".", ",")
                    puan_str = f"{int(puan) if puan.is_integer() else puan}".replace(".", ",")
                    harf_str = harf
                else:
                    not_str = "--"
                    puan_str = "--"
                    harf_str = ""

                kod_esc = html_mod.escape(str(d["kod"]))
                ad_esc = html_mod.escape(str(d["ders_adi"]).upper())
                harf_esc = html_mod.escape(str(harf_str))
                satir_html += f"""
                <tr>
                    <td width="50" style="padding: 3px 2px; font-size: 8pt;">{kod_esc}</td>
                    <td width="132" style="padding: 3px 2px; font-size: 8pt;">{ad_esc}</td>
                    <td width="32" align="center" style="padding: 3px 2px; font-size: 8pt;">{kredi}</td>
                    <td width="32" align="center" style="padding: 3px 2px; font-size: 8pt;">{akts}</td>
                    <td width="34" align="right" style="padding: 3px 2px; font-size: 8pt;">{not_str}</td>
                    <td width="32" align="right" style="padding: 3px 2px; font-size: 8pt;">{puan_str}</td>
                    <td width="30" align="center" style="padding: 3px 2px; font-size: 8pt; font-weight: bold;">{harf_esc}</td>
                </tr>"""

            ano = (d_puan / d_akts) if d_akts > 0 else 0.0
            g_kredi += d_kredi
            g_akts += d_akts
            g_puan += d_puan
            agno = (g_puan / g_akts) if g_akts > 0 else 0.0

            ano_s = f"{ano:.2f}".replace(".", ",")
            agno_s = f"{agno:.2f}".replace(".", ",")
            dp_s = f"{int(d_puan) if d_puan.is_integer() else round(d_puan,1)}"
            gp_s = f"{int(g_puan) if g_puan.is_integer() else round(g_puan,1)}"

            kutu = f"""
            <table width="332" cellspacing="0" cellpadding="0" style="margin-bottom: 14px;">
                <tr style="background-color: #f7e6c4;">
                    <td colspan="7" align="center" style="font-weight: bold; font-size: 9pt; border: 1px solid #222; border-bottom: none; padding: 3px;">{baslik}</td>
                </tr>
                <tr style="background-color: #f7e6c4; font-weight: bold; font-size: 7.5pt;">
                    <td width="50" style="border-left: 1px solid #222; border-bottom: 1px solid #222; padding: 2px 3px;">D.Kodu</td>
                    <td width="132" style="border-bottom: 1px solid #222; padding: 2px 2px;">Ders Adı</td>
                    <td width="28" align="center" style="border-bottom: 1px solid #222; padding: 2px 1px;">Kredi</td>
                    <td width="28" align="center" style="border-bottom: 1px solid #222; padding: 2px 1px;">AKTS</td>
                    <td width="30" align="right" style="border-bottom: 1px solid #222; padding: 2px 2px;">Not</td>
                    <td width="30" align="right" style="border-bottom: 1px solid #222; padding: 2px 2px;">Puan</td>
                    <td width="28" align="center" style="border-right: 1px solid #222; border-bottom: 1px solid #222; padding: 2px 2px;">Harf</td>
                </tr>
                {satir_html}
                <tr>
                    <td colspan="7" style="border: 1px solid #222; padding: 4px 5px; font-size: 6.8pt; background-color: #ffffff;">
                        ANO : {ano_s} &nbsp; D.Kredi : {d_kredi} &nbsp; D.AKTS : {d_akts} &nbsp; D.Puan : {dp_s} &nbsp;
                        <b>AGNO : {agno_s}</b> &nbsp; G.Kredi : {g_kredi} &nbsp; G.AKTS : {g_akts} &nbsp; G.Puan : {gp_s}
                    </td>
                </tr>
            </table>"""
            kutular_html.append(kutu)

        grid_satirlar = ""
        for i in range(0, len(kutular_html), 2):
            sol = kutular_html[i]
            sag = kutular_html[i + 1] if i + 1 < len(kutular_html) else ""
            grid_satirlar += f"""
            <tr>
                <td width="334" valign="top">{sol}</td>
                <td width="12"></td>
                <td width="334" valign="top">{sag}</td>
            </tr>"""

        kod_html = html_mod.escape(str(kod))
        ogr_no_html = html_mod.escape(str(profil.get("ogrenci_no") or "-"))
        bolum_html = html_mod.escape(str(profil.get("bolum_ad") or "Mühendislik Fakültesi"))
        ad_soyad_html = html_mod.escape(str(profil.get("ad_soyad") or self.db.ad_soyad))
        program_html = html_mod.escape(str(profil.get("program_ad") or "Bilgisayar Mühendisliği"))

        tarih_str = datetime.now().strftime("%d.%m.%Y %H:%M")
        html = f"""<!DOCTYPE html><html><head><meta charset="utf-8">
        <style>
            body {{ font-family: Arial, Helvetica, sans-serif; color: #111111; margin: 0; padding: 0; }}
        </style></head><body>
        <table width="680" cellspacing="0" cellpadding="0" style="border-bottom: 2px solid #12355B; padding-bottom: 8px; margin-bottom: 10px;">
            <tr>
                <td width="460" valign="middle">
                    <div style="font-size: 12pt; font-weight: bold; color: #12355B;">T.C. YÜKSEKÖĞRETİM KURULU — ÖĞRENCİ BİLGİ SİSTEMİ</div>
                    <div style="font-size: 9.5pt; font-weight: bold; color: #334155; margin-top: 2px;">RESMİ NOT DÖKÜM BELGESİ (TRANSKRİPT)</div>
                </td>
                <td width="220" align="right" valign="middle" style="font-size: 8pt; color: #1e293b;">
                    <b>Belge Tarihi:</b> {tarih_str}<br>
                    <b>SHA-256 Doğrulama Kodu:</b> <span style="color:#12355B; font-weight:bold;">{kod_html}</span>
                </td>
            </tr>
        </table>

        <table width="680" cellspacing="0" cellpadding="4" style="border: 1px solid #cbd5e1; background-color: #f8fafc; margin-bottom: 14px; font-size: 8.5pt;">
            <tr>
                <td width="110" style="color:#475569;"><b>Öğrenci No:</b></td>
                <td width="270"><b>{ogr_no_html}</b></td>
                <td width="110" style="color:#475569;"><b>Fakülte / Bölüm:</b></td>
                <td width="306">{bolum_html}</td>
            </tr>
            <tr>
                <td style="color:#475569;"><b>Adı Soyadı:</b></td>
                <td><b>{ad_soyad_html}</b></td>
                <td style="color:#475569;"><b>Program / Seviye:</b></td>
                <td>{program_html} </td>
            </tr>
            <tr>
                <td style="color:#475569;"><b>Kayıt Yılı:</b></td>
                <td>{giris_yili}</td>
                <td style="color:#475569;"><b>Genel AGNO / AKTS:</b></td>
                <td><b>{f"{(g_puan/g_akts if g_akts else 0):.2f}".replace(".", ",")}</b> / {g_akts} AKTS</td>
            </tr>
        </table>

        <table width="680" cellspacing="0" cellpadding="0">
            {grid_satirlar}
        </table>

        <table width="680" cellspacing="0" cellpadding="6" style="margin-top: 18px; border-top: 1px solid #cbd5e1; font-size: 7.5pt; color: #475569;">
            <tr>
                <td>
                    <b>Kriptografik Bütünlük Onayı:</b> Bu belge veritabanındaki <i>fn_belge_uret('transkript')</i> fonksiyonu ile SHA-256 özet zinciri kullanılarak üretilmiştir.
                    OBS Belge Doğrulama ekranından <b>{kod_html}</b> kodu ile doğrulanabilir.
                </td>
            </tr>
        </table>
        </body></html>"""

        ogr_dosya_eki = str(profil.get("ogrenci_no") or "belge")
        dosya = os.path.join(tempfile.gettempdir(), f"transkript_{ogr_dosya_eki}.pdf")
        pdf = QPdfWriter(dosya)
        pdf.setPageSize(QPageSize(QPageSize.A4))
        pdf.setResolution(96)
        pdf.setPageMargins(QMarginsF(8, 8, 8, 8))
        doc = QTextDocument()
        doc.setPageSize(QSizeF(720, 1020))
        doc.setHtml(html)
        doc.print_(pdf)
        QDesktopServices.openUrl(QUrl.fromLocalFile(dosya))
