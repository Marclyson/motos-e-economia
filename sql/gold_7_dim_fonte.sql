-- Fontes de dados, lido de referencias/fontes.csv (caminho injetado por mee.transformar.py).
CREATE OR REPLACE TABLE dim_fonte AS
SELECT fonte, conjunto, url, licenca
FROM read_csv(?, header = true,
              columns = {'fonte': 'VARCHAR', 'conjunto': 'VARCHAR', 'url': 'VARCHAR', 'licenca': 'VARCHAR'})
ORDER BY fonte;
