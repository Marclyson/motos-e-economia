-- Um registro por país e ano com frota (ITF) e indicadores do Banco Mundial.
-- Só entram países de paises.csv e anos que tenham motos ou carros no ITF.
-- Os indicadores do Banco Mundial entram por LEFT JOIN (nulos quando faltam).
CREATE OR REPLACE TABLE pais_ano AS
WITH frota AS (
    SELECT
        iso3,
        ano,
        max(CASE WHEN tipo = 'motos' THEN valor END) AS motos_por_mil,
        max(CASE WHEN tipo = 'motos' THEN status END) AS status_motos,
        max(CASE WHEN tipo = 'carros' THEN valor END) AS carros_por_mil,
        max(CASE WHEN tipo = 'carros' THEN status END) AS status_carros
    FROM bronze_itf
    GROUP BY iso3, ano
)
SELECT
    r.iso3 AS iso3,
    r.nome AS nome,
    r.destacado AS destacado,
    r.grupo AS grupo,
    f.ano AS ano,
    f.motos_por_mil AS motos_por_mil,
    f.status_motos AS status_motos,
    f.carros_por_mil AS carros_por_mil,
    f.status_carros AS status_carros,
    p.valor AS pib_ppc,
    po.valor AS populacao,
    u.valor AS urbanizacao,
    d.valor AS densidade,
    'ITF' AS fonte_frota
FROM frota f
JOIN ref_pais r ON r.iso3 = f.iso3
LEFT JOIN bronze_bm p ON p.iso3 = f.iso3 AND p.ano = f.ano AND p.indicador = 'NY.GDP.PCAP.PP.KD'
LEFT JOIN bronze_bm po ON po.iso3 = f.iso3 AND po.ano = f.ano AND po.indicador = 'SP.POP.TOTL'
LEFT JOIN bronze_bm u ON u.iso3 = f.iso3 AND u.ano = f.ano AND u.indicador = 'SP.URB.TOTL.IN.ZS'
LEFT JOIN bronze_bm d ON d.iso3 = f.iso3 AND d.ano = f.ano AND d.indicador = 'EN.POP.DNST'
ORDER BY r.iso3, f.ano;
