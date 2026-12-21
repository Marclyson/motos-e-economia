-- Dimensão de países, de ref_pais.
CREATE OR REPLACE TABLE dim_pais AS
SELECT iso3, nome, destacado, grupo
FROM ref_pais
ORDER BY iso3;
