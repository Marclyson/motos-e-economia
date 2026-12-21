-- População e PIB dos municípios por ano: um registro por município e ano.
-- FULL JOIN: município-ano que só tem população ou só tem PIB também entra, com o lado que falta nulo.
CREATE OR REPLACE TABLE municipio_ano AS
SELECT
    coalesce(p.codigo_ibge, b.codigo_ibge) AS codigo_ibge,
    coalesce(p.ano, b.ano) AS ano,
    p.populacao AS populacao,
    p.fonte AS fonte_populacao,
    b.valor AS pib_mil_reais,
    CASE WHEN p.populacao IS NOT NULL AND b.valor IS NOT NULL THEN b.valor * 1000.0 / p.populacao ELSE NULL END AS pib_per_capita
FROM ibge_populacao p
FULL JOIN bronze_ibge_pib b ON p.codigo_ibge = b.codigo_ibge AND p.ano = b.ano;
