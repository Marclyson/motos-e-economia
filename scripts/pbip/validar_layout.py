"""Validador de layout de um PBIP: texto cortado, texto sobreposto, barra de rolagem, visual em cima de visual e
gráfico sem rodapé.

Uso:
    python validar_layout.py <pasta do .pbip>
        leitura do PBIR, sem o Desktop: visuais que se sobrepõem, caixa de texto e título que não cabem,
        rótulo de legenda Deneb maior que o limite (o Vega corta com reticências em 160 px) e gráfico sem o
        rodapé "Como ler este gráfico" (rodape_<gráfico> logo abaixo, dentro do cartão cartao_<gráfico>) e HTML
        com overflow auto/scroll (barra de rolagem).
    python validar_layout.py <pasta do .pbip> --vivo --render
        também busca no modelo aberto no Desktop os dados de cada visual Deneb e HTML Content, sem filtro e com
        cada valor de cada segmentação, renderiza no Edge sem janela no tamanho do visual e mede: texto com
        reticências, texto que sai do visual, textos sobrepostos, texto cortado na largura ou na altura (cartão de
        altura fixa), HTML mais alto que o visual e gráfico Deneb maior que a área (as duas viram barra de
        rolagem).

O Edge carrega vega, vega-lite e vega-embed do cdn.jsdelivr.net, então o modo --render precisa de internet.
Saída: ERROS e AVISOS; código 1 se houver erro. --relatorio <pasta> guarda as páginas de teste em HTML.
"""

import argparse
import http.server
import json
import math
import re
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pbip_ler import (
    colunas_de_filtro,
    ler_celular,
    ler_modelo,
    ler_paginas,
    lit,
    pagina_json,
    projecoes,
    visiveis,
)

SEM_CONTEUDO = {"shape", "basicShape", "image", "actionButton", "grupo", "pageNavigator", "bookmarkNavigator"}
GRAFICOS_NATIVOS = {"lineChart", "barChart", "columnChart", "clusteredBarChart", "clusteredColumnChart",
                    "stackedBarChart", "stackedColumnChart", "hundredPercentStackedBarChart",
                    "hundredPercentStackedColumnChart", "areaChart", "stackedAreaChart", "lineClusteredColumnComboChart",
                    "lineStackedColumnComboChart", "scatterChart", "pieChart", "donutChart", "waterfallChart",
                    "funnel", "treemap", "ribbonChart", "map", "filledMap", "gauge", "decompositionTreeVisual"}
LARG_CELULAR = 324
FOLGA = 4  # px a menos na caixa de teste, nos dois sentidos (ver _area_interna)
CHAR = 0.53  # largura média de um caractere da Segoe UI, em fração do tamanho da fonte
CHAR_NEGRITO = 0.55
EDGE = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe"]
CDN = ["https://cdn.jsdelivr.net/npm/vega@5.30.0", "https://cdn.jsdelivr.net/npm/vega-lite@5.21.0",
       "https://cdn.jsdelivr.net/npm/vega-embed@6.26.0"]


def eh_deneb(v):
    return v.tipo.lower().startswith("deneb")


def eh_html(v):
    return v.tipo.lower().startswith("htmlcontent")


def eh_grafico(v):
    return eh_deneb(v) or v.tipo in GRAFICOS_NATIVOS


def _px(tam) -> float:
    """'10pt' ou 10 (pt) -> px."""
    if isinstance(tam, str):
        tam = float(re.sub(r"[^\d.]", "", tam) or 10)
    return float(tam) * 96 / 72


def _texto_caixa(v) -> list[tuple[str, float, bool]]:
    pars = ((v.json.get("visual") or {}).get("objects") or {}).get("general", [{}])[0].get("properties", {}).get(
        "paragraphs", [])
    saida = []
    for p in pars:
        runs = p.get("textRuns", [])
        texto = "".join(r.get("value", "") for r in runs)
        if not runs:
            continue
        estilo = runs[0].get("textStyle", {})
        saida.append((texto, _px(estilo.get("fontSize", "10pt")), estilo.get("fontWeight") == "bold"))
    return saida


def tem_conteudo(v) -> bool:
    if v.tipo in SEM_CONTEUDO:
        return False
    if v.tipo == "textbox":
        return any(t.strip() for t, _, _ in _texto_caixa(v))
    return True


