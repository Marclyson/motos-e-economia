# Motos e economia

Quantas motos um país tem diz algo sobre a renda dele? A frota de duas rodas do Brasil, de Pernambuco e do Recife, de 2013 a 2026, comparada com a renda dos municípios e com cerca de 50 países.

- Case com os resultados: https://projetos.domeanalytics.com.br/motos-e-economia/
- Painel publicado: https://projetos.domeanalytics.com.br/projetos/demos/motos-e-economia/

## Como rodar

```
make install
make carga
make gold
make analise
make painel
make test
```

Os arquivos de 2015 e 2016 da Senatran vêm em .rar: é preciso o bsdtar (no Windows já vem como tar.exe; no Linux, pacote libarchive-tools).

## Painel

O painel do Power BI fica em `powerbi/MotosEconomia.pbip` e sai de `scripts/pbip/gerar_pbip.py` (`make painel`, com o Power BI Desktop fechado). São seis páginas: a curva dos países, as trajetórias de 1994 a 2025, motos por carro em países e UFs, o Brasil por município, o Recife em foco e a página Como ler. Cada página tem a gaveta de filtros e o botão Documentação, que abre um tour pelos gráficos. O modelo lê a pasta `gold/` pelo parâmetro `PastaGold`: ao abrir em outro computador, troque o caminho em Transformar dados > Editar parâmetros e clique em Atualizar.

## Pré-registro

Os testes foram fixados em pre-registro.md antes de cruzar frota e renda.

## Dados

- Senatran, frota de veículos por município e tipo (gov.br/transportes), domínio público;
- IBGE, centroides dos municípios (API de malhas), para o mapa;
- IBGE, população e PIB dos municípios (SIDRA), uso com citação da fonte;
- Banco Mundial, PIB per capita PPC (World Development Indicators), CC BY 4.0;
- ITF/OCDE, motos e carros por mil habitantes (Transport equipment indicators), uso com referência à fonte.

## Segurança

O projeto não usa segredo: todas as fontes são abertas e sem chave, e não há variável de ambiente para configurar. O `.env` fica fora do Git por prevenção. As planilhas da Senatran que vêm compactadas só são extraídas depois de conferir o nome de cada arquivo do pacote. O Dependabot avisa das atualizações de pacotes e de Actions.

## Licença

Código sob MIT. Projeto de estudo com dados abertos, sem relação com a Senatran, o IBGE, o Banco Mundial ou a OCDE.
