# Pré-registro: motos-e-economia

Escrito em 2026-12-20, antes de qualquer código que cruze frota e renda. Vai para o repositório no primeiro Pull Request (T1), num commit próprio, e não muda depois sem uma seção "Mudanças" com data e motivo.

## O que já foi visto antes deste texto

Para ser honesto com o leitor do case:

- Na conferência de fontes (etapa 1), o Claude imprimiu a tabela de 2022 do ITF com motos por mil habitantes e PIB per capita PPC dos 52 países, só para medir a cobertura por faixa de renda. Nenhuma correlação ou regressão foi calculada.
- Também viu números soltos: a série do Japão (132 motos por mil habitantes em 1994, 84 em 2024), os totais de PE, do Recife e do Brasil em jan/2013, dez/2014 e out/2026, e o Brasil do ITF de 2010 a 2014.
- Nada do cruzamento entre municípios (H2) foi olhado.

## Definições

- Motos (Brasil): `MOTOCICLETA + MOTONETA` da Senatran. Ciclomotor fica à parte (decisão 3 da Porta 1), porque o registro dele salta de 1.126 para 58.279 em PE entre 2013 e 2026.
- Carros (Brasil, só para a razão moto/carro e para pôr o Brasil ao lado dos países do ITF): `AUTOMOVEL + CAMIONETA + CAMINHONETE`. Em dez/2014 dá 280,7 por mil habitantes, contra 273,7 do ITF ("CARS"); só automóvel daria 236,5. Para comparar com o Detran-PE, usa-se `AUTOMOVEL`, com o nome "automóveis".
- Motos (países): `2WHEELERS` do ITF, motos por mil habitantes (`UNIT_MEASURE = 10P3HB`). Carros: `CARS`, mesma unidade.
- Frota de um ano: a de dezembro. Em 2026, o último mês publicado, marcado como parcial.
- Renda (países): PIB per capita PPC em dólar internacional constante de 2021 (Banco Mundial, `NY.GDP.PCAP.PP.KD`), sempre em log natural.
- Renda (municípios): PIB a preços correntes do IBGE (tabela 5938) dividido pela população do mesmo ano.
- População municipal: estimativa do IBGE (tabela 6579); 2022 do Censo (tabela 4709); 2023 por interpolação geométrica entre 2022 e 2024.

## H1: motos e renda entre países (principal)

Amostra: países do ITF com motos por mil habitantes e PIB PPC no Banco Mundial. Fora: países com menos de 1 milhão de habitantes (microestados como Liechtenstein, Luxemburgo, Malta e Islândia). O Brasil entra com a série da Senatran.

Teste principal: regressão em corte transversal com a média de 2015 a 2019 de cada país (cinco anos antes da pandemia, com a cobertura mais estável):

`ln(motos por mil hab.) = a + b · ln(PIB PPC) + erro`

- H1: b < 0. O relatório mostra b, o intervalo de 95% (erro robusto HC3) e o p bilateral. Alfa de 5%.
- Leitura combinada antes do resultado: com quase nenhum país abaixo de US$ 15 mil, este teste fala só do lado de renda média alta e alta. Um b perto de zero vai ser apresentado como "nesta faixa de renda, a renda não ordena os países", com o intervalo dizendo até onde os dados descartam uma inclinação.

Robustez, com o mesmo sinal esperado:

1. Spearman entre as duas variáveis, com a mesma amostra.
2. Sem os países que têm quebra de série (`OBS_STATUS = B`) dentro de 2015 a 2019.
3. Painel dentro de cada país, de 1994 a 2024: `ln(motos) = b · ln(PIB PPC) + efeito país + efeito ano`, com erro agrupado por país. Responde se os países que enriquecem perdem motos ao longo do tempo.

Exploratório (rótulo "exploratório" no painel, nenhum vira manchete): termo quadrático em ln(PIB PPC); razão moto/carro contra a renda; urbanização e densidade como controle.

## H2: motos e renda entre os municípios brasileiros

Ano: 2022, o único com população do Censo, PIB municipal e frota de dezembro no mesmo ano.

Teste principal: correlação de Spearman entre a participação das motos na frota (motos ÷ `TOTAL`) e o PIB per capita municipal, com todos os municípios que têm código do IBGE. H2: rho < 0. Relatório: rho, intervalo de 95% por bootstrap (10.000 reamostras, semente 2026) e p.

Robustez:

1. Regressão `participação = a + b · ln(PIB per capita) + efeito UF`, para ver se a relação vale dentro de cada estado, e não só entre Nordeste e Sul.
2. Motos por mil habitantes no lugar da participação.
3. Sem o 1% de municípios com maior e menor PIB per capita (sedes de refinaria, de royalties ou de grandes usinas distorcem a renda).

## H3: Recife e Pernambuco (descritiva)

Sem teste de hipótese. O painel mostra a série mensal de jan/2013 até o último mês publicado e o crescimento acumulado de motos e de automóveis. Marcos de calendário (chegada dos aplicativos de entrega e de moto ao Recife) só entram com fonte primária e data, conferidos na etapa 3; o painel não atribui a virada a nenhum deles.

## Regras que não mudam depois de ver o resultado

- Nenhuma métrica, ano ou amostra nova vira teste principal depois do cruzamento. O que surgir depois entra como exploratório.
- Semente fixa (2026) em todo bootstrap.
- Todos os testes acima aparecem no painel e no case, com o resultado que tiverem.