def _intersecao(a, b):
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return w * h if w > 0 and h > 0 else 0


# --------------------------------------------------------------------------------------- leitura estática

def checar_sobreposicao(pagina, vis):
    erros = []
    conteudo = [v for v in visiveis(vis) if tem_conteudo(v)]
    for i, a in enumerate(conteudo):
        for b in conteudo[i + 1:]:
            area = _intersecao(a.caixa, b.caixa)
            if area > 4:
                erros.append(f"{pagina}: '{a.nome}' e '{b.nome}' se sobrepõem ({int(area)} px²)")
    return erros


def checar_caixas_de_texto(pagina, vis):
    erros = []
    for v in visiveis(vis):
        if v.tipo != "textbox":
            continue
        pars = _texto_caixa(v)
        if not any(t.strip() for t, _, _ in pars):
            continue
        largura = max(v.w - 10, 1)
        linhas, altura = 0, 0.0
        for texto, px, negrito in pars:
            por_linha = max(1, int(largura / (px * (CHAR_NEGRITO if negrito else CHAR))))
            n = max(1, math.ceil(len(texto) / por_linha))
            linhas += n
            altura += n * px * 1.3
        if altura > v.h - 4:
            erros.append(f"{pagina}/{v.nome}: o texto pede ~{int(altura)} px de altura e a caixa tem {int(v.h)} "
                         f"({linhas} linhas estimadas); vai cortar")
    return erros


def _titulo(v):
    co = (v.json.get("visual") or {}).get("visualContainerObjects") or {}
    if lit(co, "title", "show") in ("true", True):
        return lit(co, "title", "text"), lit(co, "title", "fontSize", padrao=11)
    return None, None


def checar_titulos(pagina, vis):
    erros = []
    for v in visiveis(vis):
        texto, tam = _titulo(v)
        if texto:
            larg = len(texto) * _px(tam) * CHAR_NEGRITO
            if larg > v.w - 16:
                erros.append(f"{pagina}/{v.nome}: título com ~{int(larg)} px num visual de {int(v.w)} px; o Power "
                             "BI corta com reticências")
    return erros


def _deneb(v):
    vega = ((v.json.get("visual") or {}).get("objects") or {}).get("vega", [{}])[0].get("properties", {})

    def ler(chave):
        try:
            return json.loads(vega[chave]["expr"]["Literal"]["Value"][1:-1].replace("''", "'"))
        except (KeyError, ValueError):
            return {}
    return ler("jsonSpec"), ler("jsonConfig")


def _legendas(no, saida):
    if isinstance(no, dict):
        for canal in ("color", "fill", "stroke", "shape", "size", "opacity"):
            enc = no.get(canal)
            if isinstance(enc, dict) and enc.get("legend") is not False:
                saida.append(enc)
        for x in no.values():
            _legendas(x, saida)
    elif isinstance(no, list):
        for x in no:
            _legendas(x, saida)
    return saida


def checar_legendas_deneb(pagina, vis):
    erros = []
    for v in visiveis(vis):
        if not eh_deneb(v):
            continue
        spec, cfg = _deneb(v)
        cfg_leg = {**(cfg.get("legend") or {}), **((spec.get("config") or {}).get("legend") or {})}
        for enc in _legendas(spec, []):
            leg = enc.get("legend") or {}
            limite = leg.get("labelLimit", cfg_leg.get("labelLimit", 160))
            tam = leg.get("labelFontSize", cfg_leg.get("labelFontSize", 10))
            rotulos = re.findall(r"'([^']+)'", leg.get("labelExpr", "")) or [
                str(x) for x in ((enc.get("scale") or {}).get("domain") or []) if not isinstance(x, dict)]
            for r in rotulos:
                larg = len(r) * tam * CHAR
                if limite and larg > limite:
                    erros.append(f"{pagina}/{v.nome}: rótulo de legenda \"{r}\" tem ~{int(larg)} px e o limite é "
                                 f"{limite} px; o Vega corta com reticências (aumente labelLimit ou encurte)")
    return erros


