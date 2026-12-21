# Motos e economia

Quantas motos um país tem diz algo sobre a renda dele? A frota de duas rodas do Brasil, de Pernambuco e do Recife, de 2013 a 2026, comparada com a renda dos municípios e com cerca de 50 países.

## Como rodar

```
make install
make carga
make gold
make analise
make test
```

Os arquivos de 2015 e 2016 da Senatran vêm em .rar: é preciso o bsdtar (no Windows já vem como tar.exe; no Linux, pacote libarchive-tools).

## Pré-registro

Os testes foram fixados em pre-registro.md antes de cruzar frota e renda.

## Dados

- Senatran, frota de veículos por município e tipo (gov.br/transportes), domínio público;
- IBGE, população e PIB dos municípios (SIDRA), uso com citação da fonte;
- Banco Mundial, PIB per capita PPC (World Development Indicators), CC BY 4.0;
- ITF/OCDE, motos e carros por mil habitantes (Transport equipment indicators), uso com referência à fonte.

Código sob MIT. Projeto de estudo com dados abertos, sem relação com a Senatran, o IBGE, o Banco Mundial ou a OCDE.
