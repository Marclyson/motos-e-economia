-- Frota por município e mês com o código do IBGE.
-- Se a Senatran republicar um mês com outro conteúdo, o bronze guarda as duas versões; aqui vale a mais recente.
-- Linhas sem município (MUNICIPIO NAO INFORMADO e o distrito de Ibitiúva) ficam com codigo_ibge nulo: contam
-- no total da UF e do Brasil, nunca num município.
CREATE OR REPLACE TABLE frota_municipio_mes AS
WITH versao AS (
    SELECT ano, mes, max(_data_extracao) AS _data_extracao
    FROM bronze_senatran_frota
    GROUP BY ano, mes
)
SELECT
    r.codigo_ibge,
    b.uf,
    coalesce(i.nome, b.municipio) AS municipio,
    b.municipio AS municipio_senatran,
    b.ano,
    b.mes,
    make_date(b.ano, b.mes, 1) AS data,
    b.total, b.automovel, b.bonde, b.caminhao, b.caminhao_trator, b.caminhonete, b.camioneta,
    b.chassi_plataf, b.ciclomotor, b.micro_onibus, b.motocicleta, b.motoneta, b.onibus, b.quadriciclo,
    b.reboque, b.semi_reboque, b.side_car, b.outros, b.trator_estei, b.trator_rodas, b.triciclo, b.utilitario,
    b._arquivo,
    b._data_extracao
FROM bronze_senatran_frota b
JOIN versao v USING (ano, mes, _data_extracao)
JOIN ref_municipio_senatran r ON r.uf = b.uf AND r.municipio = b.municipio
LEFT JOIN ref_municipio_ibge i ON i.codigo_ibge = r.codigo_ibge
ORDER BY b.ano, b.mes, b.uf, municipio;
