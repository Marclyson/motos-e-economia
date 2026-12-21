"""Modelo semântico (TMDL) do painel: tabelas, relações e gravação.

Chamado por gerar_pbip.py. Tudo é gerado do zero a cada execução, com lineageTag estável (uuid5 do nome),
para o Power BI reconhecer os mesmos objetos depois de regenerar. As medidas ficam em medidas.py
(números), visuais_html.py (HTML dos visuais), conclusoes.py, rodapes.py e tour_medidas.py.
"""

import re
import uuid
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
PASTA_GOLD_PADRAO = r"C:\repo\motos-e-economia\gold" + "\\"


def uid(semente: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "motos-e-economia/" + semente))


def q(nome: str) -> str:
    """Nome de objeto TMDL, entre aspas simples quando precisa."""
    if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", nome):
        return nome
    return "'" + nome.replace("'", "''") + "'"


TIPO_M = {"string": "type text", "int64": "Int64.Type", "double": "type number", "date": "type date",
          "boolean": "type logical"}
# Dentro de "type table [...]" o M aceita só o tipo primitivo (text, number) ou uma expressão entre parênteses;
# "type text" ali dá "Esperava-se o token ','" ao abrir no Desktop.
TIPO_LINHA_M = {"string": "text", "int64": "(Int64.Type)", "double": "number", "date": "date", "boolean": "logical"}


class Col:
    """Coluna. origem: nome no Parquet (padrão: o próprio nome). m: expressão M de uma coluna nova
    (Table.AddColumn, depois de escolher as colunas). dax: coluna calculada no modelo."""

    def __init__(self, nome, origem=None, tipo="string", oculta=False, fmt=None, chave=False, ordenar=None,
                 desc=None, m=None, dax=None):
        self.nome, self.origem, self.tipo = nome, origem or nome, tipo
        self.oculta, self.fmt, self.chave, self.ordenar, self.desc = oculta, fmt, chave, ordenar, desc
        self.m, self.dax = m, dax

    def tmdl(self, tabela: str) -> str:
        tipo = "dateTime" if self.tipo == "date" else self.tipo
        t = f"\t/// {self.desc}\n" if self.desc else ""
        if self.dax:
            linhas = self.dax.strip("\n").split("\n")
            t += f"\tcolumn {q(self.nome)} =\n" + "".join(f"\t\t\t{linha}\n" for linha in linhas)
        else:
            t += f"\tcolumn {q(self.nome)}\n"
        t += f"\t\tdataType: {tipo}\n"
        if self.chave:
            t += "\t\tisKey\n"
        if self.oculta:
            t += "\t\tisHidden\n"
        fmt = self.fmt or ("dd/mm/yyyy" if self.tipo == "date" else None)
        if fmt:
            t += f"\t\tformatString: {fmt}\n"
        t += f"\t\tlineageTag: {uid(f'c/{tabela}/{self.nome}')}\n\t\tsummarizeBy: none\n"
        if not self.dax:
            t += f"\t\tsourceColumn: {self.nome}\n"
        if self.ordenar:
            t += f"\t\tsortByColumn: {q(self.ordenar)}\n"
        if self.tipo == "date":
            t += "\n\t\tannotation UnderlyingDateTimeDataType = Date\n"
        return t + "\n"


def m_indent(m: str) -> str:
    return "".join(f"\t\t\t\t{linha}\n" for linha in m.strip("\n").split("\n"))


def m_parquet(arquivo: str, cols: list[Col], filtro: str | None = None) -> str:
    lidas = [c for c in cols if not c.m and not c.dax]
    novas = [c for c in cols if c.m]
    origens = ", ".join(f'"{c.origem}"' for c in lidas)
    passos = [f'Fonte = Parquet.Document(File.Contents(PastaGold & "{arquivo}"))',
              f"Colunas = Table.SelectColumns(Fonte, {{{origens}}})"]
    ultimo = "Colunas"
    if filtro:
        passos.append(f"Linhas = Table.SelectRows({ultimo}, each {filtro})")
        ultimo = "Linhas"
    for k, c in enumerate(novas, 1):
        passos.append(f'Nova{k} = Table.AddColumn({ultimo}, "{c.nome}", each {c.m})')
        ultimo = f"Nova{k}"
    renomear = ", ".join(f'{{"{c.origem}", "{c.nome}"}}' for c in lidas if c.origem != c.nome)
    if renomear:
        passos.append(f"Nomes = Table.RenameColumns({ultimo}, {{{renomear}}})")
        ultimo = "Nomes"
    tipos = ", ".join(f'{{"{c.nome}", {TIPO_M[c.tipo]}}}' for c in lidas + novas)
    passos.append(f"Tipos = Table.TransformColumnTypes({ultimo}, {{{tipos}}})")
    return "let\n" + ",\n".join("    " + p for p in passos) + "\nin\n    Tipos"


