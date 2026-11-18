"""Açıklanabilir lojistik regresyon risk modeli, eğitim/değerlendirme hattı ve özellik katkıları."""
from __future__ import annotations

from dataclasses import dataclass, field
import json
import logging
import math
import random

log = logging.getLogger(__name__)

RISK_MODEL_SURUM = "model v1"
OZELLIK_ADLARI = (
    "gno",
    "katilim_yuzde",
    "odev_ort_puan",
    "basarisiz_ders_sayisi",
    "aktif_donem_akts",
)
LOJIT_GORSEL_CARPAN = 22.0
YUKSEK_RISK_ESIK = 0.65
ORTA_RISK_ESIK = 0.35


@dataclass
class RiskNedenKatkisi:
    kod: str
    etiket: str
    deger_metni: str
    etki_puani: float  # Pozitif (+) riski artırır, negatif (-) riski azaltır

    @property
    def risk_artirici_mi(self) -> bool:
        return self.etki_puani > 0.0


@dataclass
class RiskTahminSonucu:
    ogrenci_id: int
    skor: float  # 0.000 - 1.000 arası olasılık
    yuzde: int  # 0 - 100
    seviye: str  # "Düşük Risk" | "Orta Risk" | "Yüksek Risk"
    guven: int  # Karar marjı yüzdesi: |p - 0.5| * 200 (0 - 100)
    model_surum: str = RISK_MODEL_SURUM
    ozellikler: dict[str, float] = field(default_factory=dict)
    nedenler: list[RiskNedenKatkisi] = field(default_factory=list)


def _sigmoid(z: float) -> float:
    z_sinirli = max(-12.0, min(12.0, z))
    return 1.0 / (1.0 + math.exp(-z_sinirli))


def risk_seviyesi(skor: float) -> str:
    if skor >= YUKSEK_RISK_ESIK:
        return "Yüksek Risk"
    if skor >= ORTA_RISK_ESIK:
        return "Orta Risk"
    return "Düşük Risk"


def karar_marji_hesapla(olasilik: float) -> int:
    """Tahmin olasılığının 0.5 karar sınırına olan normalize uzaklığını (0..100) döndürür."""
    p = max(0.0, min(1.0, float(olasilik)))
    return int(round(abs(p - 0.5) * 200.0))


_EGITILMIS_MODEL_ONBELLEK: dict | None = None


