#!/usr/bin/env python3
"""Layout de celular (retrato) para páginas PBIR: grava um mobile.json ao lado de cada visual escolhido.

Uso:
    python3 layout_celular_pbir.py <pasta definition do relatório> <config.json>

Canvas do celular (conferido num layout salvo pelo Desktop): 324 px de largura, altura livre (rola);
as coordenadas são da mesma ordem de grandeza do desktop (px). Visual sem mobile.json não aparece no
celular; página sem nenhum mobile.json mostra a versão paisagem girada.

config.json:
{
  "margem": 8, "espaco": 8,
  "cabecalho": {"titulo": 84, "resumo": "filtros_resumo", "botao": "filtros_botao"},   # opcional
  "gaveta": "filtros_gaveta",                                                         # opcional
  "faixa": "faixa",        # opcional: visual de fundo do topo; cobre os itens marcados com "na_faixa"
  "paginas": {
    "<pagina>": [
      {"visual": "kpis", "altura": 320, "css": "<CSS acrescentado só no celular (HTML Content)>", "padding": 4},
      {"visual": "heatmap", "altura": 300, "spec": {"remover_texto": true}},
      {"visual": "dispersao", "altura": 320, "spec": {"manter_texto_cor": "#967100"}},
      {"visual": "barras", "altura": 280, "rodape": 88, "titulo": "Título curto"},
      [{"visual": "a", "altura": 120, "largura": 96}, {"visual": "b", "altura": 120}]   # lado a lado
    ]
  }
}
- "css": a folha de estilo do desktop + este trecho vira a folha do celular (override em objects.stylesheet).
  Para cartões em 2 colunas use CSS grid (grid-template-columns:1fr 1fr); flex-wrap com flex-basis 50%
  empilhou um cartão por linha no teste.
- "padding": padding do contêiner só no celular (visualContainerObjects.padding).
- "titulo": texto do título do contêiner só no celular (o do desktop corta em 308 px).
- "largura": largura fixa numa linha de vários; os sem largura dividem o resto.
- "rodape": altura do rodape_<visual>. O visual, o rodapé e a moldura cartao_<visual> saem juntos, com a moldura atrás.
- "marcador": visual fino encostado embaixo deste (o traço da página ativa no menu).
- "spec" (Deneb): "remover_texto" tira camadas de texto; "manter_texto_cor" mantém só os rótulos dessa cor
  (e o contorno branco deles); "padding_direita" troca o padding à direita (barras com rótulo ao lado); "mesclar"
  sobrepõe um trecho da spec, chave por chave (lista é trocada inteira; {"#2": {...}} numa lista muda só o item 2).
  O override vai em objects.vega.jsonSpec do mobile.json. Spec com width e height explícitos tem os dois
  recalculados para a área do visual no celular.
- Todo HTML Content colocado no celular recebe html,body{overflow:hidden}: barra de rolagem interna nunca
  aparece. Isso não substitui a altura certa: rode validar_layout.py --vivo --render --celular.
- Visuais do tour (prefixo tour_) não entram: as posições do tour são do canvas do desktop.
Idempotente: apaga os mobile.json das páginas configuradas antes de gravar.
"""
import copy
import json
import sys
from pathlib import Path

LARG = 324
TITULO_H = 30  # altura do título do contêiner, 11 pt
MARGEM_RODAPE = 12
SCHEMA = ("https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainerMobileState/"
          "2.2.0/schema.json")
SEM_ROLAGEM = ("\nhtml,body{overflow:hidden!important;margin:0}::-webkit-scrollbar{display:none}"
               "*{scrollbar-width:none}.os-scrollbar{display:none!important}")


def lit_txt(t):
    return {"expr": {"Literal": {"Value": "'" + t.replace("'", "''") + "'"}}}


def ler_txt(v):
    return v["expr"]["Literal"]["Value"][1:-1].replace("''", "'")


def mesclar(base, novo):
    """Sobrepõe novo em base, chave por chave. {"#2": x} aplicado a uma lista muda só o item 2; null apaga a chave."""
    if isinstance(base, list) and isinstance(novo, dict) and novo and all(k.startswith("#") for k in novo):
        saida = list(base)
        for k, v in novo.items():
            saida[int(k[1:])] = mesclar(saida[int(k[1:])], v)
        return saida
    if isinstance(base, dict) and isinstance(novo, dict):
        saida = dict(base)
        for k, v in novo.items():
            if v is None:
                saida.pop(k, None)
            else:
                saida[k] = mesclar(saida[k], v) if k in saida else v
        return saida
    return copy.deepcopy(novo)