def checar_rodapes(pagina, vis):
    """Cada gráfico tem o "Como ler este gráfico" embaixo, dentro do mesmo cartão: rodape_<gráfico> logo abaixo do
    gráfico, dentro da largura dele, e a moldura cartao_<gráfico> (quando existe) cobrindo os dois."""
    erros = []
    por_nome = {v.nome: v for v in visiveis(vis)}
    for v in por_nome.values():
        if not eh_grafico(v) or v.nome.startswith("rodape_"):
            continue
        r = por_nome.get(f"rodape_{v.nome}")
        c = por_nome.get(f"cartao_{v.nome}")
        if not r:
            erros.append(f"{pagina}/{v.nome}: gráfico sem o rodapé \"Como ler este gráfico\" (crie rodape_{v.nome} "
                         "logo abaixo, dentro do cartão)")
            continue
        if r.x < v.x - 2 or r.x + r.w > v.x + v.w + 2 or r.w < 0.8 * v.w - 40 or not (-2 <= r.y - (v.y + v.h) <= 16):
            erros.append(f"{pagina}/{v.nome}: o rodapé rodape_{v.nome} não está logo abaixo do gráfico, na largura "
                         "dele")
        if c and not (c.x <= min(v.x, r.x) + 1 and c.y <= v.y + 1 and c.x + c.w >= max(v.x + v.w, r.x + r.w) - 1
                      and c.y + c.h >= r.y + r.h - 1):
            erros.append(f"{pagina}/{v.nome}: a moldura cartao_{v.nome} não cobre o gráfico e o rodapé")
    return erros


RE_ROLAGEM = re.compile(r"overflow(?:-[xy])?\s*:\s*(auto|scroll)", re.IGNORECASE)


def checar_rolagem_css(pagina, vis):
    """HTML Content com overflow auto ou scroll ganha barra de rolagem quando o texto passa do visual."""
    erros = []
    for v in visiveis(vis):
        if eh_html(v) and RE_ROLAGEM.search(_stylesheet(v)):
            erros.append(f"{pagina}/{v.nome}: a folha de estilo tem overflow auto/scroll; o visual pode ganhar barra "
                         "de rolagem (use hidden e faça o conteúdo caber)")
    return erros


def checar_celular(rel):
    """Layout de celular: largura do canvas e as mesmas leituras do desktop, com as posições do mobile.json."""
    celular = ler_celular(rel)
    erros, _ = checar_leitura(celular, False, rel)
    for pagina, vis in celular.items():
        for v in visiveis(vis):
            if v.x < 0 or v.x + v.w > LARG_CELULAR + 0.5:
                erros.append(f"{pagina}/{v.nome}: passa da largura do celular ({LARG_CELULAR} px)")
            r = next((o for o in vis if o.nome == f"rodape_{v.nome}"), None)
            if eh_grafico(v) and (not r or not -2 <= r.y - (v.y + v.h) <= 16):
                erros.append(f"{pagina}/{v.nome}: sem o rodapé \"Como ler este gráfico\" logo abaixo")
    return ["celular: " + e for e in erros]


def checar_leitura(paginas, exigir_rodape=True, rel=None):
    erros, avisos = [], []
    for pagina, vis in paginas.items():
        tipo = pagina_json(rel, pagina).get("type") if rel else None
        erros += checar_sobreposicao(pagina, vis)
        erros += checar_caixas_de_texto(pagina, vis)
        erros += checar_titulos(pagina, vis)
        erros += checar_legendas_deneb(pagina, vis)
        erros += checar_rolagem_css(pagina, vis)
        if exigir_rodape and tipo != "Tooltip":
            erros += checar_rodapes(pagina, vis)
    return erros, avisos


# --------------------------------------------------------------------------------------- renderização

def _area_interna(v):
    co = (v.json.get("visual") or {}).get("visualContainerObjects") or {}
    pad = lit(co, "padding", "top", padrao=10)  # sem padding explícito, conta o maior padrão do Power BI
    titulo, tam = _titulo(v)
    alt_tit = _px(tam) * 1.4 + 10 if titulo else 0  # 11 pt: ~30 px até o conteúdo (~25 px medidos no Desktop)
    # FOLGA: o Desktop desenha com 1 ou 2 px a mais que o Edge sem janela e a barra de rolagem aparece com
    # qualquer pixel a mais; por isso o teste renderiza numa caixa um pouco menor que o visual
    return max(int(v.w - 2 * pad) - FOLGA, 20), max(int(v.h - 2 * pad - alt_tit) - FOLGA, 20)