def sentetik_risk_modeli_egit(
    ornek_sayisi: int = 600,
    tohum: int = 42,
    ogrenme_hizi: float = 0.18,
    epoch_sayisi: int = 400,
) -> dict:
    """Sentetik öğrenci verisi üzerinde %70 eğitim / %30 hold-out test ayrımıyla lojistik regresyon eğitir.

    Standartlaştırma istatistikleri (ortalama ve standart sapma) veri sızıntısını önlemek için
    yalnızca eğitim kümesinden hesaplanır.
    """
    rng = random.Random(tohum)
    veri: list[tuple[list[float], int]] = []

    for _ in range(ornek_sayisi):
        gno = max(0.40, min(4.00, rng.gauss(2.55, 0.68)))
        katilim = max(30.0, min(100.0, rng.gauss(81.0, 14.5)))
        odev = max(20.0, min(100.0, rng.gauss(71.0, 15.0)))
        basarisiz = min(6, int(rng.expovariate(1.15)))
        akts = rng.choice([18, 20, 24, 26, 30, 32, 36, 40])

        gercek_lojit = (
            -0.45
            + 1.35 * (2.25 - gno)
            + 2.40 * ((82.0 - katilim) / 100.0)
            + 1.95 * ((68.0 - odev) / 100.0)
            + 0.48 * (basarisiz - 0.6)
            + 0.035 * (akts - 24.0)
            + rng.gauss(0.0, 0.75)
        )
        olasilik = _sigmoid(gercek_lojit)
        etiket = 1 if rng.random() < olasilik else 0
        veri.append(([gno, katilim, odev, float(basarisiz), float(akts)], etiket))

    ayrim = int(ornek_sayisi * 0.70)
    egitim = veri[:ayrim]
    test = veri[ayrim:]

    boyut = len(OZELLIK_ADLARI)
    ortalamalar = [0.0] * boyut
    stdler = [1.0] * boyut
    for j in range(boyut):
        degerler = [x[j] for x, _ in egitim]
        ort = sum(degerler) / len(degerler)
        varyans = sum((d - ort) ** 2 for d in degerler) / max(1, len(degerler) - 1)
        ortalamalar[j] = ort
        stdler[j] = max(1e-6, math.sqrt(varyans))

    def _standartlastir(x: list[float]) -> list[float]:
        return [(x[j] - ortalamalar[j]) / stdler[j] for j in range(boyut)]

    egitim_z = [(_standartlastir(x), y) for x, y in egitim]
    test_z = [(_standartlastir(x), y) for x, y in test]

    agirliklar = [0.0] * boyut
    sabit = 0.0
    n_egitim = float(len(egitim_z))

    for _ in range(epoch_sayisi):
        grad_w = [0.0] * boyut
        grad_b = 0.0
        for z_vek, y in egitim_z:
            p = _sigmoid(sabit + sum(agirliklar[j] * z_vek[j] for j in range(boyut)))
            hata = p - y
            grad_b += hata
            for j in range(boyut):
                grad_w[j] += hata * z_vek[j]
        sabit -= ogrenme_hizi * (grad_b / n_egitim)
        for j in range(boyut):
            agirliklar[j] -= ogrenme_hizi * (grad_w[j] / n_egitim)

    tp = fp = tn = fn = 0
    brier_toplam = 0.0
    pozitif_skorlar: list[float] = []
    negatif_skorlar: list[float] = []

    for z_vek, y in test_z:
        p = _sigmoid(sabit + sum(agirliklar[j] * z_vek[j] for j in range(boyut)))
        tahmin = 1 if p >= 0.5 else 0
        if tahmin == 1 and y == 1:
            tp += 1
        elif tahmin == 1 and y == 0:
            fp += 1
        elif tahmin == 0 and y == 0:
            tn += 1
        else:
            fn += 1
        brier_toplam += (p - y) ** 2
        if y == 1:
            pozitif_skorlar.append(p)
        else:
            negatif_skorlar.append(p)

    n_test = max(1, len(test_z))
    dogruluk = (tp + tn) / n_test
    kesinlik = tp / max(1, tp + fp)
    duyarlilik = tp / max(1, tp + fn)
    f1 = (2.0 * kesinlik * duyarlilik / (kesinlik + duyarlilik)) if (kesinlik + duyarlilik) > 0 else 0.0
    brier = brier_toplam / n_test

    # Mann-Whitney U üzerinden ROC-AUC hesabı
    uygun_cift = 0.0
    toplam_cift = len(pozitif_skorlar) * len(negatif_skorlar)
    if toplam_cift > 0:
        for ps in pozitif_skorlar:
            for ns in negatif_skorlar:
                if ps > ns:
                    uygun_cift += 1.0
                elif ps == ns:
                    uygun_cift += 0.5
        roc_auc = uygun_cift / toplam_cift
    else:
        roc_auc = 0.5

    return {
        "tohum": tohum,
        "egitim_ornek_sayisi": len(egitim),
        "test_ornek_sayisi": len(test),
        "sabit": round(sabit, 4),
        "agirliklar": {OZELLIK_ADLARI[j]: round(agirliklar[j], 4) for j in range(boyut)},
        "ortalamalar": {OZELLIK_ADLARI[j]: round(ortalamalar[j], 4) for j in range(boyut)},
        "stdler": {OZELLIK_ADLARI[j]: round(stdler[j], 4) for j in range(boyut)},
        "dogruluk": round(dogruluk, 4),
        "kesinlik": round(kesinlik, 4),
        "duyarlilik": round(duyarlilik, 4),
        "f1_skoru": round(f1, 4),
        "roc_auc": round(roc_auc, 4),
        "brier_skoru": round(brier, 4),
        "karisiklik_matrisi": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
    }


