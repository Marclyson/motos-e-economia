-- País-ano: ITF (pais_ano) mais o Brasil da Senatran, uma linha por ano de 2013 a 2026.
-- motos_por_mil e carros_por_mil do Brasil usam TODAS as linhas do mês de referência
-- (inclusive as sem código do IBGE) sobre a população municipal do mesmo ano.
-- Chave única: (iso3, ano, fonte_frota).
CREATE OR REPLACE TABLE gold_pais_ano AS
WITH mes_ref AS (
    SELECT ano,
           CASE WHEN max(CASE WHEN mes = 12 THEN 1 ELSE 0 END) = 1 THEN 12 ELSE max(mes) END AS mes_referencia,
           max(CASE WHEN mes = 12 THEN 1 ELSE 0 END) = 0 AS parcial
    FROM frota_municipio_mes
    GROUP BY ano
),
brasil AS (
    SELECT
        f.ano,
        mr.mes_referencia,
        mr.parcial,
        sum(f.motocicleta + f.motoneta) AS motos,
        sum(f.automovel + f.camioneta + f.caminhonete) AS carros
    FROM frota_municipio_mes f
    JOIN mes_ref mr ON mr.ano = f.ano AND mr.mes_referencia = f.mes
    GROUP BY f.ano, mr.mes_referencia, mr.parcial
),
pop_mun AS (
    SELECT ano, sum(populacao) AS populacao_municipios
    FROM municipio_ano
    GROUP BY ano
)
SELECT
    'BRA' AS iso3,
    'Brasil' AS nome,
    true AS destacado,
    'emergente' AS grupo,
    b.ano AS ano,
    CASE WHEN p.populacao_municipios IS NULL OR p.populacao_municipios = 0 THEN NULL
         ELSE b.motos * 1000.0 / p.populacao_municipios END AS motos_por_mil,
    NULL::VARCHAR AS status_motos,
    CASE WHEN p.populacao_municipios IS NULL OR p.populacao_municipios = 0 THEN NULL
         ELSE b.carros * 1000.0 / p.populacao_municipios END AS carros_por_mil,
    NULL::VARCHAR AS status_carros,
    g.valor AS pib_ppc,
    h.valor AS populacao,
    u.valor AS urbanizacao,
    d.valor AS densidade,
    b.parcial,
    'Senatran' AS fonte_frota
FROM brasil b
LEFT JOIN pop_mun p ON p.ano = b.ano
LEFT JOIN bronze_bm g ON g.iso3 = 'BRA' AND g.ano = b.ano AND g.indicador = 'NY.GDP.PCAP.PP.KD'
LEFT JOIN bronze_bm h ON h.iso3 = 'BRA' AND h.ano = b.ano AND h.indicador = 'SP.POP.TOTL'
LEFT JOIN bronze_bm u ON u.iso3 = 'BRA' AND u.ano = b.ano AND u.indicador = 'SP.URB.TOTL.IN.ZS'
LEFT JOIN bronze_bm d ON d.iso3 = 'BRA' AND d.ano = b.ano AND d.indicador = 'EN.POP.DNST'
UNION ALL
SELECT
    iso3, nome, destacado, grupo, ano,
    motos_por_mil, status_motos, carros_por_mil, status_carros,
    pib_ppc, populacao, urbanizacao, densidade,
    false AS parcial, fonte_frota
FROM pais_ano
ORDER BY iso3, ano, fonte_frota;

ALTER TABLE gold_pais_ano ADD CONSTRAINT gold_pais_ano_chave_unica UNIQUE (iso3, ano, fonte_frota);
