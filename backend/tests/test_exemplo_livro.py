"""Ponta a ponta: a mesa de Bruno, Rafael e Calvin do exemplo do livro (p. 6 e 7)."""
import pytest

from grizzled.engine.esteira import ErroRegra

from helpers import MesaTeste


def spec_id(m, ficha, roll, variante):
    v = next(v for v in m.cont.ficha(ficha).linha(roll).variants if v.id == variante)
    return next(e.id for e in v.effects if e.type == "choose_weapon")


def ids_efeito(m, ficha, roll, tipo):
    v = m.cont.ficha(ficha).linha(roll).variants[0]
    return [e.id for e in v.effects if e.type == tipo]


PLANO = {  # (jogador, ficha) -> (roll, variante, alvo)
    ("Bruno", "juventude"): (5, None, None), ("Rafael", "juventude"): (8, None, None), ("Calvin", "juventude"): (4, None, None),
    ("Bruno", "primeira_aventura"): (3, "ladino", None), ("Rafael", "primeira_aventura"): (2, "guerreiro", None),
    ("Calvin", "primeira_aventura"): (6, "mago", None),
    ("Bruno", "doce_recompensa"): (2, None, None), ("Rafael", "doce_recompensa"): (1, None, None), ("Calvin", "doce_recompensa"): (6, None, None),
    ("Bruno", "escapamos"): (5, None, None), ("Rafael", "escapamos"): (4, None, None), ("Calvin", "escapamos"): (3, None, None),
    ("Bruno", "recompensa_amarga"): (1, None, None), ("Rafael", "recompensa_amarga"): (4, None, None), ("Calvin", "recompensa_amarga"): (2, None, None),
    ("Bruno", "rivalidade"): (1, None, "Calvin"), ("Rafael", "rivalidade"): (3, None, "Calvin"), ("Calvin", "rivalidade"): (2, None, "Bruno"),
}


@pytest.fixture(scope="module")
def mesa():
    m = MesaTeste(["Bruno", "Rafael", "Calvin"])
    m.dados("Bruno", [5, 3, 1], [2, 5, 1])
    m.dados("Rafael", [2, 4, 8], [1, 3, 4])
    m.dados("Calvin", [4, 6, 2], [6, 3, 2])
    m.iniciar()
    espada = spec_id(m, "primeira_aventura", 2, "guerreiro")
    while m.est["estado"] == "esteira":
        for n in ("Bruno", "Rafael", "Calvin"):
            f = m.na_mao(n)
            if f:
                roll, var, alvo = PLANO[(n, f)]
                sub = {espada: ["espada_longa"]} if (n, f) == ("Rafael", "primeira_aventura") else None
                m.jogar(n, f, roll, var, alvo, sub)
    return m


def test_estado_depois_da_esteira(mesa):
    assert mesa.est["estado"] == "exclusivas"
    assert mesa.classe("Bruno") == "ladino" and mesa.classe("Rafael") == "guerreiro" and mesa.classe("Calvin") == "mago"
    assert all(p["situacao"] == "fechada" for fid, p in mesa.est["posse"].items() if fid not in ("equipamento", "magos"))


def test_atributos_de_rafael_batem_com_o_livro(mesa):
    a = mesa.fichas()["Rafael"]["atributos"]
    # "o 4 de Destreza" (joelho) e "sua inteligência, que também é 4", como Rafael anota no livro
    assert a["DES"]["valor"] == 4 and a["INT"]["valor"] == 4
    assert a["SAB"]["valor"] == 14     # 5 +4 (juventude) +2 (PA) +4 (Bruno, cruzado) -1 (Renome)
    assert a["FOR"]["valor"] == 11     # 5 +4 (PA) +2 (Rivalidade)
    assert a["CON"]["valor"] == 9      # 5 +4 (PA)
    assert a["CAR"]["valor"] == 13     # 5 +4 +2 (PA) +2 (Calvin, cruzado: Rafael está à direita dele)


def test_xp_nivel_e_pv_de_rafael(mesa):
    f = mesa.fichas()["Rafael"]
    assert f["xp"] == 20000 and f["nivel"] == 5 and f["classe"] == "guerreiro"
    assert f["pv"] == (10 + 0) * 5
    assert f["bba"] == 5


def test_cruzados_para_os_vizinhos(mesa):
    f = mesa.fichas()
    assert f["Bruno"]["atributos"]["CON"]["valor"] == 5 + 2 + 2   # a própria Escapamos (5) + Rafael, à direita dele
    calvin = f["Calvin"]["atributos"]
    assert calvin["CAR"]["valor"] == 5 + 4 + 2 + 4                 # juventude, Escapamos e a PA de Rafael ("não se esqueça do seu +4 de Carisma")
    assert calvin["INT"]["valor"] == 5 + 8 + 2 + 2 + 2             # PA (mago), Doce Recompensa, Rivalidade e o cruzado de Bruno
    assert calvin["INT"]["mod"] == 3 and not f["Calvin"]["avisos"]  # 19 ainda não dispara o aviso (só acima de 19)


