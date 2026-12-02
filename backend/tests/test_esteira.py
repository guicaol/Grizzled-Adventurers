"""Máquina de estados da mesa e posse das fichas, de 2 a 6 jogadores; propriedade com Hypothesis."""
import random

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from grizzled.engine.calculo import calcular_mesa
from grizzled.engine.esteira import ErroRegra, fila_do_jogador

from helpers import CONT, MesaTeste

NOMES = ["Ana", "Bruno", "Carla", "Davi", "Elis", "Fabio"]


def mesa_aleatoria(n, seed):
    m = MesaTeste(NOMES[:n], seed=seed)
    m.dados_aleatorios()
    return m


@pytest.mark.parametrize("n", [2, 3, 4, 5, 6])
def test_esteira_completa_de_n_jogadores(n):
    m = mesa_aleatoria(n, seed=n)
    assert m.est["estado"] == "lobby"
    m.iniciar()
    assert m.est["estado"] == "esteira"
    m.rodada_automatica()
    assert m.est["estado"] == "exclusivas"
    assert all(p["situacao"] == "fechada" for fid, p in m.est["posse"].items() if fid in [f.id for f in CONT.fichas_mesa])
    # todas as escolhas confirmadas: 6 por jogador
    for nome, jid in m.ids.items():
        proprias = [e for e in m.est["escolhas"] if e["jogador_id"] == jid]
        assert len(proprias) == 6 and all(e["confirmada"] for e in proprias), nome
    m.fase_exclusivas_automatica()
    assert m.est["estado"] == "exclusivas"
    m.exec(None, acao="finalizar")
    assert m.est["estado"] == "finalizada"
    for f in m.fichas().values():
        assert f["classe"] and f["nivel"] and f["pv"] >= 1


@pytest.mark.parametrize("n", [2, 6])
def test_cada_dado_so_e_gasto_uma_vez_na_esteira(n):
    m = mesa_aleatoria(n, seed=40 + n)
    m.iniciar()
    m.rodada_automatica()
    for jid in m.ids.values():
        gastos = [d["gasto_em"] for d in m.est["dados"] if d["jogador_id"] == jid and d["gasto_em"] is not None]
        assert len(gastos) == len(set(gastos))


def test_exclusivas_so_comecam_com_as_6_fichas_fechadas():
    m = mesa_aleatoria(3, seed=5)
    m.iniciar()
    m.rodada_automatica()
    assert m.est["estado"] == "exclusivas"
    # reabrir uma escolha logo no começo das exclusivas não volta a mesa para a esteira
    m.exec(None, acao="reabrir", jogador_id=m.ids["Ana"], ficha_id="juventude")
    assert m.est["estado"] == "exclusivas"
    with pytest.raises(ErroRegra):
        m.exec(None, acao="finalizar")


def test_ninguem_pula_a_vez_nas_exclusivas_e_so_magos_no_para_magos():
    m = mesa_aleatoria(4, seed=11)
    m.iniciar()
    m.rodada_automatica()
    ordem = sorted(m.ids, key=lambda n: next(j["assento"] for j in m.est["jogadores"] if j["id"] == m.ids[n]))
    assert [m.na_mao(n) for n in ordem] == ["equipamento", None, None, None]
    for n in ordem:
        assert m.na_mao(n) == "equipamento"
        m.escolher(n, "equipamento", next(l.roll for l in CONT.ficha("equipamento").linhas
                                           if all(e["linha_roll"] != l.roll for e in m.est["escolhas"] if e["ficha_id"] == "equipamento")))
        m.exec(n, acao="confirmar", ficha_id="equipamento")
    magos = [n for n in ordem if m.classe(n) == "mago"]
    if magos:
        assert m.na_mao(magos[0]) == "magos"
        outros = [n for n in ordem if n not in magos]
        for n in outros:
            assert m.na_mao(n) is None
    else:
        assert m.est["posse"]["magos"]["situacao"] == "fechada"


def test_jogador_ausente_nao_perde_a_vez():
    """A conexão não participa do motor: a ficha simplesmente espera na mão de quem caiu."""
    m = mesa_aleatoria(3, seed=2)
    m.iniciar()
    ana = m.ids["Ana"]
    m.est["jogadores"][0]["conectado"] = False
    assert m.na_mao("Ana") == "juventude" and m.na_mao("Bruno") is None
    with pytest.raises(ErroRegra):
        m.exec("Bruno", acao="confirmar", ficha_id="juventude")


def test_nao_finaliza_antes_da_hora_e_mesa_finalizada_congela():
    m = mesa_aleatoria(2, seed=3)
    m.iniciar()
    with pytest.raises(ErroRegra):
        m.exec(None, acao="finalizar")
    m.rodada_automatica()
    with pytest.raises(ErroRegra):
        m.exec(None, acao="finalizar")  # ainda faltam Equipamento e Magos
    m.fase_exclusivas_automatica()
    m.exec(None, acao="finalizar")
    with pytest.raises(ErroRegra) as e:
        m.exec("Ana", acao="rolar_dados")
    assert e.value.codigo == "finalizada"


@settings(max_examples=60, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(n=st.integers(2, 6), seed=st.integers(0, 10**6))
def test_escolhas_validas_aleatorias_nunca_quebram_o_motor(n, seed):
    m = mesa_aleatoria(n, seed)
    m.iniciar()
    m.rodada_automatica(random.Random(seed))
    m.fase_exclusivas_automatica(random.Random(seed + 1))
    fichas = calcular_mesa(CONT, m.est)
    for f in fichas.values():
        assert f["classe"] in ("guerreiro", "ladino", "mago")
        assert 1 <= f["nivel"] <= 10
        assert f["pv"] >= 1
        for a in f["atributos"].values():
            assert -4 <= a["mod"] <= 3
        assert f["ca"] >= 0 and f["idiomas"] >= 1 and f["max_aliados"] >= 0
    assert sum(1 for f in fichas.values() if f["classe"] == "mago") <= 4
    # exclusividade respeitada (sem Fortuna e Exílio duplicando)
    for ficha in ("equipamento", "magos"):
        rolls = [(e["linha_roll"]) for e in m.est["escolhas"] if e["ficha_id"] == ficha and e["slot"] == 0]
        assert len(rolls) == len(set(rolls))
