"""Gera o painel em PBIP (modelo TMDL + relatório PBIR) em powerbi/.

Uso (na raiz do repositório, com o Power BI Desktop fechado):
    python scripts/pbip/gerar_pbip.py

Regera tudo do zero: modelo, páginas, tour de documentação, gaveta de filtros e layout de celular, e roda o
validador no fim. Alterações feitas à mão no Desktop se perdem; mude este script em vez disso.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

import conclusoes
import medidas
import modelo
import relatorio
import rodapes
import tour_medidas
import visuais_html

RAIZ = AQUI.parent.parent
NOME = "MotosEconomia"
PBI = RAIZ / "powerbi"
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8"}  # filhos escrevem em UTF-8 mesmo com o console em cp1252
SCHEMA_BM = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/bookmark/1.4.0/schema.json"
SCHEMA_BMS = ("https://developer.microsoft.com/json-schemas/fabric/item/report/definition/bookmarksMetadata/"
              "1.0.0/schema.json")


def desktop_aberto() -> bool:
    if sys.platform != "win32":
        return False
    saida = subprocess.run(["tasklist", "/FI", "IMAGENAME eq PBIDesktop.exe"], capture_output=True, text=True,
                           check=False).stdout
    return "PBIDesktop.exe" in saida


def rodar(script: str, *args: str):
    r = subprocess.run([sys.executable, str(AQUI / script), *args], capture_output=True, text=True,
                       encoding="utf-8", check=False, env=ENV)
    print(r.stdout.strip())
    if r.returncode != 0:
        print(r.stderr)
        raise SystemExit(f"{script} falhou")


def gerar(pbi: Path) -> int:
    """Gera o projeto em pbi/ e devolve o código de saída do validador (0 = sem erros)."""
    pbi.mkdir(parents=True, exist_ok=True)
    tour = json.loads((AQUI / "tour.json").read_text(encoding="utf-8")) if (AQUI / "tour.json").exists() else None
    extras = tour_medidas.medidas_tour(tour) if tour else tour_medidas.medidas_apoio()
    extras += conclusoes.medidas_conclusoes()
    extras += rodapes.medidas_rodapes()
    extras += visuais_html.medidas_apoio_html() + [filtros_botao()]
    tabelas = modelo.gravar(pbi / f"{NOME}.SemanticModel", medidas.medidas() + visuais_html.medidas_html() + extras)
    print(f"modelo: {len(tabelas)} tabelas")
    paginas = relatorio.gravar(pbi / f"{NOME}.Report", NOME, AQUI / "tema")
    print(f"relatório: {len(paginas)} páginas, {sum(len(p.visuais) for p in paginas)} visuais")
    (pbi / f"{NOME}.pbip").write_text(PBIP % NOME, encoding="utf-8", newline="\n")
    d = pbi / f"{NOME}.Report" / "definition"
    if tour:
        resolvido = pbi / "tour_resolvido.json"
        resolvido.write_text(json.dumps(tour_com_alvos(paginas), ensure_ascii=False, indent=2), encoding="utf-8")
        rodar("gerar_tour_pbir.py", str(d), str(resolvido))
        resolvido.unlink()
        trocar_baloes(d, tour)
    indicadores_gaveta(d, [p.nome for p in paginas])
    rodar("acessibilidade_pbir.py", str(d))
    if (AQUI / "celular.json").exists():
        rodar("layout_celular_pbir.py", str(d), str(AQUI / "celular.json"))
    codigo = 0
    for validador in ("validar_pbip.py", "validar_medidas.py", "validar_layout.py"):
        r = subprocess.run([sys.executable, str(AQUI / validador), str(pbi)], text=True, encoding="utf-8",
                           check=False, env=ENV)
        codigo = codigo or r.returncode
    return codigo


def filtros_botao() -> str:
    """Texto do botão da gaveta com o número de filtros opcionais em uso na página (os de seleção única, como o
    recorte, o ano e o município, sempre têm valor e não contam)."""
    cols = ["'Países'[Destaque]", "'Países'[Grupo de renda]", "'Lugares'[Lugar]", "'Municípios'[Região]",
            "'Municípios'[UF]"]
    soma = "\n    + ".join(f"INT ( ISFILTERED ( {c} ) )" for c in cols)
    return modelo.medida("Filtros · botão", f"VAR _n =\n    {soma}\nRETURN\n    IF ( _n = 0, \"Filtros\", "
                         "\"Filtros · \" & _n )", None, "Apoio", "Texto do botão de filtros com a contagem ativa",
                         True)


def tour_com_alvos(paginas) -> dict:
    """Lê tour.json, em que cada passo aponta para o nome de um visual, e põe a posição atual do visual em alvo.
    Assim o tour acompanha o layout sem coordenadas copiadas à mão."""
    tour = json.loads((AQUI / "tour.json").read_text(encoding="utf-8"))
    pos = {p.nome: {v["name"]: [v["position"][k] for k in ("x", "y", "width", "height")] for v in p.visuais}
           for p in paginas}
    for pagina, conteudo in tour["paginas"].items():
        for passo in conteudo["passos"]:
            passo["alvo"] = pos[pagina].get(f"cartao_{passo['visual']}", pos[pagina][passo["visual"]])  # o cartão inteiro
            for _, chave in tour_medidas.CAMPOS + (("", "titulo"),):
                passo[chave] = tour_medidas.para_estimar_altura(passo[chave])
    return tour


def trocar_baloes(d: Path, tour: dict):
    """O gerador do tour escreve o balão como caixa de texto fixa. Aqui ele vira um HTML Content ligado à medida
    _tour <sigla> <passo>, que monta o texto com os números do filtro atual. Posição, grupo e camada ficam."""
    for pagina, info in tour["paginas"].items():
        for k, passo in enumerate(info["passos"], 1):
            nome = f"tour_{info['sigla']}_{k}_balao"
            f = d / "pages" / pagina / "visuals" / nome / "visual.json"
            v = json.loads(f.read_text(encoding="utf-8"))
            v["visual"] = relatorio.html_visual(tour_medidas.nome_medida(info["sigla"], k), tour_medidas.CSS_TOUR,
                                                alt=f"Documentação, passo {k}: {passo['titulo']}", escuro=True,
                                                borda=False, padding=0)
            f.write_text(json.dumps(v, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")


def indicadores_gaveta(d: Path, paginas: list[str]):
    """Indicadores filtros_<sigla>_abrir/fechar, só de exibição (suppressData: não mexem nos filtros escolhidos).
    Roda depois do tour, que recria a pasta bookmarks. Abrir a gaveta fecha o tour e vice-versa."""
    bm_dir = d / "bookmarks"
    bm_dir.mkdir(exist_ok=True)
    arq_meta = bm_dir / "bookmarks.json"
    meta = (json.loads(arq_meta.read_text(encoding="utf-8")) if arq_meta.exists()
            else {"$schema": SCHEMA_BMS, "items": []})
    for pg in paginas:
        if not (d / "pages" / pg / "visuals" / relatorio.GAVETA).exists():
            continue
        sg = relatorio.SIGLA[pg]
        tour = next((i for i in meta["items"] if i["name"] == f"tour_{sg}"), {"children": []})["children"]
        grupos_tour = [n for n in tour if not n.endswith("_off")]
        for n in tour:  # passos do tour fecham a gaveta
            f = bm_dir / f"{n}.bookmark.json"
            bm = json.loads(f.read_text(encoding="utf-8"))
            bm["explorationState"]["sections"][pg]["visualContainerGroups"][relatorio.GAVETA] = {"isHidden": True}
            f.write_text(json.dumps(bm, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
        filhos = []
        for acao, oculto in (("abrir", False), ("fechar", True)):
            nome = f"filtros_{sg}_{acao}"
            grupos = {relatorio.GAVETA: {"isHidden": oculto}, **{g: {"isHidden": True} for g in grupos_tour}}
            bm = {"$schema": SCHEMA_BM, "displayName": f"Filtros – {acao}", "name": nome,
                  "options": {"targetVisualNames": [], "suppressData": True},
                  "explorationState": {"version": "1.3", "activeSection": pg,
                                       "sections": {pg: {"visualContainers": {}, "visualContainerGroups": grupos}}}}
            (bm_dir / f"{nome}.bookmark.json").write_text(json.dumps(bm, ensure_ascii=False, indent=2),
                                                          encoding="utf-8", newline="\n")
            filhos.append(nome)
        meta["items"].append({"name": f"filtros_{sg}", "displayName": f"Filtros – {pg}", "children": filhos})
    arq_meta.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")


PBIP = """{
  "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
  "version": "1.0",
  "artifacts": [
    {
      "report": {
        "path": "%s.Report"
      }
    }
  ],
  "settings": {
    "enableAutoRecovery": true
  }
}
"""


def main():
    if desktop_aberto():
        raise SystemExit("Feche o Power BI Desktop antes de gerar: ele sobrescreve os arquivos ao salvar.")
    raise SystemExit(gerar(PBI))


if __name__ == "__main__":
    main()
