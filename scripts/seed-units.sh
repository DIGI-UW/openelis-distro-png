#!/bin/sh
# Interim: seed the units of measure the PNG catalogue needs (OGC-1752).
# OpenELIS has no units-of-measure configuration loader yet, and the tests and
# result-components loaders refuse or drop unknown units. This runs beside the
# webapp, waits for Liquibase to create the unit tables, and adds any unit from
# configs/units/units-of-measure.csv that is missing, long before the catalogue
# loaders reach tests (the organizations load runs first). Idempotent; adds only.
# Remove once a units loader ships in core.
set -eu
CSV=/units/units-of-measure.csv
i=0
until psql -tAc "select 1 from information_schema.tables where table_schema='clinlims' and table_name='uom_type_map'" 2>/dev/null | grep -q 1; do
    i=$((i+1)); [ "$i" -gt 360 ] && { echo 'seed-units: unit tables never appeared' >&2; exit 1; }
    sleep 5
done
psql -v ON_ERROR_STOP=1 -q <<SQL
CREATE TEMP TABLE png_uom (name text, description text, uom_type text, code text, ucum_code text, is_active text);
\copy png_uom FROM '$CSV' WITH (FORMAT csv, HEADER true)
INSERT INTO clinlims.unit_of_measure (id, name, description, lastupdated)
SELECT nextval('clinlims.unit_of_measure_seq'), p.name, NULLIF(p.description, ''), now()
FROM (SELECT DISTINCT ON (name) name, description FROM png_uom WHERE name <> '' ORDER BY name) p
WHERE NOT EXISTS (SELECT 1 FROM clinlims.unit_of_measure u WHERE u.name = p.name);
INSERT INTO clinlims.uom_type_map (id, uom_id, uom_type, lastupdated)
SELECT nextval('clinlims.uom_type_map_seq'), u.id, p.uom_type, now()
FROM png_uom p JOIN clinlims.unit_of_measure u ON u.name = p.name
WHERE p.uom_type <> '' AND NOT EXISTS (SELECT 1 FROM clinlims.uom_type_map m WHERE m.uom_id = u.id AND m.uom_type = p.uom_type);
SQL
echo "seed-units: $(psql -tAc 'select count(*) from clinlims.unit_of_measure') units present"
