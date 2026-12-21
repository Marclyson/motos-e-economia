"""Leitura do PBIP para os validadores: tabelas, colunas e medidas do TMDL, páginas e visuais do PBIR."""

import copy
import json
import re
from dataclasses import dataclass, field, replace
from pathlib import Path


@dataclass
class Medida:
    tabela: str
    nome: str
    expressao: str
    arquivo: str
    calculada: bool = False  # coluna calculada em vez de medida


@dataclass
class Modelo:
    tabelas: dict[str, set] = field(default_factory=dict)  # tabela -> colunas
    medidas: list[Medida] = field(default_factory=list)

    @property
    def nomes_medidas(self) -> set:
        return {m.nome for m in self.medidas if not m.calculada}


@dataclass
class Visual:
    pagina: str
    nome: str
    tipo: str
    x: float
    y: float
    w: float
    h: float
    oculto: bool
    grupo: str | None
    json: dict

    @property
    def caixa(self):
        return (self.x, self.y, self.x + self.w, self.y + self.h)


def _nome(token: str) -> str:
    token = token.strip()
    if token.startswith("'") and token.endswith("'"):
        return token[1:-1].replace("''", "'")
    return token


def _indent(linha: str) -> int:
    return len(linha) - len(linha.lstrip("\t"))


RE_OBJ = re.compile(r"^(\t*)(measure|column)\s+('(?:[^']|'')+'|[^\s=]+)\s*(=\s*(.*))?$")


def ler_modelo(pasta_sm: Path) -> Modelo:
    """pasta_sm: a pasta X.SemanticModel (ou a definition dela)."""
    pasta = pasta_sm / "definition" if (pasta_sm / "definition").exists() else pasta_sm
    modelo = Modelo()
    for arq in sorted((pasta / "tables").glob("*.tmdl")):
        linhas = arq.read_text(encoding="utf-8").splitlines()
        tabela = None
        i = 0
        while i < len(linhas):
            ln = linhas[i]
            m_tab = re.match(r"^table\s+(.+?)\s*$", ln)
            if m_tab:
                tabela = _nome(m_tab.group(1))
                modelo.tabelas.setdefault(tabela, set())
                i += 1
                continue
            m = RE_OBJ.match(ln)
            if m and tabela:
                ind, tipo, nome, tem_igual, resto = m.group(1), m.group(2), _nome(m.group(3)), m.group(4), m.group(5)
                if tipo == "column":
                    modelo.tabelas[tabela].add(nome)
                expr = []
                if tem_igual:
                    if resto and resto.strip() not in ("", "```"):
                        expr.append(resto)
                    j = i + 1
                    base = len(ind)
                    cercado = resto is not None and resto.strip() == "```"
                    while j < len(linhas):
                        lj = linhas[j]
                        if cercado:
                            if lj.strip() == "```":
                                j += 1
                                break
                            expr.append(lj)
                        elif lj.strip() and _indent(lj) <= base + 1:
                            break
                        else:
                            expr.append(lj)
                        j += 1
                    i = j
                    texto = "\n".join(expr).strip()
                    if texto:
                        modelo.medidas.append(Medida(tabela, nome, texto, arq.name, calculada=(tipo == "column")))
                    continue
            i += 1
    return modelo


def ler_paginas(pasta_rel: Path) -> dict[str, list[Visual]]:
    """pasta_rel: a pasta X.Report (ou a definition dela). Devolve {página: [visuais]}."""
    pasta = pasta_rel / "definition" if (pasta_rel / "definition").exists() else pasta_rel
    paginas = {}
    for pg in sorted((pasta / "pages").glob("*/page.json")):
        vis = []
        for f in sorted((pg.parent / "visuals").glob("*/visual.json")):
            j = json.loads(f.read_text(encoding="utf-8"))
            pos = j.get("position", {})
            tipo = (j.get("visual") or {}).get("visualType") or ("grupo" if "visualGroup" in j else "?")
            vis.append(Visual(pg.parent.name, j.get("name", f.parent.name), tipo, pos.get("x", 0), pos.get("y", 0),
                              pos.get("width", 0), pos.get("height", 0), bool(j.get("isHidden")),
                              j.get("parentGroupName"), j))
        paginas[pg.parent.name] = vis
    return paginas


