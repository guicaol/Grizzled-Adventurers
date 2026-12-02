"""Derivados: PV, CA, iniciativa, nível, salvamentos e modificadores (livro p. 16 a 18 e 71)."""
import pytest

from grizzled.engine.calculo import calcular_mesa
from grizzled.engine.estado import gerador_ids, novo_estado

from helpers import CONT


def ficha_com(classe, xp, con=13, extra=None, escolhas=None):
    est = novo_estado(CONT, ids=gerador_ids())
    est["jogadores"] = [{"id": 1, "nome": "Ana", "assento": 0, "personagem": None}]
    est["correcoes"] = [{"jogador_id": 1, "campo": "classe", "valor": classe}, {"jogador_id": 1, "campo": "xp", "valor": xp},
                        {"jogador_id": 1, "campo": "CON", "valor": con}] + [{"jogador_id": 1, "campo": k, "valor": v} for k, v in (extra or {}).items()]
    est["escolhas"] = escolhas or []
    return calcular_mesa(CONT, est)[1]


@pytest.mark.parametrize("classe,xp,pv", [("mago", 5000, 21), ("ladino", 3000, 27), ("guerreiro", 4000, 33)])
def test_exemplos_do_livro_nivel_3_con_13(classe, xp, pv):
    f = ficha_com(classe, xp)
    assert f["nivel"] == 3
    assert f["pv"] == pv


@pytest.mark.parametrize("classe,xp,nivel", [
    ("mago", 0, 1), ("mago", 2499, 1), ("mago", 2500, 2), ("mago", 449999, 9), ("mago", 450000, 10), ("mago", 9_000_000, 10),
    ("ladino", 1499, 1), ("ladino", 1500, 2), ("ladino", 12000, 5),
    ("guerreiro", 1999, 1), ("guerreiro", 2000, 2), ("guerreiro", 360000, 10)])
def test_nivel_pelo_xp(classe, xp, nivel):
    assert ficha_com(classe, xp)["nivel"] == nivel


def test_iniciativa_por_classe():
    # DES 9 => mod 0
    assert ficha_com("mago", 0, extra={"DES": 9})["iniciativa"] == 1 + 0 + 0
    assert ficha_com("guerreiro", 0, extra={"DES": 9})["iniciativa"] == 1 + 0 + 1
    assert ficha_com("ladino", 0, extra={"DES": 9})["iniciativa"] == 1 + 0 + 2
    assert ficha_com("ladino", 6000, extra={"DES": 13})["iniciativa"] == 4 + 1 + 2


def test_ca_base_e_mod_destreza():
    assert ficha_com("mago", 0, extra={"DES": 9})["ca"] == 10
    assert ficha_com("mago", 0, extra={"DES": 16})["ca"] == 12


def test_pontos_de_sorte():
    assert ficha_com("mago", 0)["sorte"] == 3
    assert ficha_com("guerreiro", 0)["sorte"] == 3
    assert ficha_com("ladino", 0)["sorte"] == 5


def test_bba_e_salvamentos_da_tabela():
    f = ficha_com("guerreiro", 16000)  # nível 5
    assert f["bba"] == 5
    assert (f["salv_veneno"], f["salv_sopro"], f["salv_polimorfia"], f["salv_magia"], f["salv_item_magico"]) == (11, 14, 12, 12, 13)
    f = ficha_com("ladino", 0)
    assert f["bba"] == 0 and (f["salv_veneno"], f["salv_item_magico"]) == (13, 14)


def test_salvamento_contra_controle_de_mente_usa_sabedoria():
    # "rolar o valor ou mais": SAB 16 (+2) melhora o alvo em 2
    f = ficha_com("ladino", 0, extra={"SAB": 16})
    assert f["salv_controle_mente"] == f["salv_magia"] - 2


def test_idiomas_e_aliados():
    f = ficha_com("mago", 0, extra={"INT": 3, "CAR": 18})
    assert f["idiomas"] == 1  # mínimo 1
    assert f["max_aliados"] == 7
    f = ficha_com("mago", 0, extra={"INT": 16, "CAR": 2})
    assert f["idiomas"] == 3 and f["max_aliados"] == 1


def test_atributo_acima_de_19_sem_teto_e_aviso():
    f = ficha_com("guerreiro", 0, extra={"FOR": 22})
    assert f["atributos"]["FOR"] == {"valor": 22, "mod": 3}
    assert any("FOR" in a for a in f["avisos"])
    assert not ficha_com("guerreiro", 0, extra={"FOR": 19})["avisos"]


def test_ataques():
    f = ficha_com("guerreiro", 4000, extra={"FOR": 16, "DES": 13})
    assert f["ataque_corpo"] == 3 + 2 and f["ataque_distancia"] == 3 + 1


def test_pv_com_constituicao_minima():
    assert ficha_com("mago", 0, con=1)["pv"] == 2  # (6 - 4) x 1


def test_correcao_manual_vence_o_calculado():
    f = ficha_com("mago", 5000, extra={"pv": 99, "ca": 4})
    assert f["pv"] == 99 and f["ca"] == 4
    f = ficha_com("mago", 0, extra={"salv_magia": 2})
    assert f["salv_magia"] == 2


def test_correcao_de_atributo_recalcula_derivados():
    f = ficha_com("mago", 0, con=18)  # +3 => (6+3)*1
    assert f["pv"] == 9