def aktif_model_parametreleri(db=None) -> dict:
    """Veritabanındaki `model_surum` kaydından veya yerel eğitim çıktısından model parametrelerini döndürür."""
    global _EGITILMIS_MODEL_ONBELLEK
    if db is not None:
        try:
            satir = db.tek_satir(
                "SELECT metrikler FROM model_surum WHERE ad = %s LIMIT 1",
                (RISK_MODEL_SURUM,),
            )
            if satir and isinstance(satir.get("metrikler"), dict):
                m = satir["metrikler"]
                if "agirliklar" in m and "karisiklik_matrisi" in m:
                    _EGITILMIS_MODEL_ONBELLEK = m
                    return m
        except Exception as exc:
            log.debug("model_surum okunamadı, yerel eğitim kullanılacak: %s", exc)

    if _EGITILMIS_MODEL_ONBELLEK is None:
        _EGITILMIS_MODEL_ONBELLEK = sentetik_risk_modeli_egit()
    return _EGITILMIS_MODEL_ONBELLEK


def lojistik_risk_hesapla(
    gno: float,
    katilim_yuzde: float = 85.0,
    odev_ort_puan: float = 70.0,
    basarisiz_ders_sayisi: int = 0,
    aktif_donem_akts: int = 24,
    ogrenci_id: int = 0,
    min_gno: float = 2.00,
    devamsizlik_siniri: float = 30.0,
) -> RiskTahminSonucu:
    """Öğrencinin akademik özelliklerinden açıklanabilir lojistik risk skorunu (0–1) hesaplar."""
    gno_v = max(0.0, min(4.0, float(gno if gno is not None else 2.50)))
    katilim_v = max(0.0, min(100.0, float(katilim_yuzde if katilim_yuzde is not None else 85.0)))
    odev_v = max(0.0, min(100.0, float(odev_ort_puan if odev_ort_puan is not None else 70.0)))
    ff_v = max(0, int(basarisiz_ders_sayisi or 0))
    akts_v = max(0, int(aktif_donem_akts or 0))
    min_gno_v = max(0.0, min(4.0, float(min_gno if min_gno is not None else 2.00)))
    devam_sinir_v = max(5.0, min(100.0, float(devamsizlik_siniri if devamsizlik_siniri is not None else 30.0)))

    model = aktif_model_parametreleri()
    agirliklar = model.get("agirliklar", {})
    stdler = model.get("stdler", {})

    # Eğitilmiş standartlaştırılmış ağırlıklardan birim başına lojit eğimlerini türet
    egim_gno = abs(float(agirliklar.get("gno", -0.95))) / max(0.2, float(stdler.get("gno", 0.65)))
    egim_katilim = abs(float(agirliklar.get("katilim_yuzde", -0.40))) / max(5.0, float(stdler.get("katilim_yuzde", 14.0)))
    egim_odev = abs(float(agirliklar.get("odev_ort_puan", -0.35))) / max(5.0, float(stdler.get("odev_ort_puan", 15.0)))
    egim_ff = abs(float(agirliklar.get("basarisiz_ders_sayisi", 0.45))) / max(0.5, float(stdler.get("basarisiz_ders_sayisi", 0.9)))
    egim_akts = abs(float(agirliklar.get("aktif_donem_akts", 0.25))) / max(3.0, float(stdler.get("aktif_donem_akts", 7.0)))

    gno_referans = min_gno_v + 0.25
    katilim_referans = max(50.0, min(95.0, (100.0 - devam_sinir_v) + 12.0))
    katki_gno = egim_gno * (gno_referans - gno_v)
    katki_katilim = egim_katilim * (katilim_referans - katilim_v)
    katki_odev = egim_odev * (68.0 - odev_v)
    katki_ff = egim_ff * (ff_v - 0.6)
    katki_akts = egim_akts * (akts_v - 24.0)

    taban_lojit = float(model.get("sabit", -0.45))
    toplam_lojit = taban_lojit + katki_gno + katki_katilim + katki_odev + katki_ff + katki_akts
    skor = round(_sigmoid(toplam_lojit), 3)
    yuzde = int(round(skor * 100))

    tum_nedenler = [
        RiskNedenKatkisi(
            kod="gno",
            etiket="Genel Not Ortalaması (GNO)",
            deger_metni=f"{gno_v:.2f} / 4.00",
            etki_puani=round(katki_gno * LOJIT_GORSEL_CARPAN, 1),
        ),
        RiskNedenKatkisi(
            kod="katilim_yuzde",
            etiket="Derse Katılım Oranı",
            deger_metni=f"%{katilim_v:.0f}",
            etki_puani=round(katki_katilim * LOJIT_GORSEL_CARPAN, 1),
        ),
        RiskNedenKatkisi(
            kod="odev_ort_puan",
            etiket="Ödev / Sınav Puan Ortalaması",
            deger_metni=f"{odev_v:.0f} / 100",
            etki_puani=round(katki_odev * LOJIT_GORSEL_CARPAN, 1),
        ),
        RiskNedenKatkisi(
            kod="basarisiz_ders_sayisi",
            etiket="Tekrar Bekleyen Başarısız Ders",
            deger_metni=f"{ff_v} ders",
            etki_puani=round(katki_ff * LOJIT_GORSEL_CARPAN, 1),
        ),
        RiskNedenKatkisi(
            kod="aktif_donem_akts",
            etiket="Aktif Dönem Ders Yükü",
            deger_metni=f"{akts_v} AKTS",
            etki_puani=round(katki_akts * LOJIT_GORSEL_CARPAN, 1),
        ),
    ]

    sirali_nedenler = sorted(tum_nedenler, key=lambda n: abs(n.etki_puani), reverse=True)[:3]
    karar_marji = karar_marji_hesapla(skor)

    ozellik_sozlugu = {
        "gno": round(gno_v, 2),
        "katilim_yuzde": round(katilim_v, 1),
        "odev_ort_puan": round(odev_v, 1),
        "basarisiz_ders_sayisi": ff_v,
        "aktif_donem_akts": akts_v,
        "nedenler": [
            {
                "kod": n.kod,
                "etiket": n.etiket,
                "deger": n.deger_metni,
                "etki": n.etki_puani,
            }
            for n in sirali_nedenler
        ],
    }

    return RiskTahminSonucu(
        ogrenci_id=ogrenci_id,
        skor=skor,
        yuzde=yuzde,
        seviye=risk_seviyesi(skor),
        guven=karar_marji,
        model_surum=RISK_MODEL_SURUM,
        ozellikler=ozellik_sozlugu,
        nedenler=sirali_nedenler,
    )