def ler_celular(pasta_rel: Path) -> dict[str, list[Visual]]:
    """Layout de celular: os visuais com mobile.json, na posição e com a formatação de lá. Página sem nenhum fica fora."""
    pasta = pasta_rel / "definition" if (pasta_rel / "definition").exists() else pasta_rel
    paginas = {}
    for pagina, vis in ler_paginas(pasta_rel).items():
        saida = []
        for v in vis:
            arq = pasta / "pages" / pagina / "visuals" / v.nome / "mobile.json"
            if arq.exists():
                m = json.loads(arq.read_text(encoding="utf-8"))
                pos, j = m["position"], copy.deepcopy(v.json)
                for chave in ("objects", "visualContainerObjects"):
                    destino = j.get("visual", {}).setdefault(chave, {}) if chave in m else {}
                    for nome, blocos in m.get(chave, {}).items():
                        atual = destino.setdefault(nome, [{"properties": {}}])
                        atual[0]["properties"] = {**atual[0].get("properties", {}), **blocos[0]["properties"]}
                saida.append(replace(v, x=pos["x"], y=pos["y"], w=pos["width"], h=pos["height"], json=j))
            elif v.tipo == "grupo":  # grupo não tem mobile.json, mas a visibilidade dele vale no celular
                saida.append(v)
        if any(v.tipo != "grupo" for v in saida):
            paginas[pagina] = saida
    return paginas


def pagina_json(pasta_rel: Path, pagina: str) -> dict:
    pasta = pasta_rel / "definition" if (pasta_rel / "definition").exists() else pasta_rel
    return json.loads((pasta / "pages" / pagina / "page.json").read_text(encoding="utf-8"))


def visiveis(visuais: list[Visual]) -> list[Visual]:
    """Visuais que aparecem com a página aberta: tira os ocultos e os que estão dentro de grupo oculto."""
    por_nome = {v.nome: v for v in visuais}

    def oculto(v, prof=0):
        if v.oculto:
            return True
        if v.grupo and v.grupo in por_nome and prof < 10:
            return oculto(por_nome[v.grupo], prof + 1)
        return False

    return [v for v in visuais if v.tipo != "grupo" and not oculto(v)]


def projecoes(v: Visual) -> list[dict]:
    """Campos do visual: [{"tipo": "coluna"|"medida", "tabela": ..., "nome": ...}] na ordem da consulta."""
    estado = ((v.json.get("visual") or {}).get("query") or {}).get("queryState") or {}
    saida = []
    for papel in estado.values():
        for p in papel.get("projections", []):
            campo = p.get("field", {})
            if "Column" in campo:
                c = campo["Column"]
                saida.append({"tipo": "coluna", "tabela": c["Expression"]["SourceRef"]["Entity"],
                              "nome": c["Property"], "ref": p.get("nativeQueryRef") or c["Property"]})
            elif "Measure" in campo:
                c = campo["Measure"]
                saida.append({"tipo": "medida", "tabela": c["Expression"]["SourceRef"]["Entity"],
                              "nome": c["Property"], "ref": p.get("nativeQueryRef") or c["Property"]})
    return saida


def colunas_de_filtro(paginas: dict[str, list[Visual]]) -> list[tuple[str, str]]:
    """Colunas usadas em segmentações (slicers) do relatório: os filtros que o leitor pode aplicar."""
    vistos = []
    for vis in paginas.values():
        for v in vis:
            if v.tipo == "slicer":
                for p in projecoes(v):
                    if p["tipo"] == "coluna" and (p["tabela"], p["nome"]) not in vistos:
                        vistos.append((p["tabela"], p["nome"]))
    return vistos


def lit(objs: dict, *caminho, padrao=None):
    """Lê um valor literal de objects/visualContainerObjects: lit(o, 'title', 'text')."""
    try:
        bloco = objs[caminho[0]][0]["properties"][caminho[1]]
        v = bloco["expr"]["Literal"]["Value"]
    except (KeyError, IndexError, TypeError):
        return padrao
    if isinstance(v, str) and v.startswith("'") and v.endswith("'"):
        return v[1:-1].replace("''", "'")
    if isinstance(v, str) and v.endswith("D"):
        try:
            return float(v[:-1])
        except ValueError:
            return v
    return v