def m_valor(v) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, str):
        return '"' + v.replace('"', '""') + '"'
    return repr(v)


def m_tabela_fixa(cols: list[Col], linhas: list[tuple]) -> str:
    tipo = ", ".join(f'#"{c.nome}" = {TIPO_LINHA_M[c.tipo]}' for c in cols)
    corpo = ",\n".join("        {" + ", ".join(m_valor(v) for v in linha) + "}" for linha in linhas)
    return f"let\n    Fonte = #table(\n        type table [{tipo}],\n        {{\n{corpo}\n        }})\nin\n    Fonte"


class Tabela:
    def __init__(self, nome, desc, cols, m, oculta=False):
        self.nome, self.desc, self.cols, self.m, self.oculta = nome, desc, cols, m, oculta
        self.medidas: list[str] = []

    def tmdl(self) -> str:
        t = f"/// {self.desc}\ntable {q(self.nome)}\n"
        if self.oculta:
            t += "\tisHidden\n"
        t += f"\tlineageTag: {uid('t/' + self.nome)}\n"
        t += "\n" + "".join(self.medidas) + "".join(c.tmdl(self.nome) for c in self.cols)
        t += f"\tpartition {q(self.nome)} = m\n\t\tmode: import\n\t\tsource =\n{m_indent(self.m)}\n"
        t += "\tannotation PBI_ResultType = Table\n"
        return t


def medida(nome, expr, fmt=None, pasta=None, desc=None, oculta=False) -> str:
    linhas = expr.strip("\n").split("\n")
    if len(linhas) == 1:
        t = f"\tmeasure {q(nome)} = {linhas[0]}\n"
    else:
        t = f"\tmeasure {q(nome)} =\n" + "".join(f"\t\t\t{linha}\n" for linha in linhas)
    if desc:
        t = f"\t/// {desc}\n" + t
    if fmt:
        t += f"\t\tformatString: {fmt}\n"
    if oculta:
        t += "\t\tisHidden\n"
    if pasta:
        t += f"\t\tdisplayFolder: {pasta}\n"
    return t + f"\t\tlineageTag: {uid('m/' + nome)}\n\n"


def dax_txt(s: str) -> str:
    """Literal de texto DAX."""
    return '"' + s.replace('"', '""') + '"'


# ----------------------------------------------------------------------------------------------
# Tabelas fixas
# ----------------------------------------------------------------------------------------------

UFS = [  # sigla, nome, região
    ("AC", "Acre", "Norte"), ("AL", "Alagoas", "Nordeste"), ("AM", "Amazonas", "Norte"), ("AP", "Amapá", "Norte"),
    ("BA", "Bahia", "Nordeste"), ("CE", "Ceará", "Nordeste"), ("DF", "Distrito Federal", "Centro-Oeste"),
    ("ES", "Espírito Santo", "Sudeste"), ("GO", "Goiás", "Centro-Oeste"), ("MA", "Maranhão", "Nordeste"),
    ("MG", "Minas Gerais", "Sudeste"), ("MS", "Mato Grosso do Sul", "Centro-Oeste"),
    ("MT", "Mato Grosso", "Centro-Oeste"), ("PA", "Pará", "Norte"), ("PB", "Paraíba", "Nordeste"),
    ("PE", "Pernambuco", "Nordeste"), ("PI", "Piauí", "Nordeste"), ("PR", "Paraná", "Sul"),
    ("RJ", "Rio de Janeiro", "Sudeste"), ("RN", "Rio Grande do Norte", "Nordeste"), ("RO", "Rondônia", "Norte"),
    ("RR", "Roraima", "Norte"), ("RS", "Rio Grande do Sul", "Sul"), ("SC", "Santa Catarina", "Sul"),
    ("SE", "Sergipe", "Nordeste"), ("SP", "São Paulo", "Sudeste"), ("TO", "Tocantins", "Norte"),
]

