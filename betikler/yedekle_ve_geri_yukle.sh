#!/usr/bin/env bash
set -euo pipefail

KOK_DIZIN="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -f "${KOK_DIZIN}/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "${KOK_DIZIN}/.env"
  set +a
fi

DB_HOST="${DB_HOST:-localhost}"
DB_PORT="${DB_PORT:-5431}"
DB_NAME="${DB_NAME:-obs}"
YEDEK_DIZIN="${KOK_DIZIN}/yedekler"
YEDEK_DOSYA="${YEDEK_DIZIN}/obs_tam_yedek.dump"
GECICI_DB="${DB_NAME}_kurtarma_test"

mkdir -p "${YEDEK_DIZIN}"

echo "=============================================================================="
echo "1) MANTIKSAL YEDEKLEME (pg_dump -Fc)"
echo "=============================================================================="
pg_dump -h "${DB_HOST}" -p "${DB_PORT}" -Fc -f "${YEDEK_DOSYA}" "${DB_NAME}"
BOYUT="$(du -h "${YEDEK_DOSYA}" | awk '{print $1}')"
TOC_SAYISI="$(pg_restore -l "${YEDEK_DOSYA}" | grep -v '^;' | wc -l | tr -d ' ')"
echo "Yedek dosyası oluşturuldu : ${YEDEK_DOSYA} (${BOYUT})"
echo "Arşiv içindekiler (TOC)   : ${TOC_SAYISI} veritabanı nesnesi doğrulandı"

echo ""
echo "=============================================================================="
echo "2) GEÇİCİ VERİTABANINA GERİ YÜKLEME TESTİ (pg_restore -> ${GECICI_DB})"
echo "=============================================================================="
dropdb -h "${DB_HOST}" -p "${DB_PORT}" --if-exists "${GECICI_DB}"
createdb -h "${DB_HOST}" -p "${DB_PORT}" "${GECICI_DB}"
pg_restore -h "${DB_HOST}" -p "${DB_PORT}" --no-owner --no-privileges -d "${GECICI_DB}" "${YEDEK_DOSYA}"
KURTARILAN_OZET="$(psql -h "${DB_HOST}" -p "${DB_PORT}" -d "${GECICI_DB}" -Atc \
  "SELECT 'ogrenci=' || (SELECT count(*) FROM ogrenci) || ', kayit=' || (SELECT count(*) FROM kayit) || ', not_kaydi=' || (SELECT count(*) FROM not_kaydi) || ', hash_bozuk=' || coalesce(fn_denetim_dogrula()::text, 'YOK');")"
echo "Geri yüklenen veritabanı  : ${KURTARILAN_OZET}"
dropdb -h "${DB_HOST}" -p "${DB_PORT}" "${GECICI_DB}"
echo "Geçici test veritabanı (${GECICI_DB}) temizlendi."

echo ""
echo "=============================================================================="
echo "3) SİLİNEN NOTU DENETİM LOGUNDAN GERİ ALMA (fn_not_sil -> fn_not_geri_al)"
echo "=============================================================================="
psql -v ON_ERROR_STOP=1 -h "${DB_HOST}" -p "${DB_PORT}" -d "${DB_NAME}" <<'SQL'
BEGIN;
DO $$
DECLARE
  v_yonetici int;
  v_kayit int;
  v_bilesen int;
  v_eski_puan numeric;
  v_sil_log_id bigint;
  v_kurtarilan numeric;
  v_bozuk_id bigint;
BEGIN
  SELECT kisi_id INTO v_yonetici FROM kisi WHERE kullanici_no = '10000' OR eposta = 'yonetici@ornek.edu' LIMIT 1;
  PERFORM set_config('app.kullanici_id', v_yonetici::text, true);

  SELECT kayit_id, bilesen_id, puan
    INTO v_kayit, v_bilesen, v_eski_puan
    FROM not_kaydi
   ORDER BY kayit_id, bilesen_id
   LIMIT 1;

  PERFORM fn_not_sil(v_kayit, v_bilesen, 'Kurtarma tatbikati kapsaminda gecici silme');

  SELECT log_id INTO v_sil_log_id
    FROM denetim_log
   WHERE tablo = 'not_kaydi' AND islem = 'D'
   ORDER BY log_id DESC
   LIMIT 1;

  SELECT geri_yuklenen_puan INTO v_kurtarilan FROM fn_not_geri_al(v_sil_log_id);
  v_bozuk_id := fn_denetim_dogrula();

  IF v_kurtarilan IS DISTINCT FROM v_eski_puan OR v_bozuk_id IS NOT NULL THEN
    RAISE EXCEPTION 'KURTARMA_HATASI: puan=%/% bozuk_log=%', v_eski_puan, v_kurtarilan, v_bozuk_id;
  END IF;

  RAISE NOTICE 'PASS | kayit_id=%, bilesen_id=% silindi (log #%) -> fn_not_geri_al ile puan=% kurtarildi | SHA-256 zinciri saglam',
    v_kayit, v_bilesen, v_sil_log_id, v_kurtarilan;
END $$;
ROLLBACK;
SQL
