"""RBAC ve RLS oturum bağlamı."""
from __future__ import annotations

from dataclasses import dataclass, field
from psycopg import sql as pg_sql

IZINLI_ROLLER: frozenset[str] = frozenset(
    {
        "obs_login",
        "rol_ogrenci",
        "rol_danisman",
        "rol_ogretim_uyesi",
        "rol_sekreter",
        "rol_yonetici",
    }
)


@dataclass
class OturumBaglami:
    """Aktif kullanıcının kimlik ve rol bilgilerini tutar."""

    kisi_id: int | None = None
    ad_soyad: str = "Misafir"
    kullanici_no: str = ""
    roller: list[str] = field(default_factory=list)
    aktif_rol: str = "obs_login"

    def ayarla(
        self,
        kisi_id: int,
        ad_soyad: str,
        roller: list[str],
        aktif_rol: str | None = None,
        kullanici_no: str = "",
    ) -> None:
        self.kisi_id = kisi_id
        self.ad_soyad = ad_soyad
        self.kullanici_no = kullanici_no
        self.roller = list(roller or [])
        secilen_rol = aktif_rol or (self.roller[0] if self.roller else "obs_login")
        if secilen_rol not in IZINLI_ROLLER:
            raise ValueError(f"Geçersiz veritabanı rolü: {secilen_rol}")
        self.aktif_rol = secilen_rol

    def cursor_baglami_uygula(self, cur) -> None:
        """İşlem bloğu içinde rolü ve RLS oturum değişkenlerini ayarlar."""
        if self.aktif_rol:
            if self.aktif_rol not in IZINLI_ROLLER:
                raise ValueError(f"İzin verilmeyen veritabanı rolü: {self.aktif_rol}")
            cur.execute(
                pg_sql.SQL("SET LOCAL ROLE {}").format(pg_sql.Identifier(self.aktif_rol))
            )
        kisi_str = "" if self.kisi_id is None else str(self.kisi_id)
        rol_str = self.aktif_rol or ""
        cur.execute(
            """SELECT set_config('app.kisi_id', %s, true),
                      set_config('app.kullanici_id', %s, true),
                      set_config('app.rol', %s, true)""",
            (kisi_str, kisi_str, rol_str),
        )