def ajustar_spec(spec, regra):
    if "padding_direita" in regra:  # barras com rótulo à direita: no celular o padding do desktop esmaga as barras
        spec["padding"] = {**(spec.get("padding") or {}), "right": regra["padding_direita"]}

    def camadas(no):
        if "layer" not in no:
            return no
        manter_cor = regra.get("manter_texto_cor")
        mantidas_t = [json.dumps(c.get("transform")) for c in no["layer"]
                      if isinstance(c.get("mark"), dict) and c["mark"].get("type") == "text"
                      and c["mark"].get("color") == manter_cor]
        nova = []
        for c in no["layer"]:
            m = c.get("mark")
            texto = (m == "text") or (isinstance(m, dict) and m.get("type") == "text")
            if texto and regra.get("remover_texto"):
                continue
            if texto and manter_cor and not (m.get("color") == manter_cor
                                             or json.dumps(c.get("transform")) in mantidas_t):
                continue
            nova.append(camadas(c))
        no["layer"] = nova
        return no

    spec = camadas(spec)
    return mesclar(spec, regra["mesclar"]) if "mesclar" in regra else spec


def area_deneb(vj, it, w, h):
    co = vj["visual"].get("visualContainerObjects") or {}
    try:
        pad = float(co["padding"][0]["properties"]["top"]["expr"]["Literal"]["Value"].rstrip("D"))
    except (KeyError, IndexError):
        pad = 10
    pad = it.get("padding", pad)
    titulo = (co.get("title") or [{}])[0].get("properties", {}).get("show", {}).get("expr", {}).get("Literal", {})
    alto = TITULO_H if titulo.get("Value") == "true" else 0
    return int(w - 2 * pad - 8), int(h - 2 * pad - alto - 8)


def extras(vj, it, w, h):
    """Overrides de formatação que só valem no celular."""
    objs = vj.get("visual", {}).get("objects", {})
    extra = {}
    if "stylesheet" in objs or it.get("css"):
        base = ler_txt(objs["stylesheet"][0]["properties"]["stylesheet"]) if "stylesheet" in objs else ""
        css = base + "\n" + it.get("css", "") + SEM_ROLAGEM
        extra["objects"] = {"stylesheet": [{"properties": {"stylesheet": lit_txt(css)}}]}
    if "vega" in objs:
        spec = json.loads(ler_txt(objs["vega"][0]["properties"]["jsonSpec"]))
        explicito = isinstance(spec.get("width"), int | float) and isinstance(spec.get("height"), int | float)
        if explicito or it.get("spec"):
            spec = ajustar_spec(spec, it.get("spec") or {})
            if explicito:
                spec["width"], spec["height"] = area_deneb(vj, it, w, h)
            texto = json.dumps(spec, ensure_ascii=False, indent=2)
            extra["objects"] = {"vega": [{"properties": {"jsonSpec": lit_txt(texto)}}]}
    vco = {}
    if "padding" in it:
        valor = {"expr": {"Literal": {"Value": f"{it['padding']}D"}}}
        vco["padding"] = [{"properties": {k: valor for k in ("top", "bottom", "left", "right")}}]
    if "titulo" in it:
        vco["title"] = [{"properties": {"text": lit_txt(it["titulo"])}}]
    if vco:
        extra["visualContainerObjects"] = vco
    return extra


