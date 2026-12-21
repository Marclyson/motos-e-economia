"""Validador anti-quebra das medidas DAX de um PBIP.

Uso:
    python validar_medidas.py <pasta do .pbip>            # leitura do TMDL, sem o Desktop
    python validar_medidas.py <pasta do .pbip> --vivo     # também roda cada medida no modelo aberto no Desktop,
                                                          # sem filtro e com cada valor de cada segmentação

O que pega na leitura (sem o Desktop):
- referência a medida ou coluna que não existe;
- divisão com "/" por algo que não é número fixo (zero vira infinito; use DIVIDE);
- SQRT, LN, LOG e POWER com divisão "/" dentro (infinito) ou SQRT de uma subtração sem MAX (raiz de negativo);
- LN e LOG de algo que pode ser zero ou negativo (sem MAX nem DIVIDE em volta);
- parênteses desbalanceados.

Por que a leitura não basta: o motor calcula as VAR antes de olhar o IF que deveria protegê-las. Um
`VAR _se = SQRT ( 1 / _a )` quebra a medida quando _a = 0 mesmo com `IF ( _a > 0, ... )` no RETURN. Foi o que
derrubou o painel Sport x United ao filtrar 2015, com uma célula da tabela 2x2 igual a zero. O modo --vivo pega
esse tipo de erro rodando a medida em cada recorte que o leitor consegue fazer.

Saída: lista de ERROS e AVISOS; código 1 se houver erro.
"""

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pbip_ler import colunas_de_filtro, ler_modelo, ler_paginas

FUNCOES_DOMINIO = ("SQRT", "LN", "LOG", "LOG10", "POWER")


def _sem_textos(expr: str) -> str:
    """Tira literais de texto e comentários, para não confundir aspas e colchetes dentro deles."""
    expr = re.sub(r'"(?:[^"]|"")*"', '""', expr)
    expr = re.sub(r"//[^\n]*", "", expr)
    expr = re.sub(r"--[^\n]*", "", expr)
    return re.sub(r"/\*.*?\*/", "", expr, flags=re.DOTALL)


def _argumento(expr: str, inicio: int) -> str:
    """Texto entre o parêntese que abre em `inicio` e o que fecha."""
    prof = 0
    for i in range(inicio, len(expr)):
        if expr[i] == "(":
            prof += 1
        elif expr[i] == ")":
            prof -= 1
            if prof == 0:
                return expr[inicio + 1:i]
    return expr[inicio + 1:]


def _no_nivel_zero(arg: str, op: str) -> bool:
    prof = 0
    for i, ch in enumerate(arg):
        if ch == "(":
            prof += 1
        elif ch == ")":
            prof -= 1
        elif prof == 0 and arg.startswith(op, i):
            return True
    return False


RE_DIV = re.compile(r"(?<![/*])/(?![/*])\s*([^\s].{0,40})")
RE_NUM = re.compile(r"^\(?\s*-?\d+(\.\d+)?\s*\)?")


def checar_expressao(expr: str, modelo, nome: str) -> tuple[list[str], list[str]]:
    erros, avisos = [], []
    e = _sem_textos(expr)
    if e.count("(") != e.count(")"):
        erros.append(f"{nome}: parênteses desbalanceados ({e.count('(')} abrem, {e.count(')')} fecham)")

    # referências
    medidas, todas_colunas = modelo.nomes_medidas, set().union(*modelo.tabelas.values()) if modelo.tabelas else set()
    # colunas criadas na própria medida (ADDCOLUMNS, SELECTCOLUMNS: "@x") valem como colunas
    todas_colunas = todas_colunas | {s.replace('""', '"') for s in re.findall(r'"((?:[^"]|"")+)"', expr)}
    for m in re.finditer(r"('(?:[^']|'')+'|\b[A-Za-z_][\w]*)?\[([^\]]+)\]", e):
        tab, campo = m.group(1), m.group(2)
        if tab:
            t = tab[1:-1].replace("''", "'") if tab.startswith("'") else tab
            if t in modelo.tabelas:
                if campo not in modelo.tabelas[t] and campo not in medidas:
                    erros.append(f"{nome}: '{t}'[{campo}] não existe")
            elif t.upper() not in ("VAR", "RETURN") and campo not in medidas and campo not in todas_colunas:
                erros.append(f"{nome}: tabela '{t}' não existe")
        elif campo not in medidas and campo not in todas_colunas:
            erros.append(f"{nome}: [{campo}] não é medida nem coluna do modelo")

    # funções com domínio restrito
    for f in FUNCOES_DOMINIO:
        for m in re.finditer(rf"\b{f}\s*\(", e, flags=re.IGNORECASE):
            arg = _argumento(e, m.end() - 1)
            if RE_DIV.search(arg) and not all(RE_NUM.match(d.group(1)) for d in RE_DIV.finditer(arg)):
                erros.append(f"{nome}: {f} com divisão '/' dentro; com zero no denominador vira infinito e quebra "
                             "(use DIVIDE, que devolve vazio)")
            primeiro = arg.split(",")[0] if f == "POWER" else arg
            if f == "SQRT" and _no_nivel_zero(primeiro, " - ") and not re.match(r"\s*(MAX|ABS)\s*\(", primeiro,
                                                                                    re.IGNORECASE):
                erros.append(f"{nome}: SQRT de uma subtração ({primeiro.strip()[:40]}); pode ficar negativa, prenda "
                             "com MAX ( ..., 0 )")
            if f in ("LN", "LOG", "LOG10") and not re.match(r"\s*(MAX|DIVIDE|ABS|EXP|\d)", primeiro, re.IGNORECASE):
                avisos.append(f"{nome}: {f} ( {primeiro.strip()[:40]} ); confira que nunca chega a zero ou negativo "
                              "em nenhum filtro (a VAR é calculada mesmo com IF por fora)")

    # divisões soltas
    for d in RE_DIV.finditer(e):
        if not RE_NUM.match(d.group(1)):
            avisos.append(f"{nome}: divisão com '/' por {d.group(1).strip()[:30]!r}; use DIVIDE para não quebrar "
                          "com zero")
            break
    return erros, avisos