def model_degerlendirme_metrikleri(tahminler: list[RiskTahminSonucu], db=None) -> dict:
    """Hold-out test değerlendirme metriklerini ve aktif öğrenci risk dağılımını birleştirir."""
    egitim_sonucu = aktif_model_parametreleri(db)
    skorlar = [t.skor for t in tahminler]
    dusuk = sum(1 for s in skorlar if s < ORTA_RISK_ESIK)
    orta = sum(1 for s in skorlar if ORTA_RISK_ESIK <= s < YUKSEK_RISK_ESIK)
    yuksek = sum(1 for s in skorlar if s >= YUKSEK_RISK_ESIK)

    histogram = [0, 0, 0, 0, 0]
    for s in skorlar:
        dilim = min(4, max(0, int(s * 5)))
        histogram[dilim] += 1

    ortalama_marj = (
        int(round(sum(t.guven for t in tahminler) / len(tahminler)))
        if tahminler
        else 0
    )
    ortalama_risk = (
        round(sum(skorlar) / len(skorlar), 4)
        if skorlar
        else 0.0
    )

    dogruluk = float(egitim_sonucu["dogruluk"])
    f1_skoru = float(egitim_sonucu["f1_skoru"])
    roc_auc = float(egitim_sonucu["roc_auc"])
    brier = float(egitim_sonucu["brier_skoru"])

    return {
        "model_adi": RISK_MODEL_SURUM,
        "algoritma": "Açıklanabilir Lojistik Regresyon (Sentetik Veri Hold-out)",
        "tohum": egitim_sonucu["tohum"],
        "egitim_ornek_sayisi": egitim_sonucu["egitim_ornek_sayisi"],
        "test_ornek_sayisi": egitim_sonucu["test_ornek_sayisi"],
        "sabit": egitim_sonucu["sabit"],
        "agirliklar": egitim_sonucu["agirliklar"],
        "ortalamalar": egitim_sonucu["ortalamalar"],
        "stdler": egitim_sonucu["stdler"],
        "karisiklik_matrisi": egitim_sonucu["karisiklik_matrisi"],
        "test_dogruluk": dogruluk,
        "dogruluk": dogruluk,
        "kesinlik": float(egitim_sonucu["kesinlik"]),
        "duyarlilik": float(egitim_sonucu["duyarlilik"]),
        "f1_skoru": f1_skoru,
        "roc_auc": roc_auc,
        "brier": brier,
        "brier_skoru": brier,
        "guven_yuzde": ortalama_marj,
        "ortalama_guven": ortalama_marj,
        "ortalama_karar_marji": ortalama_marj,
        "ortalama_risk": ortalama_risk,
        "tahmin_sayisi": len(tahminler),
        "dusuk_risk_sayisi": dusuk,
        "orta_risk_sayisi": orta,
        "yuksek_risk_sayisi": yuksek,
        "dagilim": {"dusuk": dusuk, "orta": orta, "yuksek": yuksek},
        "histogram_etiketleri": ["%0–20", "%20–40", "%40–60", "%60–80", "%80–100"],
        "histogram_sayilari": histogram,
        "ozellikler": list(OZELLIK_ADLARI),
        "adalet_ozeti": (
            "Demografik özellikler (cinsiyet, yaş, memleket, gelir) modele dahil edilmemiştir; "
            "yalnızca akademik performans ve katılım verileri kullanılır (sentetik veri)."
        ),
    }


