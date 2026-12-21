-- Municípios do IBGE com a região pelo primeiro dígito do código:
-- 1 Norte, 2 Nordeste, 3 Sudeste, 4 Sul, 5 Centro-Oeste.
-- Latitude e longitude do centroide (referencias/municipios_centroides.csv, API de malhas do IBGE, caminho
-- injetado por mee.transformar.py), para o mapa de pontos do painel.
CREATE OR REPLACE TABLE dim_municipio AS
SELECT
    i.codigo_ibge,
    i.nome AS municipio,
    i.uf,
    CASE i.codigo_ibge // 1000000
        WHEN 1 THEN 'Norte'
        WHEN 2 THEN 'Nordeste'
        WHEN 3 THEN 'Sudeste'
        WHEN 4 THEN 'Sul'
        WHEN 5 THEN 'Centro-Oeste'
    END AS regiao,
    c.latitude,
    c.longitude
FROM ref_municipio_ibge i
LEFT JOIN read_csv(?, header = true,
                   columns = {'codigo_ibge': 'INTEGER', 'latitude': 'DOUBLE', 'longitude': 'DOUBLE'}) c
    ON c.codigo_ibge = i.codigo_ibge
ORDER BY i.codigo_ibge;
