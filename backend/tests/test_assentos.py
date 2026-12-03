"""Escolha de lugar à mesa no lobby."""
import pytest

from grizzled.engine.esteira import ErroRegra
from helpers import MesaTeste


def seats(m):
    return {j["nome"]: j["assento"] for j in m.est["jogadores"]}


def test_entrada_ocupa_primeiro_lugar_livre():
    m = MesaTeste(["ana", "bia", "caio"])
    assert seats(m) == {"ana": 0, "bia": 1, "caio": 2}
    m.exec("bia", acao="escolher_assento", assento=4)
    assert seats(m)["bia"] == 4
    # quem entra depois pega o menor lugar livre, não o tamanho da lista
    from grizzled.engine import acoes
    acoes.adicionar_jogador(m.est, "duda")
    assert seats(m)["duda"] == 1


def test_jogador_nao_senta_em_lugar_ocupado_nem_invalido():
    m = MesaTeste(["ana", "bia"])
    with pytest.raises(ErroRegra) as e:
        m.exec("bia", acao="escolher_assento", assento=0)
    assert e.value.codigo == "assento_ocupado"
    for ruim in (6, -1, "x", None, True):
        with pytest.raises(ErroRegra):
            m.exec("bia", acao="escolher_assento", assento=ruim)


def test_mestre_move_e_troca_jogadores():
    m = MesaTeste(["ana", "bia"])
    m.exec(None, acao="escolher_assento", assento=5, jogador_id=m.ids["ana"])
    assert seats(m) == {"ana": 5, "bia": 1}
    m.exec(None, acao="escolher_assento", assento=1, jogador_id=m.ids["ana"])  # ocupado: troca
    assert seats(m) == {"ana": 1, "bia": 5}
    with pytest.raises(ErroRegra):
        m.exec(None, acao="escolher_assento", assento=2)  # sem jogador


def test_ordem_da_esteira_segue_os_lugares_e_ignora_buracos():
    m = MesaTeste(["ana", "bia", "caio"])
    m.exec("ana", acao="escolher_assento", assento=5)
    m.exec("caio", acao="escolher_assento", assento=0)
    m.dados_aleatorios()
    m.iniciar()
    assert m.na_mao("caio") == "juventude"  # lugar 0 recebe a primeira ficha
    assert sorted(seats(m).values()) == [0, 1, 2]  # normalizados ao iniciar