def checar_leitura(modelo) -> tuple[list[str], list[str]]:
    erros, avisos = [], []
    for m in modelo.medidas:
        rotulo = f"{'coluna' if m.calculada else 'medida'} '{m.tabela}'[{m.nome}]"
        e, a = checar_expressao(m.expressao, modelo, rotulo)
        erros += e
        avisos += a
    return erros, avisos


def checar_vivo(modelo, paginas, con, max_valores=60) -> tuple[list[str], list[str]]:
    """Roda cada medida sem filtro, em contexto vazio e com cada valor de cada segmentação."""
    from pbi_vivo import literal_dax, ref_coluna, ref_medida
    erros, avisos = [], []
    medidas = [m for m in modelo.medidas if not m.calculada]
    filtros = colunas_de_filtro(paginas)
    valores = {}
    res = con.consultar([f"EVALUATE VALUES ( {ref_coluna(t, c)} )" for t, c in filtros])
    for (t, c), r in zip(filtros, res, strict=True):
        if r["ok"]:
            vals = [next(iter(linha.values())) for linha in r["linhas"]]
            valores[(t, c)] = [v for v in vals if v is not None][:max_valores]
        else:
            avisos.append(f"segmentação {t}[{c}]: não foi possível listar os valores ({r['erro'][:120]})")

    # Cada valor vai num filtro próprio, como a segmentação faz. Em lote (ADDCOLUMNS sobre VALUES) o motor
    # calcula em bloco e devolve infinito sem erro: o SQRT ( 1 / 0 ) de 2015 passou assim e quebrou o visual.
    consultas, rotulos = [], []
    for m in medidas:
        rm = ref_medida(m.nome)
        consultas.append(f'EVALUATE ROW ( "v", {rm} )')
        rotulos.append((m, "sem filtro", None))
        for (t, c), vals in valores.items():
            rc = ref_coluna(t, c)
            consultas.append(f'EVALUATE CALCULATETABLE ( ROW ( "v", {rm} ), FILTER ( ALL ( {rc} ), FALSE () ) )')
            rotulos.append((m, f"{t}[{c}] sem nenhum valor", None))
            for v in vals:
                lv = literal_dax(v)
                if lv is not None:
                    consultas.append(f'EVALUATE CALCULATETABLE ( ROW ( "v", {rm} ), TREATAS ( {{ {lv} }}, {rc} ) )')
                    rotulos.append((m, f"{t}[{c}] = {v}", (t, c)))
    ruins = {}
    for (m, cenario, coluna), r in zip(rotulos, con.consultar(consultas), strict=True):
        if r["ok"]:
            continue
        msg = r["erro"].strip().split(" Exceção ao chamar")[0][:200]
        if coluna is None:
            erros.append(f"medida [{m.nome}] quebra com {cenario}: {msg}")
        else:
            ruins.setdefault((m.nome, coluna), []).append((cenario.split(" = ", 1)[1], msg))
    for (nome, (t, c)), lista in ruins.items():
        vals = ", ".join(str(v) for v, _ in lista[:8]) + (f" e mais {len(lista) - 8}" if len(lista) > 8 else "")
        erros.append(f"medida [{nome}] quebra com {t}[{c}] = {vals}: {lista[0][1]}")
    return erros, avisos


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pasta", help="pasta que contém o .pbip")
    ap.add_argument("--vivo", action="store_true", help="roda as medidas no modelo aberto no Power BI Desktop")
    ap.add_argument("--porta", type=int)
    ap.add_argument("--dll")
    ap.add_argument("--max-valores", type=int, default=60)
    ap.add_argument("--medidas-do-modelo", action="store_true",
                    help="no --vivo, usa as medidas como estão no Desktop (o padrão aplica as do disco por cima)")
    a = ap.parse_args(argv)
    pasta = Path(a.pasta)
    sm = next(pasta.glob("*.SemanticModel"), None)
    rel = next(pasta.glob("*.Report"), None)
    if not sm:
        print(f"nenhuma pasta .SemanticModel em {pasta}")
        return 1
    modelo = ler_modelo(sm)
    erros, avisos = checar_leitura(modelo)
    n_vivo = ""
    if a.vivo:
        from pbi_vivo import Conexao, SemDesktop
        try:
            con = Conexao(a.porta, a.dll)
            disco = [] if a.medidas_do_modelo else con.usar_medidas_do_disco(modelo)
            e, w = checar_vivo(modelo, ler_paginas(rel) if rel else {}, con, a.max_valores)
            erros += e
            avisos += w
            n_vivo = f"; rodadas no modelo aberto (porta {con.porta})" + (
                f", com {len(disco)} medidas do disco por cima" if disco else "")
        except SemDesktop as ex:
            erros.append(f"modo --vivo: {ex}")
    print(f"medidas: {len([m for m in modelo.medidas if not m.calculada])} medidas e "
          f"{len([m for m in modelo.medidas if m.calculada])} colunas calculadas lidas{n_vivo}")
    print(f"\nERROS ({len(erros)})")
    for x in erros:
        print("  - " + x)
    print(f"\nAVISOS ({len(avisos)})")
    for x in avisos:
        print("  - " + x)
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