def danisan_risklerini_yenile(db) -> dict:
    """Danışan özelliklerini okur, eğitilmiş lojistik modelle skorlar ve veritabanına kaydeder."""
    satirlar = db.sorgula("SELECT * FROM v_danisan_risk_ozellik ORDER BY ogrenci_no")
    tahminler: list[RiskTahminSonucu] = []
    ogrenciler: list[int] = []
    skorlar: list[float] = []
    ozellik_json_listesi: list[str] = []

    for s in satirlar:
        sonuc = lojistik_risk_hesapla(
            gno=float(s.get("gno") or 2.50),
            katilim_yuzde=float(s.get("katilim_yuzde") or 85.0),
            odev_ort_puan=float(s.get("odev_ort_puan") or 70.0),
            basarisiz_ders_sayisi=int(s.get("basarisiz_ders_sayisi") or 0),
            aktif_donem_akts=int(s.get("aktif_donem_akts") or 24),
            ogrenci_id=int(s["ogrenci_id"]),
            min_gno=float(s.get("min_gno") or 2.00),
            devamsizlik_siniri=float(s.get("devamsizlik_siniri") or 30.0),
        )
        tahminler.append(sonuc)
        ogrenciler.append(sonuc.ogrenci_id)
        skorlar.append(sonuc.skor)
        ozellik_json_listesi.append(json.dumps(sonuc.ozellikler, ensure_ascii=False))

    metrikler = model_degerlendirme_metrikleri(tahminler, db=db)
    db.calistir(
        "SELECT fn_ai_model_kaydet(%s, %s::jsonb, %s::int[], %s::numeric[], %s::jsonb[])",
        (
            RISK_MODEL_SURUM,
            json.dumps(metrikler, ensure_ascii=False),
            ogrenciler,
            skorlar,
            ozellik_json_listesi,
        ),
    )
    return metrikler
