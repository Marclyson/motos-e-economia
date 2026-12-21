-- Frota por município e mês com colunas agregadas de tipos de veículo.
-- Todas as linhas da silver entram, inclusive as sem código do IBGE (contam na UF e no Brasil, nunca num município).
CREATE OR REPLACE TABLE gold_frota_municipio_mes AS
SELECT
    codigo_ibge,
    uf,
    municipio,
    ano,
    mes,
    data,
    (motocicleta + motoneta) AS motos,
    ciclomotor,
    automovel AS automoveis,
    (automovel + camioneta + caminhonete) AS carros,
    total,
    CASE WHEN total = 0 THEN NULL ELSE (motocicleta + motoneta) * 1.0 / total END AS participacao_motos
FROM frota_municipio_mes
ORDER BY ano, mes, uf, municipio;