# Testes do pré-registro: o texto da coluna teste na gold (chave), código curto, rótulo no painel e ordem.
# test_pbip confere que todo teste da gold está aqui.
TESTES = [
    ("Motos vs PIB per capita (países, média 2015-2019)", "H1", "H1: motos × renda, países", 1),
    ("Spearman entre motos_media e pib_media (mesma amostra)", "H1_spearman", "Spearman, mesma amostra", 2),
    ("Sem países com quebra de série (status_motos = B em 2015-2019)", "H1_sem_quebra",
     "Sem países com quebra de série", 3),
    ("Painel 1994-2024, efeitos país e ano, erro agrupado por país", "H1_painel",
     "Dentro de cada país, 1994-2024", 4),
    ("Termo quadrático de ln(PIB per capita)", "H1_quadratico", "Termo quadrático da renda", 5),
    ("ln(motos_media / carros_media) contra ln(pib_media)", "H1_razao", "Razão moto/carro × renda", 6),
    ("Principal com urbanização e ln(densidade) como controles", "H1_controles",
     "Com urbanização e densidade", 7),
    ("Spearman participação motos vs PIB per capita (municípios 2022)", "H2", "H2: participação × renda, municípios",
     8),
    ("Participação vs ln(PIB per capita) com dummies de UF", "H2_uf", "Dentro de cada UF", 9),
    ("Sem o 1% menor e o 1% maior PIB per capita municipal", "H2_sem_extremos", "Sem o 1 % de cada ponta", 10),
    ("Spearman motos_por_mil vs PIB per capita (bootstrap igual)", "H2_motos_por_mil",
     "Motos por mil hab. × renda", 11),
]
GRUPO_TESTE = {"principal": "Principal", "robustez": "Robustez", "exploratório": "Exploratório"}

MEDIA_H1 = "Média 2015-2019 (teste H1)"
ANOS_CURVA = list(range(2024, 1993, -1))  # o ITF vai de 1994 a 2024
RECORTES = [(MEDIA_H1, 0, 0)] + [(str(a), a, k) for k, a in enumerate(ANOS_CURVA, 1)]

RECIFE, RECIFE_ROTULO = 2611606, "Recife (PE)"
TRAJETORIA_PADRAO = ["Japão", "Itália", "Coreia do Sul", "Índia", "Colômbia", "Brasil"]


# ----------------------------------------------------------------------------------------------
# Tabelas
# ----------------------------------------------------------------------------------------------