def _stylesheet(v):
    return lit((v.json.get("visual") or {}).get("objects") or {}, "stylesheet", "stylesheet", padrao="") or ""


def _consulta(v, filtro):
    from pbi_vivo import ref_coluna, ref_medida
    campos = projecoes(v)
    cols = [ref_coluna(c["tabela"], c["nome"]) for c in campos if c["tipo"] == "coluna"]
    meds = [f'"{c["ref"]}", {ref_medida(c["nome"])}' for c in campos if c["tipo"] == "medida"]
    if not cols and not meds:
        return None
    if not cols and not filtro:
        return "EVALUATE ROW ( " + ", ".join(meds) + " )"
    partes = cols + ([filtro] if filtro else []) + meds
    return "EVALUATE SUMMARIZECOLUMNS ( " + ", ".join(partes) + " )"


def _linhas_deneb(v, linhas):
    """Renomeia 'Tabela[Coluna]' e '[Medida]' para os nomes de campo que o Deneb usa."""
    refs = {c["nome"]: c["ref"] for c in projecoes(v)}
    saida = []
    for ln in linhas:
        novo = {}
        for k, val in ln.items():
            nome = k[k.rfind("[") + 1:-1] if k.endswith("]") else k
            novo[refs.get(nome, nome)] = val
        saida.append(novo)
    return saida


