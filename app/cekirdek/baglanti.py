"""PostgreSQL veritabanı bağlantısı, hareket yönetimi ve kimlik doğrulama."""
from __future__ import annotations

import os
from contextlib import contextmanager
import psycopg
from psycopg import sql as pg_sql
from psycopg.rows import dict_row
from dotenv import load_dotenv

from app.cekirdek.oturum import IZINLI_ROLLER, OturumBaglami

load_dotenv()


def varsayilan_dsn() -> str:
    url = os.getenv("OBS_DSN") or os.getenv("DATABASE_URL")
    if url:
        return url
    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "5431")
    dbname = os.getenv("DB_NAME", "obs")
    user = os.getenv("DB_USER", "")
    password = os.getenv("DB_PASSWORD", "")
    parcalar = [f"host={host}", f"port={port}", f"dbname={dbname}"]
    if user:
        parcalar.append(f"user={user}")
    if password:
        parcalar.append(f"password={password}")
    return " ".join(parcalar)


def yonetici_dsn() -> str:
    """Test, toplu veri üretimi ve EXPLAIN ANALYZE betikleri için şema sahibi bağlantısı."""
    url = os.getenv("OBS_ADMIN_DSN")
    if url:
        return url
    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "5431")
    dbname = os.getenv("DB_NAME", "obs")
    user = os.getenv("DB_ADMIN_USER", "")
    password = os.getenv("DB_ADMIN_PASSWORD", "")
    parcalar = [f"host={host}", f"port={port}", f"dbname={dbname}"]
    if user:
        parcalar.append(f"user={user}")
    if password:
        parcalar.append(f"password={password}")
    return " ".join(parcalar)


class Veritabani:
    """PostgreSQL bağlantı ve RLS oturum yöneticisi."""

    def __init__(self, dsn: str | None = None):
        self.dsn = dsn or varsayilan_dsn()
        self._conn: psycopg.Connection | None = None
        self.oturum = OturumBaglami()

    @property
    def conninfo(self) -> str:
        return self.dsn

    @property
    def kisi_id(self) -> int | None:
        return self.oturum.kisi_id

    @kisi_id.setter
    def kisi_id(self, deger: int | None) -> None:
        self.oturum.kisi_id = deger

    @property
    def ad_soyad(self) -> str:
        return self.oturum.ad_soyad

    @ad_soyad.setter
    def ad_soyad(self, deger: str) -> None:
        self.oturum.ad_soyad = deger

    @property
    def kullanici_no(self) -> str:
        return self.oturum.kullanici_no

    @kullanici_no.setter
    def kullanici_no(self, deger: str) -> None:
        self.oturum.kullanici_no = deger

    @property
    def roller(self) -> list[str]:
        return self.oturum.roller

    @roller.setter
    def roller(self, deger: list[str]) -> None:
        self.oturum.roller = list(deger or [])

    @property
    def aktif_rol(self) -> str:
        return self.oturum.aktif_rol

    @aktif_rol.setter
    def aktif_rol(self, deger: str) -> None:
        if deger not in IZINLI_ROLLER:
            raise ValueError(f"Geçersiz veritabanı rolü: {deger}")
        self.oturum.aktif_rol = deger

    def _baglanti_al(self) -> psycopg.Connection:
        if self._conn is None or self._conn.closed:
            self._conn = psycopg.connect(self.dsn, row_factory=dict_row, autocommit=True)
        return self._conn

    def oturum_ayarla(
        self,
        kisi_id: int,
        ad_soyad: str,
        roller: list[str],
        aktif_rol: str | None = None,
        kullanici_no: str = "",
    ) -> None:
        self.oturum.ayarla(kisi_id, ad_soyad, roller, aktif_rol, kullanici_no)

    def _baglam_uygula(self, cur) -> None:
        self.oturum.cursor_baglami_uygula(cur)

    @contextmanager
    def atomik(self):
        """Birden fazla SQL adımını tek bir atomik hareket içinde çalıştırır."""
        conn = self._baglanti_al()
        with conn.transaction():
            with conn.cursor() as cur:
                self._baglam_uygula(cur)
                yield cur

    def sorgula(self, sql: str, params: tuple = ()) -> list[dict]:
        """SQL sorgusunu aktif rol ve RLS bağlamıyla çalıştırır."""
        conn = self._baglanti_al()
        with conn.transaction():
            with conn.cursor() as cur:
                self._baglam_uygula(cur)
                cur.execute(sql, params)
                return list(cur.fetchall()) if cur.description else []

    def calistir(self, sql: str, params: tuple = ()) -> list[dict]:
        return self.sorgula(sql, params)

    def tek_satir(self, sql: str, params: tuple = ()) -> dict | None:
        satirlar = self.sorgula(sql, params)
        return satirlar[0] if satirlar else None

    def demo_kullanicilar(self) -> list[dict]:
        conn = self._baglanti_al()
        with conn.transaction():
            with conn.cursor() as cur:
                cur.execute(pg_sql.SQL("SET LOCAL ROLE {}").format(pg_sql.Identifier("obs_login")))
                cur.execute("SELECT * FROM v_demo_kullanicilar")
                return list(cur.fetchall())

    def kimlik_dogrula(self, giris_turu: str, kullanici_no: str, sifre: str) -> dict:
        """5 haneli numara ve şifreyi veritabanındaki bcrypt özeti (fn_kimlik_dogrula) ile doğrular."""
        no_temiz = (kullanici_no or "").strip()
        sifre_temiz = (sifre or "").strip()
        if not no_temiz or not sifre_temiz:
            raise ValueError("Lütfen 5 haneli numaranızı ve şifrenizi girin.")

        conn = self._baglanti_al()
        try:
            with conn.transaction():
                with conn.cursor() as cur:
                    cur.execute(pg_sql.SQL("SET LOCAL ROLE {}").format(pg_sql.Identifier("obs_login")))
                    cur.execute(
                        "SELECT * FROM fn_kimlik_dogrula(%s, %s, %s)",
                        (giris_turu, no_temiz, sifre_temiz),
                    )
                    satir = cur.fetchone()
        except psycopg.Error as exc:
            mesaj = str(exc)
            if "TUR_UYUSMAZLIGI" in mesaj:
                if giris_turu == "ogrenci":
                    raise ValueError(
                        f"{no_temiz} bir akademisyen/personel numarasıdır. 'Akademisyen Girişi' sekmesini seçin."
                    ) from exc
                raise ValueError(
                    f"{no_temiz} bir öğrenci numarasıdır. 'Öğrenci Girişi' sekmesini seçin."
                ) from exc
            if "KIMLIK_HATASI" in mesaj:
                raise ValueError("Kullanıcı numarası veya şifre hatalı.") from exc
            raise ValueError(mesaj.splitlines()[0]) from exc

        if not satir:
            raise ValueError("Kimlik doğrulama başarısız oldu.")
        return dict(satir)