def gravar_gaveta(vis, grupo, por, espaco, altura_pagina):
    """Gaveta em tela cheia no celular: véu cobre a página, painel no topo."""
    filhos = {p.name: json.loads((p / "visual.json").read_text(encoding="utf-8")) for p in vis.iterdir()
              if (p / "visual.json").exists()}
    filhos = {n: v for n, v in filhos.items() if v.get("parentGroupName") == grupo}
    segs = sorted([n for n, v in filhos.items()
                   if v.get("visual", {}).get("visualType") in ("slicer", "advancedSlicerVisual")],
                  key=lambda n: filhos[n]["position"]["y"])
    px, pw = 16, LARG - 32
    yy = 80 + len(segs) * 80
    mapa = {"filtros_veu": (0, 0, LARG, max(altura_pagina, 720)), "filtros_painel": (0, 0, LARG, yy + 160),
            "filtros_filete": (0, 0, LARG, 4), "filtros_titulo": (px, 20, pw - 44, 48),
            "filtros_fechar": (LARG - 48, 20, 32, 32), "filtros_limpar": (px, yy, (pw - espaco) / 2, 34),
            "filtros_ok": (px + (pw + espaco) / 2, yy, (pw - espaco) / 2, 34), "filtros_nota": (px, yy + 46, pw, 104)}
    for n in ["filtros_veu", "filtros_painel", "filtros_filete", "filtros_titulo", "filtros_fechar"]:
        if n in filhos:
            por(n, *mapa[n])
    for k, n in enumerate(segs):
        rot = next((r for r in (f"filtros_rotulo_{n}", f"rotulo_{n}") if (vis / r).exists()), None)
        if rot:  # rótulo próprio acima da segmentação sem cabeçalho
            por(rot, px, 80 + k * 80, pw, 22)
            por(n, px, 80 + k * 80 + 24, pw, 44)
        else:
            por(n, px, 80 + k * 80, pw, 68)
    for n in ["filtros_limpar", "filtros_ok", "filtros_nota"]:
        if n in filhos:
            por(n, *mapa[n])


def main():
    d = Path(sys.argv[1])
    cfg = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    M, E = cfg.get("margem", 8), cfg.get("espaco", 8)
    W = LARG - 2 * M
    cab = cfg.get("cabecalho")
    total = 0
    for pg, itens in cfg["paginas"].items():
        vis = d / "pages" / pg / "visuals"
        for f in vis.glob("*/mobile.json"):
            f.unlink()
        z = 1000

        def por(nome, x, y, w, h, it=None, camada=None, vis=vis, pg=pg):
            nonlocal z, total
            pasta = vis / nome
            if not (pasta / "visual.json").exists():
                print(f"aviso: {pg}/{nome} não existe")
                return
            pos_z = z if camada is None else camada
            m = {"$schema": SCHEMA, "position": {"x": round(x, 2), "y": round(y, 2), "z": pos_z, "width": round(w, 2),
                                                 "height": round(h, 2), "tabOrder": pos_z}}
            if it is not None:
                m.update(extras(json.loads((pasta / "visual.json").read_text(encoding="utf-8")), it, w, h))
            (pasta / "mobile.json").write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
                                               newline="\n")
            z += 1000
            total += 1

        y = M
        fim_faixa = 0
        if cab:
            por("titulo", M, y, W, cab.get("titulo", 84))
            y += cab.get("titulo", 84) + 4
            bw = 104
            if cab.get("resumo"):
                por(cab["resumo"], M, y, W - bw - E, 36)
            if cab.get("botao"):
                por(cab["botao"], LARG - M - bw, y + 2, bw, 32)
            y += 36 + E
        for item in itens:
            linha = item if isinstance(item, list) else [item]
            livres = [i for i in linha if "largura" not in i]
            resto = W - E * (len(linha) - 1) - sum(i.get("largura", 0) for i in linha)
            alt = max(i["altura"] + i.get("rodape", 0) for i in linha)
            x = M
            for it in linha:
                w = it.get("largura", resto / max(len(livres), 1))
                nome = it["visual"]
                if "rodape" in it and (vis / f"cartao_{nome}").exists():
                    por(f"cartao_{nome}", x, y, w, it["altura"] + it["rodape"])
                por(nome, x, y, w, it["altura"], it)
                if "rodape" in it:
                    por(f"rodape_{nome}", x + MARGEM_RODAPE, y + it["altura"], w - 2 * MARGEM_RODAPE,
                        it["rodape"] - MARGEM_RODAPE, {"css": it.get("css_rodape", "")})
                if "marcador" in it:
                    por(it["marcador"], x, y + it["altura"] - 3, w, 3)
                x += w + E
            y += alt + E
            if any(i.get("na_faixa") for i in linha):
                fim_faixa = y
                y += E
        if cfg.get("faixa") and fim_faixa:
            por(cfg["faixa"], 0, 0, LARG, fim_faixa, camada=0)
        if cfg.get("gaveta") and (vis / cfg["gaveta"]).exists():
            z = 90000 + z
            gravar_gaveta(vis, cfg["gaveta"], por, E, y)
        print(f"{pg}: celular com {y:.0f} px de altura")
    print(f"{total} mobile.json gravados")


if __name__ == "__main__":
    main()