JS = r"""
const sobre = (a, b) => { const w = Math.min(a.right, b.right) - Math.max(a.left, b.left);
  const h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top); return (w > 0 && h > 0) ? w * h : 0; };
async function verVega(it, el) {
  const spec = JSON.parse(JSON.stringify(it.spec)); spec.data = {values: it.dados};
  const composta = ['facet', 'repeat', 'concat', 'hconcat', 'vconcat'].some(k => k in spec);
  // Tamanho explícito na spec vale como está (o Deneb respeita e põe barra de rolagem se não couber). Sem tamanho,
  // o que se viu no Desktop: categoria só no eixo y (floresta) ficou com 20 px por faixa e rolou; categoria só no
  // x e grade com os dois discretos se ajustaram ao visual. O teste reproduz isso.
  const discreto = c => { const e = (spec.encoding || {})[c]; return e && ['nominal', 'ordinal'].includes(e.type); };
  if (!composta) {
    if (!('width' in spec)) spec.width = it.w;
    if (!('height' in spec)) spec.height = discreto('y') && !discreto('x') ? {step: 20} : it.h; }
  spec.config = Object.assign({}, it.config || {}, spec.config || {});
  try { await vegaEmbed(el, spec, {renderer: 'svg', actions: false}); }
  catch (e) { return [{n: 'ERRO', m: 'a spec não renderiza: ' + e.message}]; }
  await new Promise(r => setTimeout(r, 80));
  const caixa = el.getBoundingClientRect(), out = [];
  const svg = el.querySelector('svg');
  if (svg) { const r = svg.getBoundingClientRect();
    if (r.width > it.w + 1 || r.height > it.h + 1)
      out.push({n: 'ERRO', m: `o gráfico desenhado tem ${Math.round(r.width)} x ${Math.round(r.height)} px e o visual ${it.w} x ${it.h}: o Deneb põe barra de rolagem (ajuste width/height da spec à área do visual)`}); }
  const textos = [...el.querySelectorAll('svg text')].filter(t => t.textContent.trim() &&
    getComputedStyle(t).visibility !== 'hidden' && (t.getAttribute('opacity') || '1') !== '0' &&
    (t.getAttribute('fill-opacity') || '1') !== '0');
  const caixas = textos.map(t => t.getBoundingClientRect());
  textos.forEach((t, i) => { const r = caixas[i], s = t.textContent.trim();
    if (s.includes('…')) out.push({n: 'ERRO', m: `texto cortado com reticências: "${s}"`});
    if (r.left < caixa.left - 2 || r.right > caixa.right + 2 || r.top < caixa.top - 2 || r.bottom > caixa.bottom + 2)
      out.push({n: 'ERRO', m: `texto sai da área do visual: "${s}"`}); });
  for (let i = 0; i < textos.length; i++) for (let j = i + 1; j < textos.length; j++) {
    const a = caixas[i], b = caixas[j], menor = Math.min(a.width * a.height, b.width * b.height);
    if (menor > 0 && sobre(a, b) > 0.3 * menor)
      out.push({n: 'AVISO', m: `textos sobrepostos: "${textos[i].textContent.trim()}" e "${textos[j].textContent.trim()}"`}); }
  return out;
}
function verHtml(fr, it) {
  const d = fr.contentDocument, out = [], raiz = d.scrollingElement || d.documentElement;
  // O HTML Content põe barra de rolagem quando o conteúdo passa do visual, seja qual for o overflow da folha.
  const alto = Math.max(raiz.scrollHeight, d.body.scrollHeight);
  if (alto > it.h + 1) out.push({n: 'ERRO', m: `conteúdo com ${alto} px num visual de ${it.h} px: barra de rolagem ou texto cortado embaixo`});
  if (raiz.scrollWidth > it.w + 2) out.push({n: 'ERRO', m: `conteúdo mais largo que o visual (${raiz.scrollWidth} px em ${it.w} px)`});
  for (const e of d.body.querySelectorAll('*')) { const cs = getComputedStyle(e);
    if (e.clientWidth > 0 && e.scrollWidth > e.clientWidth + 1 &&
        (cs.textOverflow === 'ellipsis' || ['hidden', 'clip'].includes(cs.overflowX)))
      out.push({n: 'ERRO', m: `texto cortado na largura: "${e.textContent.trim().slice(0, 70)}"`});
    // texto que passa da altura de um bloco com overflow escondido (cartão de altura fixa, por exemplo)
    if (e.clientHeight > 0 && e.scrollHeight > e.clientHeight + 1 && ['hidden', 'clip'].includes(cs.overflowY))
      out.push({n: 'ERRO', m: `texto cortado na altura (${e.scrollHeight} px num bloco de ${e.clientHeight}): "${e.textContent.trim().slice(0, 70)}"`}); }
  // texto que sai do quadro do visual (colunas a mais, posição absoluta, margem negativa): um aviso por visual
  const fora = [...d.body.querySelectorAll('*')].filter(e => [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()))
    .filter(e => { const r = e.getBoundingClientRect(); return r.width && (r.right > it.w + 1 || r.bottom > it.h + 1 || r.left < -1 || r.top < -1); });
  if (fora.length) out.push({n: 'ERRO', m: `${fora.length} texto(s) fora do visual, a partir de "${fora[0].textContent.trim().slice(0, 60)}"`});
  // número que sumiu: medida em branco dentro do texto ("em  semanas", "<b></b>")
  const vazios = [...d.body.querySelectorAll('b, strong')].filter(e => !e.textContent.trim());
  const dois = /\S {2}\S/.exec(d.body.textContent);  // o DAX juntou "em " & "" & " semanas"
  if (vazios.length || dois) {
    const ex = vazios.length ? vazios[0].parentElement.textContent : d.body.textContent.slice(Math.max(0, dois.index - 30), dois.index + 30);
    out.push({n: 'ERRO', m: `valor vazio no texto (medida em branco; use COALESCE ou um texto para o vazio): "${ex.trim().slice(0, 70)}"`}); }
  return out;
}
(async () => {
  const res = [];
  for (const it of ITENS) {
    const caixa = document.createElement('div'); caixa.style.cssText = `width:${it.w}px;height:${it.h}px;position:relative;margin:6px`;
    document.body.appendChild(caixa);
    let achados = [];
    if (it.tipo === 'deneb') { achados = await verVega(it, caixa); }
    else { const fr = document.createElement('iframe'); fr.style.cssText = `width:${it.w}px;height:${it.h}px;border:0`;
      caixa.appendChild(fr); await new Promise(r => { fr.onload = r; fr.srcdoc = `<!doctype html><meta charset=utf-8><style>${it.css}</style>${it.html}`; });
      await new Promise(r => setTimeout(r, 30)); achados = verHtml(fr, it); }
    const vistos = new Set();
    for (const a of achados) { if (vistos.has(a.m)) continue; vistos.add(a.m); res.push({...a, c: it.cenario, p: it.pagina, v: it.visual}); }
  }
  document.getElementById('resultado').textContent = JSON.stringify(res);
  if (location.protocol === 'http:') fetch('/resultado', {method: 'POST', body: JSON.stringify(res)});
})();
"""


