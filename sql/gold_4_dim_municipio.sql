-- Municípios do IBGE com a região pelo primeiro dígito do código:
-- 1 Norte, 2 Nordeste, 3 Sudeste, 4 Sul, 5 Centro-Oeste.
CREATE OR REPLACE TABLE dim_municipio AS
SELECT
    codigo_ibge,
    nome AS municipio,
    uf,
    CASE codigo_ibge // 1000000
        WHEN 1 THEN 'Norte'
        WHEN 2 THEN 'Nordeste'
        WHEN 3 THEN 'Sudeste'
        WHEN 4 THEN 'Sul'
        WHEN 5 THEN 'Centro-Oeste'
    END AS regiao
FROM ref_municipio_ibge
ORDER BY codigo_ibge;
