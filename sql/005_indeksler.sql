-- =====================================================================
-- 005_indeksler.sql -- Yabanci anahtar ve sorgu optimizasyonu indeksleri
-- =====================================================================

CREATE INDEX IF NOT EXISTS ix_kayit_ogrenci          ON kayit (ogrenci_id, donem_id);
CREATE INDEX IF NOT EXISTS ix_kayit_sube             ON kayit (sube_id);
CREATE INDEX IF NOT EXISTS ix_kayit_ders             ON kayit (ders_id);
CREATE INDEX IF NOT EXISTS ix_kayit_donem            ON kayit (donem_id);
CREATE INDEX IF NOT EXISTS ix_kayit_onay_kayit_zaman ON kayit_onay (kayit_id, zaman DESC, onay_id DESC);
CREATE INDEX IF NOT EXISTS ix_sube_donem             ON sube (donem_id, ders_id);
CREATE INDEX IF NOT EXISTS ix_sube_ders              ON sube (ders_id);
CREATE INDEX IF NOT EXISTS ix_sube_hoca              ON sube (ogretim_uyesi_id);
CREATE INDEX IF NOT EXISTS ix_not_bilesen            ON not_kaydi (bilesen_id);
CREATE INDEX IF NOT EXISTS ix_not_sube               ON not_kaydi (sube_id);
CREATE INDEX IF NOT EXISTS ix_not_kayit_sube         ON not_kaydi (kayit_id, sube_id);
CREATE INDEX IF NOT EXISTS ix_not_bilesen_sube       ON not_kaydi (bilesen_id, sube_id);
CREATE INDEX IF NOT EXISTS ix_ogrenci_program        ON ogrenci (program_id);
CREATE INDEX IF NOT EXISTS ix_ogrenci_mufredat       ON ogrenci (mufredat_id);
CREATE INDEX IF NOT EXISTS ix_ogretim_uyesi_bol      ON ogretim_uyesi (bolum_id);
CREATE INDEX IF NOT EXISTS ix_program_bolum          ON program (bolum_id);
CREATE INDEX IF NOT EXISTS ix_mufredat_program       ON mufredat (program_id);
CREATE INDEX IF NOT EXISTS ix_muf_grup_mufredat      ON gereksinim_grubu (mufredat_id);
CREATE INDEX IF NOT EXISTS ix_muf_ders_ders          ON mufredat_ders (ders_id);
CREATE INDEX IF NOT EXISTS ix_ger_grup_ders_ders     ON gereksinim_grubu_ders (ders_id);
CREATE INDEX IF NOT EXISTS ix_onkosul_hedef          ON onkosul (onkosul_ders_id);
CREATE INDEX IF NOT EXISTS ix_belge_ogrenci          ON belge (ogrenci_id);
CREATE INDEX IF NOT EXISTS ix_risk_tahmin_ogr        ON risk_tahmin (ogrenci_id, donem_id);
CREATE INDEX IF NOT EXISTS ix_risk_tahmin_model      ON risk_tahmin (model_id);
CREATE INDEX IF NOT EXISTS ix_denetim_tablo_pk       ON denetim_log (tablo, kayit_pk);
CREATE INDEX IF NOT EXISTS ix_danismanlik_danis      ON danismanlik (danisman_id);