def _harness(itens):
    scripts = "".join(f'<script src="{u}"></script>' for u in CDN)
    dados = json.dumps(itens, ensure_ascii=False).replace("</", "<\\/")
    return (f"<!doctype html><html><head><meta charset=utf-8>{scripts}"
            "<style>body{margin:0;font-family:'Segoe UI',sans-serif;background:#fff}</style></head><body>"
            f"<pre id=resultado>PENDENTE</pre><script>const ITENS = {dados};{JS}</script></body></html>")


def _rodar_edge(html_path: Path, edge: str, tempo_ms: int) -> list[dict]:
    """Abre a página de teste no Edge sem janela e recebe o resultado por um servidor local, só em 127.0.0.1.
    O --dump-dom não serve mais: o Edge 158 devolve o controle na hora e desenha em outro processo, sem stdout."""
    corpo, recebido, chegou = html_path.read_bytes(), [], threading.Event()

    class Pagina(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(corpo if self.path == "/" else b"")

        def do_POST(self):
            recebido.append(self.rfile.read(int(self.headers["Content-Length"])).decode("utf-8"))
            self.send_response(200)
            self.end_headers()
            chegou.set()

        def log_message(self, *_):
            pass

    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Pagina) as srv,             tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as perfil:
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        subprocess.run([edge, "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars",
                        f"--user-data-dir={perfil}", f"--virtual-time-budget={tempo_ms}", "--window-size=1400,900",
                        f"--screenshot={Path(perfil) / 'pagina.png'}", f"http://127.0.0.1:{srv.server_port}/"],
                       capture_output=True, check=False, timeout=tempo_ms / 1000 + 120)
        chegou.wait(tempo_ms / 1000 + 60)
        srv.shutdown()
    if not recebido:
        raise RuntimeError("o Edge não terminou a renderização (sem internet para o CDN do Vega?)")
    return json.loads(recebido[0])


def checar_render(paginas, con, rel, max_valores=40, guardar=None, tempo_ms=60000, filtros=None):
    from pbi_vivo import literal_dax, ref_coluna
    edge = next((e for e in EDGE if Path(e).exists()), None)
    if not edge:
        return ["modo --render: Edge ou Chrome não encontrado"], []
    filtros = colunas_de_filtro(paginas) if filtros is None else filtros
    cenarios = [("sem filtro", None)]
    for (t, c), r in zip(filtros, con.consultar([f"EVALUATE VALUES ( {ref_coluna(t, c)} )" for t, c in filtros]),
                         strict=True):
        if r["ok"]:
            for ln in r["linhas"][:max_valores]:
                v = next(iter(ln.values()))
                lv = literal_dax(v)
                if lv is not None:
                    cenarios.append((f"{t}[{c}] = {v}", f"TREATAS ( {{ {lv} }}, {ref_coluna(t, c)} )"))
    alvos = []
    for pagina, vis in paginas.items():
        for v in visiveis(vis):
            if eh_deneb(v) or eh_html(v):
                alvos.append((pagina, v))
    consultas, chaves = [], []
    for nome_c, filtro in cenarios:
        for pagina, v in alvos:
            q = _consulta(v, filtro)
            if q:
                consultas.append(q)
                chaves.append((nome_c, pagina, v))
    res = con.consultar(consultas)
    erros, avisos = [], []
    por_cenario = {}
    for (nome_c, pagina, v), r in zip(chaves, res, strict=True):
        if not r["ok"]:
            erros.append(f"{pagina}/{v.nome} [{nome_c}]: a consulta do visual quebra: {r['erro'].strip()[:160]}")
            continue
        w, h = _area_interna(v)
        item = {"cenario": nome_c, "pagina": pagina, "visual": v.nome, "w": w, "h": h}
        if eh_deneb(v):
            spec, cfg = _deneb(v)
            item.update(tipo="deneb", spec=spec, config=cfg, dados=_linhas_deneb(v, r["linhas"]))
        else:
            valor = next(iter(r["linhas"][0].values()), "") if r["linhas"] else ""
            item.update(tipo="html", css=_stylesheet(v), html=valor or "")
        por_cenario.setdefault(nome_c, []).append(item)
    pasta = Path(guardar) if guardar else Path(tempfile.mkdtemp())
    pasta.mkdir(parents=True, exist_ok=True)
    for i, (nome_c, itens) in enumerate(por_cenario.items()):
        arq = pasta / f"cenario_{i:02d}.html"
        arq.write_text(_harness(itens), encoding="utf-8")
        try:
            achados = _rodar_edge(arq, edge, tempo_ms)
        except (RuntimeError, subprocess.TimeoutExpired) as ex:
            erros.append(f"modo --render [{nome_c}]: {ex}")
            continue
        for a in achados:
            (erros if a["n"] == "ERRO" else avisos).append(f"{a['p']}/{a['v']} [{a['c']}]: {a['m']}")
    return erros, avisos