def test_rivalidade_do_livro(mesa):
    f = mesa.fichas()
    assert f["Calvin"]["atributos"]["FOR"]["valor"] == 5 + 1       # Rafael: favorito do sobrinho (+1 ao rival)
    assert f["Calvin"]["atributos"]["DES"]["valor"] == 5 + 1       # Bruno: em um telhado (+1 ao rival)
    assert f["Rafael"]["atributos"]["FOR"]["valor"] == 5 + 4 + 2


def test_feed_registra_rolagens_e_escolhas(mesa):
    textos = [e["texto"] for e in mesa.est["eventos"]]
    assert any("Rafael anotou 3d8: 2, 4, 8" in t for t in textos)
    assert any(t.startswith("Bruno: Empunhei a Espada no Túmulo do Rei Morto (com Rafael, +4 SAB)") for t in textos)


def test_fase_exclusivas_ordem_e_exclusividade(mesa):
    m = mesa
    assert m.na_mao("Bruno") == "equipamento" and m.na_mao("Rafael") is None and m.na_mao("Calvin") is None
    m.jogar("Bruno", "equipamento", 2, sub=None)  # Explorador de Masmorras
    assert m.na_mao("Rafael") == "equipamento"
    # Rafael tem Fortuna e Exílio: duas escolhas; a 1ª respeita a exclusividade
    assert "repeat_equipment" in m.fichas()["Rafael"]["permissoes"]
    with pytest.raises(ErroRegra) as e:
        m.escolher("Rafael", "equipamento", 2)
    assert e.value.codigo == "ja_pega"
    arm6, arm1 = ids_efeito(m, "equipamento", 6, "choose_armor")[0], ids_efeito(m, "equipamento", 1, "choose_armor")[0]
    wp6, wp1 = ids_efeito(m, "equipamento", 6, "choose_weapon")[0], ids_efeito(m, "equipamento", 1, "choose_weapon")[0]
    m.escolher("Rafael", "equipamento", 6, slot=0, sub={arm6: {"armadura": "camisao_malha", "escudo": None}, wp6: ["espada_longa"]})  # Portador de Arma Mágica
    with pytest.raises(ErroRegra) as e:
        m.exec("Rafael", acao="confirmar", ficha_id="equipamento")  # falta a 2ª escolha
    assert e.value.codigo == "sem_escolha"
    m.escolher("Rafael", "equipamento", 1, slot=1, sub={arm1: {"armadura": "completa", "escudo": "reforcado"}, wp1: ["machado_batalha", "arco"]})  # Armado Até Os Dentes
    m.exec("Rafael", acao="confirmar", ficha_id="equipamento")
    m.jogar("Calvin", "equipamento", 4)               # Acadêmico (magos não usam armadura)
    assert m.na_mao("Calvin") == "magos"
    with pytest.raises(ErroRegra):
        m.escolher("Bruno", "magos", 3)
    m.jogar("Calvin", "magos", 3)                     # Guia Cura
    f = m.fichas()["Calvin"]
    assert f["magias"]["guia"] == "Cura"
    assert any(a["nome"] == "Familiar" for a in f["aliados"])
    assert f["ca"] == 10 + f["atributos"]["DES"]["mod"]  # mago: nada de armadura


def test_finalizacao_exige_escolhas_de_nivel(mesa):
    m = mesa
    assert m.est["estado"] == "exclusivas"
    with pytest.raises(ErroRegra) as e:
        m.exec(None, acao="finalizar")
    assert e.value.codigo == "nao_pode_finalizar"
    p = m.fichas()["Rafael"]["pendencias_classe"]
    assert p["taticas"] == 1  # nível 5: uma tática extra (nível 3)
    m.exec("Rafael", acao="definir_classe", subescolhas={"taticas": ["Lutador Defensivo"], "armas_extra": [], "pericias": []})
    for n in ("Bruno", "Calvin"):
        pend = m.fichas()[n]["pendencias_classe"]
        if pend["pericias"] or pend["taticas"]:
            m.exec(n, acao="definir_classe", subescolhas={"taticas": [], "armas_extra": [], "pericias": ["Escalada"] * pend["pericias"]})
    with pytest.raises(ErroRegra) as e:  # falta o último passo: o nome dos personagens
        m.exec(None, acao="finalizar")
    assert "ainda não deu nome ao personagem" in e.value.mensagem
    for n in ("Bruno", "Rafael", "Calvin"):
        if not m.fichas()[n]["personagem_nomeado"]:
            m.nomear(n, f"Herói de {n}")
    m.exec(None, acao="finalizar")
    assert m.est["estado"] == "finalizada"


def test_ficha_final_de_rafael(mesa):
    f = mesa.fichas()["Rafael"]
    assert f["ca"] == 10 + (-2) + 8 + 2 + 1  # DES 4, armadura completa, escudo reforçado (se escolhido) ou 0, Lutador Defensivo
    assert {t["nome"] for t in f["taticas"]} == {"Resiliência", "Lutador Defensivo"}
    assert (f["salv_veneno"], f["salv_sopro"]) == (11 - 1, 14 - 1)  # Resiliência: bônus reduz o alvo
    espada = next(a for a in f["armas"] if a["id"] == "espada_longa" and "+3" in a["nome"])
    assert espada["especializada"] and espada["acertar"] == 5 + 0 + 1 + 3 and espada["dano"] == "1d8+5"
