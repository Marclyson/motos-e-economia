"""Balões do tour Documentação como medidas DAX.

Os textos de tour.json marcam cada número com {Nome da medida:formato}. Cada passo vira uma medida que monta o
balão em HTML com FORMAT no contexto atual, então os números seguem filtros e cliques. Formatos: 0 (inteiro),
1, 2 e 3 (casas decimais), s2 (duas casas com sinal), % e %1 (porcentagem), s% (porcentagem com sinal),
m (mês/ano) e a (ano); sem formato, a medida já devolve texto.
"""

import re

from modelo import medida

FMT = {"0": "#,0", "1": "#,0.0", "2": "0.00", "3": "0.000", "%": "0 %", "%1": "0.0 %",
       "s2": "+0.00;-0.00;0.00", "s%": "+0 %;-0 %;0 %", "m": "mmm/yyyy", "a": "0"}
MARCA = re.compile(r"\{([^{}:]+)(?::([^{}]+))?\}")
CAMPOS = (("O QUE MOSTRA", "mostra"), ("COMO LER", "ler"), ("LÓGICA", "logica"), ("MEDIDAS", "medidas"),
          ("ATENÇÃO", "atencao"))
PASTA = "Tour"

CSS_TOUR = """*{box-sizing:border-box;margin:0;padding:0}
html,body{background:#191919;height:100%;font-family:'Segoe UI',Segoe,'Helvetica Neue',Arial,sans-serif}
.tb{background:#191919;color:#FFFFFF;padding:12px 14px 50px;min-height:100%;border:1px solid #3C3C41}
.pk{font-size:11px;font-weight:700;color:#C8C6C4;letter-spacing:.06em;padding-right:30px}
.tt{font-size:17px;font-weight:700;color:#F2C811;margin:2px 0 6px}
.rt{font-size:10px;font-weight:700;color:#F2C811;letter-spacing:.06em;margin-top:6px}
.tx{font-size:13px;line-height:17px;color:#FFFFFF}
b{color:#F2C811;font-weight:700}"""

def nome_medida(sigla: str, k: int) -> str:
    return f"_tour {sigla} {k}"


def _html(t: str) -> str:
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _str(t: str) -> str:
    return '"' + t.replace('"', '""') + '"'


def medidas_citadas(texto: str) -> list[str]:
    return [m.group(1).strip() for m in MARCA.finditer(texto)]


VAZIO = "sem dado"


def texto_dax(modelo_texto: str) -> str:
    """'Foram {Derrotas juntas:0} semanas' -> "Foram " & "<b>" & FORMAT ( [Derrotas juntas], "#,0" ) & "</b>" ..."""
    partes, pos = [], 0
    for m in MARCA.finditer(modelo_texto):
        if m.start() > pos:
            partes.append(_str(_html(modelo_texto[pos:m.start()])))
        nome, f = m.group(1).strip(), m.group(2)
        if f is None:  # medida de texto; vazio vira "sem dado" para a frase não ficar com um buraco
            valor = f'COALESCE ( [{nome}], "{VAZIO}" )'
        elif f in ("0", "1"):  # contagem e esperado: vazio quer dizer zero semanas, e o texto mostra 0
            valor = f'FORMAT ( COALESCE ( [{nome}], 0 ), "{FMT[f]}" )'
        else:
            valor = f'IF ( ISBLANK ( [{nome}] ), "{VAZIO}", FORMAT ( [{nome}], "{FMT[f]}" ) )'
        partes.append(f'"<b>" & {valor} & "</b>"')
        pos = m.end()
    if pos < len(modelo_texto):
        partes.append(_str(_html(modelo_texto[pos:])))
    return "\n    & ".join(partes) or '""'


def balao_dax(k: int, n: int, passo: dict) -> str:
    partes = [_str(f"<div class='tb'><div class='pk'>PASSO {k} DE {n}</div><div class='tt'>"),
              texto_dax(passo["titulo"]), _str("</div>")]
    for rotulo, chave in CAMPOS:
        partes += [_str(f"<div class='rt'>{rotulo}</div><div class='tx'>"), texto_dax(passo[chave]), _str("</div>")]
    partes.append(_str("</div>"))
    return "\n    & ".join(partes)


def para_estimar_altura(texto: str) -> str:
    """O gerador do tour estima a altura do balão pelo tamanho do texto: o número ocupa uns cinco caracteres."""
    return MARCA.sub("0,000", texto)


def medidas_apoio() -> list[str]:
    """Medidas que só o tour usa (nenhuma neste painel: os números do tour vêm de medidas.py)."""
    return []


def medidas_tour(tour: dict) -> list[str]:
    M = medidas_apoio()
    for pagina, info in tour["paginas"].items():
        passos = info["passos"]
        for k, p in enumerate(passos, 1):
            M.append(medida(nome_medida(info["sigla"], k), balao_dax(k, len(passos), p), None, PASTA,
                            f"Balão do passo {k} do tour da página {pagina}", True))
    return M
