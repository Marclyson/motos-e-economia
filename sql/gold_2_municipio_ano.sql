-- Frota do município no mês de referência do ano: dezembro, ou o maior mês publicado quando
-- não há dezembro (ano parcial). Só entram municípios com código do IBGE.
CREATE OR REPLACE TABLE gold_municipio_ano AS
WITH ref AS (
    SELECT ano,
           max(mes) AS mes_max,
           max(CASE WHEN mes = 12 THEN 1 ELSE 0 END) AS tem_dezembro
    FROM frota_municipio_mes
    GROUP BY ano
),
mes_ref AS (
    SELECT ano,
           CASE WHEN tem_dezembro = 1 THEN 12 ELSE mes_max END AS mes_referencia,
           tem_dezembro = 0 AS parcial
    FROM ref
)
SELECT
    f.codigo_ibge,
    f.uf,
    f.municipio,
    f.ano,
    mr.mes_referencia,
    mr.parcial,
    f.motos,
    f.ciclomotor,
    f.automoveis,
    f.carros,
    f.total,
    f.participacao_motos,
    m.populacao,
    m.fonte_populacao,
    m.pib_per_capita,
    f.motos * 1000.0 / m.populacao AS motos_por_mil,
    f.carros * 1000.0 / m.populacao AS carros_por_mil
FROM gold_frota_municipio_mes f
JOIN mes_ref mr ON mr.ano = f.ano AND mr.mes_referencia = f.mes
LEFT JOIN municipio_ano m ON m.codigo_ibge = f.codigo_ibge AND m.ano = f.ano
WHERE f.codigo_ibge IS NOT NULL
ORDER BY f.codigo_ibge, f.ano;
