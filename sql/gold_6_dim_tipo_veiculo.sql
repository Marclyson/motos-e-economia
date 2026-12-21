-- Dimensão de tipo de veículo: uma linha por coluna de frota_municipio_mes (total de fora), com grupo.
CREATE OR REPLACE TABLE dim_tipo_veiculo AS
SELECT 'automovel' AS tipo_veiculo, 'carro' AS grupo UNION ALL
SELECT 'bonde', 'outro' UNION ALL
SELECT 'caminhao', 'outro' UNION ALL
SELECT 'caminhao_trator', 'outro' UNION ALL
SELECT 'caminhonete', 'carro' UNION ALL
SELECT 'camioneta', 'carro' UNION ALL
SELECT 'chassi_plataf', 'outro' UNION ALL
SELECT 'ciclomotor', 'ciclomotor' UNION ALL
SELECT 'micro_onibus', 'outro' UNION ALL
SELECT 'motocicleta', 'moto' UNION ALL
SELECT 'motoneta', 'moto' UNION ALL
SELECT 'onibus', 'outro' UNION ALL
SELECT 'quadriciclo', 'outro' UNION ALL
SELECT 'reboque', 'outro' UNION ALL
SELECT 'semi_reboque', 'outro' UNION ALL
SELECT 'side_car', 'outro' UNION ALL
SELECT 'outros', 'outro' UNION ALL
SELECT 'trator_estei', 'outro' UNION ALL
SELECT 'trator_rodas', 'outro' UNION ALL
SELECT 'triciclo', 'outro' UNION ALL
SELECT 'utilitario', 'outro'
ORDER BY tipo_veiculo;