def tabelas() -> list[Tabela]:
    T = []

    pai = [Col("iso3", chave=True, oculta=True), Col("País", "nome"),
           Col("destacado", tipo="boolean", oculta=True),
           Col("grupo", oculta=True),
           Col("Destaque", m='if [destacado] then "Destacado" else "Outros países"',
               desc="Os 15 países destacados na Porta 1 e os demais do ITF/OCDE"),
           Col("Grupo de renda", m='if [grupo] = "emergente" then "Emergente" else if [grupo] = "desenvolvido" '
                                   'then "Desenvolvido" else "Outro"')]
    T.append(Tabela("Países", "Os 56 países do ITF/OCDE com o Brasil (gold/dim_pais)", pai,
                    m_parquet("dim_pais.parquet", pai)))

    ppa = [Col("iso3", oculta=True), Col("Ano", "ano", "int64", fmt="0"),
           Col("motos_por_mil", tipo="double", oculta=True, desc="Motos por mil habitantes (ITF 2WHEELERS; Brasil: "
               "motocicleta + motoneta da Senatran de 2013 em diante)"),
           Col("status_motos", oculta=True, desc="B = quebra de série no ITF"),
           Col("carros_por_mil", tipo="double", oculta=True),
           Col("pib_ppc", tipo="double", oculta=True, desc="PIB per capita PPC, dólar internacional de 2021"),
           Col("populacao", tipo="double", oculta=True),
           Col("parcial", tipo="boolean", oculta=True, desc="Ano incompleto (Brasil 2026)"),
           Col("Fonte da frota", "fonte_frota")]
    # uma linha por país e ano: o Brasil usa a Senatran de 2013 em diante e o ITF só antes (2010 a 2012)
    T.append(Tabela("Países por ano", "Frota e renda por país e ano, de 1994 a 2026 (gold/gold_pais_ano, Brasil "
                    "pela Senatran desde 2013)", ppa,
                    m_parquet("gold_pais_ano.parquet", ppa,
                              filtro='not ([iso3] = "BRA" and [fonte_frota] = "ITF" and [ano] >= 2013)')))

    am = [Col("iso3", oculta=True), Col("n_anos", tipo="int64", oculta=True),
          Col("motos_media", tipo="double", oculta=True), Col("carros_media", tipo="double", oculta=True),
          Col("pib_media", tipo="double", oculta=True), Col("populacao_media", tipo="double", oculta=True),
          Col("quebra", tipo="boolean", oculta=True)]
    T.append(Tabela("Amostra do H1", "Os 48 países do teste H1, com a média de 2015 a 2019 (gold/amostra_h1)", am,
                    m_parquet("amostra_h1.parquet", am), oculta=True))

    cur = [Col("pib_ppc", tipo="double", oculta=True), Col("motos_prevista", tipo="double", oculta=True)]
    T.append(Tabela("Curva do H1", "Reta do H1 em escala log, 50 pontos (gold/curva_ajustada)", cur,
                    m_parquet("curva_ajustada.parquet", cur), oculta=True))

    br = [Col("ano", tipo="int64", oculta=True), Col("fonte_frota", oculta=True),
          Col("motos_por_mil", tipo="double", oculta=True), Col("carros_por_mil", tipo="double", oculta=True)]
    T.append(Tabela("Brasil nas duas fontes", "Brasil em 2013 e 2014 pelo ITF e pela Senatran (gold/gold_pais_ano)",
                    br, m_parquet("gold_pais_ano.parquet", [Col("iso3", oculta=True)] + br,
                                  filtro='[iso3] = "BRA" and [ano] >= 2013 and [ano] <= 2014'), oculta=True))

    rec = [Col("Recorte", ordenar="ordem_recorte", desc="Média de 2015 a 2019 (a amostra do teste H1) ou um ano"),
           Col("ano_recorte", tipo="int64", oculta=True, desc="0 na média de 2015 a 2019"),
           Col("ordem_recorte", tipo="int64", oculta=True)]
    T.append(Tabela("Recortes da curva", "Média do H1 ou um ano de 1994 a 2024, para as páginas A curva e Moto ou "
                    "carro (tabela solta)", rec, m_tabela_fixa(rec, RECORTES)))

    uf_m = ('let\n    Fonte = #table(\n        type table [#"sigla" = text, #"nome_uf" = text, #"regiao_uf" = text],\n'
            '        {\n' + ",\n".join("            {" + ", ".join(m_valor(v) for v in u) + "}" for u in UFS)
            + '\n        })\nin\n    Fonte')
    lug_m = (
        "let\n"
        '    Paises = Parquet.Document(File.Contents(PastaGold & "dim_pais.parquet")),\n'
        '    P = Table.FromRecords(List.Transform(Table.ToRecords(Paises), each [chave = [iso3], Lugar = [nome],\n'
        '        tipo = "País", destaque = if [destacado] then "Destacado" else "Outros países"])),\n'
        '    U = Table.FromRecords(List.Transform(Table.ToRecords(UFs), each [chave = [sigla],\n'
        '        Lugar = [sigla] & " · " & [nome_uf], tipo = "UF", destaque = "UF"])),\n'
        "    Juntos = Table.Combine({P, U}),\n"
        '    Tipos = Table.TransformColumnTypes(Juntos, {{"chave", type text}, {"Lugar", type text}, '
        '{"tipo", type text}, {"destaque", type text}})\n'
        "in\n    Tipos")
    T.append(Tabela("UFs", "As 27 unidades da federação com nome e região", [
        Col("sigla", chave=True, oculta=True), Col("nome_uf", oculta=True), Col("regiao_uf", oculta=True)], uf_m,
        oculta=True))
    T.append(Tabela("Lugares", "Países e UFs no mesmo eixo, para a página Moto ou carro (tabela solta)", [
        Col("chave", oculta=True, desc="iso3 do país ou sigla da UF"), Col("Lugar"),
        Col("tipo", oculta=True, desc="País ou UF"), Col("destaque", oculta=True)], lug_m))

    mun = [Col("codigo_ibge", tipo="int64", chave=True, oculta=True), Col("Município", "municipio"),
           Col("UF", "uf"), Col("Região", "regiao"),
           Col("latitude", tipo="double", oculta=True, desc="Centroide do município (API de malhas do IBGE)"),
           Col("longitude", tipo="double", oculta=True),
           Col("Município (UF)", m='[municipio] & " (" & [uf] & ")"',
               desc="Nome com a UF: há nomes repetidos entre estados")]
    T.append(Tabela("Municípios", "Os 5.571 municípios do IBGE com região e centroide (gold/dim_municipio)", mun,
                    m_parquet("dim_municipio.parquet", mun)))

    mua = [Col("codigo_ibge", tipo="int64", oculta=True), Col("Ano", "ano", "int64", fmt="0",
                                                               desc="Frota de dezembro; 2026 até o último mês"),
           Col("parcial", tipo="boolean", oculta=True), Col("motos", tipo="int64", oculta=True),
           Col("ciclomotor", tipo="int64", oculta=True), Col("automoveis", tipo="int64", oculta=True),
           Col("carros", tipo="int64", oculta=True, desc="Automóvel + camioneta + caminhonete"),
           Col("total", tipo="int64", oculta=True), Col("populacao", tipo="int64", oculta=True),
           Col("pib_per_capita", tipo="double", oculta=True, desc="PIB municipal corrente ÷ população, em R$")]
    T.append(Tabela("Municípios por ano", "Frota de dezembro, população e PIB per capita por município, 2013 a 2026 "
                    "(gold/gold_municipio_ano)", mua, m_parquet("gold_municipio_ano.parquet", mua)))

    fro = [Col("codigo_ibge", tipo="int64", oculta=True, desc="Vazio nas linhas MUNICIPIO NAO INFORMADO"),
           Col("uf", oculta=True), Col("data", tipo="date", oculta=True),
           Col("motos", tipo="int64", oculta=True, desc="Motocicleta + motoneta"),
           Col("ciclomotor", tipo="int64", oculta=True), Col("automoveis", tipo="int64", oculta=True),
           Col("carros", tipo="int64", oculta=True), Col("total", tipo="int64", oculta=True)]
    T.append(Tabela("Frota mensal", "Frota da Senatran por município e mês, jan/2013 a out/2026 "
                    "(gold/gold_frota_municipio_mes)", fro, m_parquet("gold_frota_municipio_mes.parquet", fro),
                    oculta=True))

    mes_m = ("let\n"
             '    Fonte = Parquet.Document(File.Contents(PastaGold & "gold_frota_municipio_mes.parquet")),\n'
             '    Datas = Table.Distinct(Table.SelectColumns(Fonte, {"data"})),\n'
             '    Nomes = Table.RenameColumns(Datas, {{"data", "Mês"}}),\n'
             '    Tipos = Table.TransformColumnTypes(Nomes, {{"Mês", type date}})\n'
             "in\n    Tipos")
    T.append(Tabela("Meses", "Os meses publicados pela Senatran", [
        Col("Mês", tipo="date", chave=True, fmt="mmm/yyyy")], mes_m))

    tst = [Col("hipotese", oculta=True), Col("teste", oculta=True), Col("rotulo", oculta=True),
           Col("estatistica", oculta=True), Col("valor", tipo="double", oculta=True),
           Col("ic_inf", tipo="double", oculta=True), Col("ic_sup", tipo="double", oculta=True),
           Col("p", tipo="double", oculta=True), Col("n", tipo="int64", oculta=True),
           Col("sinal_esperado", oculta=True), Col("confirma", tipo="boolean", oculta=True)]
    T.append(Tabela("Testes", "Resultado dos 11 testes do pré-registro, fixos (gold/resultado_testes)", tst,
                    m_parquet("resultado_testes.parquet", tst), oculta=True))

    rot = [Col("teste_gold", chave=True, oculta=True), Col("codigo", oculta=True), Col("Teste", ordenar="ordem_teste"),
           Col("ordem_teste", tipo="int64", oculta=True)]
    T.append(Tabela("Rótulos dos testes", "Código curto, rótulo e ordem de cada teste do pré-registro", rot,
                    m_tabela_fixa(rot, TESTES)))

    fon = [Col("Fonte", "fonte"), Col("Conjunto", "conjunto"), Col("URL", "url"), Col("Licença", "licenca")]
    T.append(Tabela("Fontes", "Fontes de dados e licenças (gold/dim_fonte)", fon, m_parquet("dim_fonte.parquet", fon)))

    T.append(Tabela("_Medidas", "Medidas do painel", [Col("_", oculta=True)],
                    'let\n    Fonte = #table(type table [#"_" = text], {})\nin\n    Fonte'))
    return T