def _agrupar(msgs):
    """Junta a mesma mensagem em cenários diferentes: 'visual [cenários]: msg'."""
    grupos = {}
    for m in msgs:
        r = re.match(r"^(.*?) \[(.*?)\]: (.*)$", m)
        if r:
            grupos.setdefault((r.group(1), r.group(3)), []).append(r.group(2))
        else:
            grupos.setdefault((m, None), [])
    saida = []
    for (alvo, msg), cens in grupos.items():
        if msg is None:
            saida.append(alvo)
        else:
            cen = ", ".join(cens[:4]) + (f" e mais {len(cens) - 4}" if len(cens) > 4 else "")
            saida.append(f"{alvo} [{cen}]: {msg}")
    return saida


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pasta", help="pasta que contém o .pbip")
    ap.add_argument("--vivo", action="store_true", help="usa o modelo aberto no Power BI Desktop")
    ap.add_argument("--render", action="store_true", help="renderiza Deneb e HTML no Edge (exige --vivo)")
    ap.add_argument("--sem-rodape", action="store_true", help="não exige o rodapé Como ler nos gráficos")
    ap.add_argument("--celular", action="store_true", help="com --render, renderiza o layout de celular (mobile.json)")
    ap.add_argument("--porta", type=int)
    ap.add_argument("--dll")
    ap.add_argument("--max-valores", type=int, default=40)
    ap.add_argument("--relatorio", help="pasta para guardar as páginas de teste renderizadas")
    ap.add_argument("--medidas-do-modelo", action="store_true",
                    help="usa as medidas como estão no Desktop (o padrão aplica as do disco por cima)")
    a = ap.parse_args(argv)
    pasta = Path(a.pasta)
    rel = next(pasta.glob("*.Report"), None)
    if not rel:
        print(f"nenhuma pasta .Report em {pasta}")
        return 1
    paginas = ler_paginas(rel)
    erros, avisos = checar_leitura(paginas, not a.sem_rodape, rel)
    erros += checar_celular(rel)
    extra = ""
    if a.render:
        if not a.vivo:
            erros.append("--render precisa de --vivo (os dados vêm do modelo aberto no Desktop)")
        else:
            from pbi_vivo import Conexao, SemDesktop
            try:
                con = Conexao(a.porta, a.dll)
                sm = next(pasta.glob("*.SemanticModel"), None)
                disco = [] if a.medidas_do_modelo or not sm else con.usar_medidas_do_disco(ler_modelo(sm))
                alvo = ler_celular(rel) if a.celular else paginas
                e, w = checar_render(alvo, con, rel, a.max_valores, a.relatorio, filtros=colunas_de_filtro(paginas))
                erros += e
                avisos += w
                extra = f"; renderizado com os dados do Desktop (porta {con.porta})" + (
                    f", com {len(disco)} medidas do disco por cima" if disco else "")
            except SemDesktop as ex:
                erros.append(f"modo --vivo: {ex}")
    erros, avisos = _agrupar(erros), _agrupar(avisos)
    print(f"layout: {len(paginas)} páginas, {sum(len(v) for v in paginas.values())} visuais{extra}")
    print(f"\nERROS ({len(erros)})")
    for x in erros:
        print("  - " + x)
    print(f"\nAVISOS ({len(avisos)})")
    for x in avisos:
        print("  - " + x)
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
