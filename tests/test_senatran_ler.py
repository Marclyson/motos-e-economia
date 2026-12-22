import io
import shutil
import urllib.error
import uuid
from pathlib import Path

import duckdb
import pytest

from mee import senatran_ler
from mee.senatran_ler import (
    RAIZ,
    achar_bsdtar,
    baixar,
    extrair,
    gravar_bronze,
    ler_linhas,
    nome_seguro,
    validar,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "senatran"


@pytest.fixture
def pasta():
    # Dentro do repositório (dados/tmp está no .gitignore).
    p = RAIZ / "dados" / "tmp" / f"teste-{uuid.uuid4().hex[:8]}"
    p.mkdir(parents=True)
    yield p
    shutil.rmtree(p, ignore_errors=True)


def carregar(nome, pasta):
    planilha = extrair(FIXTURES / nome, pasta)
    return validar(ler_linhas(planilha), nome)


def municipio(registros, uf, nome):
    return next(r for r in registros if r["uf"] == uf and r["municipio"] == nome)


def motos(registros, uf):
    return sum(r["motocicleta"] + r["motoneta"] for r in registros if r["uf"] == uf)


def test_jan_2013_zip(pasta):
    total, regs = carregar("frotamunic-jan-2013.zip", pasta)
    assert total == 76_588_058
    recife = municipio(regs, "PE", "RECIFE")
    assert (recife["motocicleta"], recife["motoneta"], recife["automovel"]) == (110_930, 4_022, 360_884)
    assert len([r for r in regs if r["uf"] == "PE"]) == 185
    assert motos(regs, "PE") == 837_428


def test_abr_2015_rar(pasta):
    try:
        achar_bsdtar()
    except RuntimeError:
        pytest.skip("sem bsdtar neste computador")
    planilha = extrair(FIXTURES / "frota_por_municipio_e_tipo-abr_15.rar", pasta)
    linhas = ler_linhas(planilha)
    assert "ABR/2015" in linhas[0][0]  # leu a aba ABR_2015, não a Glossário
    total, regs = validar(linhas, "abr/2015")
    assert total == 88_075_445
    assert municipio(regs, "PE", "RECIFE")["motocicleta"] == 130_117


def test_out_2026_xlsx_ciclomotor_fora(pasta):
    total, regs = carregar("frota_por_municipio_e_tipo_outubro_2026.xlsx", pasta)
    assert total == 133_826_988
    assert motos(regs, "PE") == 1_746_384
    ciclomotor = sum(r["ciclomotor"] for r in regs if r["uf"] == "PE")
    assert ciclomotor == 58_279
    assert motos(regs, "PE") + ciclomotor == 1_804_663


@pytest.fixture(scope="module")
def linhas_2026():
    return ler_linhas(FIXTURES / "frota_por_municipio_e_tipo_outubro_2026.xlsx")


def test_coluna_renomeada_da_erro(linhas_2026):
    linhas = [list(r) for r in linhas_2026]
    i = linhas[2].index("MOTONETA")
    linhas[2][i] = "MOTONETAS"
    with pytest.raises(ValueError, match="MOTONETA"):
        validar(linhas, "teste")


def test_sem_cabecalho_repetido_le_igual(linhas_2026):
    # jan/2015 vem sem a linha 3 repetida: o primeiro município não pode se perder.
    linhas = linhas_2026[:3] + linhas_2026[4:]
    total, regs = validar(linhas, "teste")
    assert total == 133_826_988
    assert regs[0]["municipio"] == linhas_2026[4][1].strip()


def test_cabecalho_no_meio_dos_dados_da_erro_e_nao_zero(linhas_2026):
    linhas = [list(r) for r in linhas_2026]
    linhas.insert(100, list(linhas_2026[2]))
    linhas[100][0] = "XX"  # duas letras: entra como município, e o texto TOTAL precisa dar erro
    with pytest.raises(ValueError, match="esperava número"):
        validar(linhas, "teste")


def test_texto_em_coluna_numerica_da_erro_e_nao_zero(linhas_2026):
    linhas = [list(r) for r in linhas_2026]
    linhas[10][3] = ""
    with pytest.raises(ValueError, match="esperava número"):
        validar(linhas, "teste")


def test_total_diferente_da_erro(linhas_2026):
    linhas = [list(r) for r in linhas_2026]
    linhas[1][2] = linhas[1][2] + 1
    with pytest.raises(ValueError, match="diferente do total"):
        validar(linhas, "teste")


def test_bronze_nao_grava_duas_vezes(linhas_2026):
    _, regs = validar(linhas_2026, "out/2026")
    con = duckdb.connect()
    assert gravar_bronze(con, 2026, 10, "a.xlsx", "http://x", "h1", regs) == len(regs)
    assert gravar_bronze(con, 2026, 10, "a.xlsx", "http://x", "h1", regs) == 0
    assert con.execute("SELECT count(*) FROM bronze_senatran_frota").fetchone()[0] == len(regs)


@pytest.mark.parametrize("nome", ["../x.xls", "C:\\x.xls", "/etc/x.xls", "a/../../x.xls"])
def test_nome_inseguro(nome):
    with pytest.raises(ValueError):
        nome_seguro(nome)


URL = "https://exemplo.gov.br/frota.xlsx"


class RespostaQueCai(io.BytesIO):
    """Entrega um pedaço do arquivo e perde a conexão."""

    def read(self, *args):
        pedaco = super().read(4)
        if not pedaco:
            raise ConnectionResetError("conexão caiu no meio")
        return pedaco


@pytest.fixture
def rede(monkeypatch):
    """Troca a rede por uma fila de respostas e anota as pausas, sem esperar de verdade."""
    fila, chamadas, pausas = [], [], []

    def urlopen(req, timeout):
        chamadas.append(req.full_url)
        resposta = fila.pop(0)
        if isinstance(resposta, Exception):
            raise resposta
        return resposta

    monkeypatch.setattr(senatran_ler.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(senatran_ler.time, "sleep", pausas.append)
    return fila, chamadas, pausas


def sem_rede():
    return urllib.error.URLError(OSError(101, "Network is unreachable"))


def erro_http(codigo):
    return urllib.error.HTTPError(URL, codigo, "erro", {}, None)


def test_baixar_tenta_de_novo_quando_a_rede_falha(pasta, rede):
    fila, chamadas, pausas = rede
    fila += [sem_rede(), erro_http(503), io.BytesIO(b"planilha")]
    assert baixar(URL, pasta / "frota.xlsx").read_bytes() == b"planilha"
    assert len(chamadas) == 3
    assert pausas == list(senatran_ler.PAUSAS)


def test_baixar_desiste_na_terceira_falha(pasta, rede):
    fila, chamadas, pausas = rede
    fila += [sem_rede(), sem_rede(), sem_rede()]
    with pytest.raises(urllib.error.URLError, match="unreachable"):
        baixar(URL, pasta / "frota.xlsx")
    assert len(chamadas) == 3
    assert len(pausas) == 2
    assert not (pasta / "frota.xlsx").exists()


def test_baixar_nao_insiste_em_arquivo_que_nao_existe(pasta, rede):
    fila, chamadas, pausas = rede
    fila += [erro_http(404)]
    with pytest.raises(urllib.error.HTTPError):
        baixar(URL, pasta / "frota.xlsx")
    assert len(chamadas) == 1
    assert pausas == []


def test_baixar_recomeca_o_arquivo_quando_a_conexao_cai_no_meio(pasta, rede):
    fila, _, _ = rede
    fila += [RespostaQueCai(b"pedaco velho"), io.BytesIO(b"novo")]
    assert baixar(URL, pasta / "frota.xlsx").read_bytes() == b"novo"


def test_baixar_nao_usa_a_rede_se_o_arquivo_ja_existe(pasta, rede):
    _, chamadas, _ = rede
    (pasta / "frota.xlsx").write_bytes(b"ja baixado")
    assert baixar(URL, pasta / "frota.xlsx").read_bytes() == b"ja baixado"
    assert chamadas == []
