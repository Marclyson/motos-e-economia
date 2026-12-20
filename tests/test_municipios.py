import duckdb
import pytest

from mee.municipios import ler_excecoes, ler_ibge, mapa, montar_silver, normalizar
from mee.senatran_ler import gravar_bronze

IBGE = ler_ibge()
EXCECOES = ler_excecoes()
CODIGOS = {c for c, _, _ in IBGE}


def test_normalizar():
    assert normalizar("Sant'Ana do Livramento") == "SANT ANA DO LIVRAMENTO"
    assert normalizar("  São  Paulo ") == "SAO PAULO"


def test_lista_do_ibge_tem_todos_os_municipios():
    assert len(IBGE) == 5571
    assert len(CODIGOS) == 5571


def test_excecoes_apontam_para_codigos_que_existem():
    for (uf, nome), codigo in EXCECOES.items():
        assert codigo is None or codigo in CODIGOS, (uf, nome, codigo)


@pytest.mark.parametrize(
    ("uf", "nome", "codigo"),
    [
        ("RJ", "PARATI", 3303807),  # Paraty
        ("BA", "SANTA TERESINHA", 2928505),  # Santa Terezinha
        ("SP", "EMBU", 3515004),  # Embu das Artes, e não Embaúba
        ("PB", "CAMPO DE SANTANA", 2516409),  # Tacima
        ("PE", "RECIFE", 2611606),  # nome igual casa direto
        ("SP", "MUNICIPIO NAO INFORMADO", None),
    ],
)
def test_casamentos_conhecidos(uf, nome, codigo):
    assert mapa([(uf, nome)], IBGE, EXCECOES)[(uf, nome)][0] == codigo


def test_nome_novo_sem_par_para_a_carga():
    with pytest.raises(ValueError, match="EMBAUBINHA"):
        mapa([("SP", "EMBAUBINHA")], IBGE, EXCECOES)


def _registro(uf, municipio, total):
    r = {"uf": uf, "municipio": municipio}
    r.update({c: 0 for c in ("total", "automovel", "bonde", "caminhao", "caminhao_trator", "caminhonete",
                             "camioneta", "chassi_plataf", "ciclomotor", "micro_onibus", "motocicleta",
                             "motoneta", "onibus", "quadriciclo", "reboque", "semi_reboque", "side_car",
                             "outros", "trator_estei", "trator_rodas", "triciclo", "utilitario")})
    r["total"] = total
    return r


def test_silver_com_codigo_e_sem_municipio_fora():
    con = duckdb.connect()
    gravar_bronze(con, 2013, 1, "a", "u", "h", [
        _registro("RJ", "PARATI", 10),
        _registro("PE", "RECIFE", 20),
        _registro("SP", "MUNICIPIO NAO INFORMADO", 5),
    ])
    montar_silver(con, IBGE, EXCECOES)
    linhas = dict(con.execute("SELECT municipio_senatran, codigo_ibge FROM frota_municipio_mes").fetchall())
    assert linhas == {"PARATI": 3303807, "RECIFE": 2611606, "MUNICIPIO NAO INFORMADO": None}
    assert con.execute("SELECT sum(total) FROM frota_municipio_mes").fetchone()[0] == 35


def test_dois_nomes_no_mesmo_municipio_e_mes_da_erro():
    con = duckdb.connect()
    gravar_bronze(con, 2022, 3, "a", "u", "h", [_registro("SP", "EMBU", 1), _registro("SP", "EMBU DAS ARTES", 2)])
    with pytest.raises(ValueError, match="mais de uma linha"):
        montar_silver(con, IBGE, EXCECOES)


def test_mes_republicado_vale_a_versao_mais_nova():
    con = duckdb.connect()
    gravar_bronze(con, 2013, 1, "a", "u", "velho", [_registro("PE", "RECIFE", 1)])
    con.execute("UPDATE bronze_senatran_frota SET _data_extracao = _data_extracao - INTERVAL 1 DAY")
    gravar_bronze(con, 2013, 1, "a", "u", "novo", [_registro("PE", "RECIFE", 2)])
    montar_silver(con, IBGE, EXCECOES)
    assert con.execute("SELECT total FROM frota_municipio_mes").fetchall() == [(2,)]