RELACOES = [  # muitos -> um
    ("Países por ano", "iso3", "Países", "iso3"),
    ("Amostra do H1", "iso3", "Países", "iso3"),
    ("Municípios por ano", "codigo_ibge", "Municípios", "codigo_ibge"),
    ("Frota mensal", "codigo_ibge", "Municípios", "codigo_ibge"),
    ("Frota mensal", "data", "Meses", "Mês"),
    ("Testes", "teste", "Rótulos dos testes", "teste_gold"),
]


# ----------------------------------------------------------------------------------------------
# Gravação
# ----------------------------------------------------------------------------------------------

def gravar(pasta_sm: Path, medidas: list[str]) -> list[Tabela]:
    d = pasta_sm / "definition"
    if d.exists():
        for f in sorted(d.rglob("*"), reverse=True):
            f.unlink() if f.is_file() else f.rmdir()
    (d / "tables").mkdir(parents=True, exist_ok=True)

    def wr(p: Path, t: str):
        p.write_text(t, encoding="utf-8", newline="\n")

    wr(pasta_sm / "definition.pbism", """{
  "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
  "version": "4.2",
  "settings": {
    "qnaEnabled": false
  }
}
""")
    wr(d / "database.tmdl", "database\n\tcompatibilityLevel: 1601\n\n")
    T = tabelas()
    next(t for t in T if t.nome == "_Medidas").medidas = medidas
    ordem = ", ".join(f'"{t.nome}"' for t in T)
    wr(d / "model.tmdl", "model Model\n\tculture: pt-BR\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n"
       "\tdiscourageImplicitMeasures\n\tsourceQueryCulture: pt-BR\n\tdataAccessOptions\n\t\tlegacyRedirects\n"
       "\t\treturnErrorValuesAsNull\n\n"
       "annotation __PBI_TimeIntelligenceEnabled = 0\n\n"
       f"annotation PBI_QueryOrder = [\"PastaGold\",{ordem}]\n\n"
       "annotation PBI_ProTooling = [\"DevMode\"]\n\n"
       + "".join(f"ref table {q(t.nome)}\n" for t in T) + "\n")
    wr(d / "expressions.tmdl",
       f'/// Pasta com os Parquet da camada gold (python -m mee.exportar grava em gold/)\n'
       f'expression PastaGold = "{PASTA_GOLD_PADRAO}" meta [IsParameterQuery = true, Type = "Text", '
       f'IsParameterQueryRequired = true]\n\tlineageTag: {uid("e/PastaGold")}\n\n'
       f'\tannotation PBI_ResultType = Text\n\n')
    rel = ""
    for fa, fc, da, dc in RELACOES:
        rel += (f"relationship {uid(f'r/{fa}/{fc}')}\n\tfromColumn: {q(fa)}.{q(fc)}\n"
                f"\ttoColumn: {q(da)}.{q(dc)}\n\n")
    wr(d / "relationships.tmdl", rel)
    for t in T:
        wr(d / "tables" / f"{t.nome}.tmdl", t.tmdl())
    return T
