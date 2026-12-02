"""Cada linha e variante aplica exatamente os efeitos do livro, próprios e cruzados."""
import pytest

from grizzled.engine.calculo import calcular_mesa
from grizzled.engine.estado import gerador_ids, novo_estado

from helpers import CONT, MesaTeste

A = lambda **k: k  # noqa: E731

# (ficha, roll, variante) -> (atributos próprios, xp, classe, atributos cruzados)  [transcrito das p. 8 a 13 do livro]
ESPERADO = {
    **{("juventude", r, "unica"): (a, 0, None, {}) for r, a in {
        1: A(CON=4, CAR=4), 2: A(DES=4, INT=4), 3: A(INT=4, CAR=4), 4: A(CON=4, CAR=4),
        5: A(INT=4, SAB=4), 6: A(FOR=4, CON=4), 7: A(FOR=4, CAR=4), 8: A(SAB=4, CAR=4)}.items()},
    ("primeira_aventura", 1, "guerreiro"): (A(FOR=6, CON=6), 6000, "guerreiro", A(CON=4)),
    ("primeira_aventura", 2, "guerreiro"): (A(FOR=4, CON=4, SAB=2, CAR=2), 6000, "guerreiro", A(CAR=4)),
    ("primeira_aventura", 3, "ladino"): (A(DES=6, SAB=6), 6000, "ladino", A(SAB=4)),
    ("primeira_aventura", 3, "guerreiro"): (A(FOR=2, CON=4, SAB=6), 6000, "guerreiro", A(SAB=4)),
    ("primeira_aventura", 4, "ladino"): (A(DES=6, INT=6), 6000, "ladino", A(FOR=2, DES=2)),
    ("primeira_aventura", 4, "guerreiro"): (A(FOR=4, DES=4, CON=4), 6000, "guerreiro", A(FOR=2, DES=2)),
    ("primeira_aventura", 5, "ladino"): (A(DES=6, INT=6), 6000, "ladino", A(DES=4)),
    ("primeira_aventura", 6, "mago"): (A(INT=8, SAB=4), 6000, "mago", A(INT=4)),
    ("primeira_aventura", 6, "ladino"): (A(INT=12), 6000, "ladino", A(INT=4)),
    ("primeira_aventura", 7, "mago"): (A(FOR=2, SAB=8), 6000, "mago", A(SAB=4)),
    ("primeira_aventura", 8, "ladino"): (A(DES=4, SAB=4, CAR=4), 6000, "ladino", A(CAR=4)),
    ("primeira_aventura", 8, "mago"): (A(INT=4, SAB=4), 6000, "mago", A(CAR=4)),
    **{("doce_recompensa", r, "unica"): (a, x, None, {}) for r, (a, x) in {
        1: (A(INT=-1, SAB=-1), 6000), 2: (A(CAR=2, FOR=-1), 0), 3: (A(CAR=2, CON=-1), 0),
        4: (A(CON=-1, FOR=-1), 6000), 5: (A(), 0), 6: (A(INT=2), 0)}.items()},
    **{("escapamos", r, "unica"): (a, x, None, c) for r, (a, x, c) in {
        1: (A(CON=2, SAB=2), 6000, A(FOR=2)), 2: (A(FOR=2, DES=2), 6000, A(DES=2)),
        3: (A(CAR=2, SAB=2), 6000, A(CAR=2)), 4: (A(DES=-1), 8000, A(CON=2)),
        5: (A(FOR=2, CON=2), 6000, A(INT=2)), 6: (A(SAB=2, CAR=-1), 6000, A(SAB=2))}.items()},
    **{("recompensa_amarga", r, "unica"): (a, x, None, {}) for r, (a, x) in {
        1: (A(INT=2, SAB=2), 0), 2: (A(), 0), 3: (A(), 0), 4: (A(), 0),
        5: (A(CON=2), 6000), 6: (A(), 0), 7: (A(), 0), 8: (A(SAB=2, CON=-1), 6000)}.items()},
    **{("rivalidade", r, "unica"): (a, 0, None, c) for r, (a, c) in {
        1: (A(DES=2), A(DES=1)), 2: (A(INT=2), A(INT=1)), 3: (A(FOR=2), A(FOR=1)),
        4: (A(CAR=2), A(SAB=1)), 5: (A(CON=2), A(CON=1)), 6: (A(CAR=2), A(CAR=1))}.items()},
}


def _mesa_com(ficha, roll, variante):
    est = novo_estado(CONT, ids=gerador_ids())
    est["jogadores"] = [{"id": 1, "nome": "Ana", "assento": 0, "personagem": None}, {"id": 2, "nome": "Bia", "assento": 1, "personagem": None}]
    f = CONT.ficha(ficha)
    from grizzled.engine.auto import subescolhas_validas
    v = next(v for v in f.linha(roll).variants if v.id == variante)
    est["escolhas"].append({"id": 1, "jogador_id": 1, "ficha_id": ficha, "linha_roll": roll, "variante_id": variante, "slot": 0,
                            "dado_id": None, "alvo_jogador_id": 2 if ficha == "rivalidade" else None,
                            "subescolhas": subescolhas_validas(CONT, v.effects, None), "confirmada": True})
    return est


@pytest.mark.parametrize("chave", sorted(ESPERADO), ids=lambda c: f"{c[0]}-{c[1]}-{c[2]}")
def test_linha_aplica_efeitos_do_livro(chave):
    proprios, xp, classe, cruzados = ESPERADO[chave]
    est = _mesa_com(*chave)
    r = calcular_mesa(CONT, est)
    for atr in ("FOR", "DES", "CON", "INT", "SAB", "CAR"):
        assert r[1]["atributos"][atr]["valor"] == 5 + proprios.get(atr, 0), (chave, atr)
        assert r[2]["atributos"][atr]["valor"] == 5 + cruzados.get(atr, 0), (chave, atr, "cruzado")
    assert r[1]["xp"] == xp
    assert r[1]["classe"] == classe


def test_toda_variante_de_linha_esta_coberta():
    cobertas = set(ESPERADO)
    for f in CONT.fichas_mesa:
        for l in f.linhas:
            for v in l.variants:
                assert (f.id, l.roll, v.id) in cobertas, (f.id, l.roll, v.id)


def test_cruzado_esquerda_direita_com_tres_jogadores():
    m = MesaTeste(["Bruno", "Rafael", "Calvin"])  # assentos 0, 1, 2
    est = m.est
    est["estado"] = "esteira"
    bruno, rafael, calvin = m.ids["Bruno"], m.ids["Rafael"], m.ids["Calvin"]
    base = {"slot": 0, "dado_id": None, "alvo_jogador_id": None, "subescolhas": {}, "confirmada": True}
    est["escolhas"] += [
        {"id": 1, "jogador_id": bruno, "ficha_id": "primeira_aventura", "linha_roll": 3, "variante_id": "ladino", **base},
        {"id": 2, "jogador_id": rafael, "ficha_id": "escapamos", "linha_roll": 4, "variante_id": "unica", **base},
        {"id": 3, "jogador_id": calvin, "ficha_id": "primeira_aventura", "linha_roll": 6, "variante_id": "mago", **base},
    ]
    r = m.fichas()
    assert r["Rafael"]["atributos"]["SAB"]["valor"] == 5 + 4  # Bruno -> à esquerda dele (Rafael)
    assert r["Bruno"]["atributos"]["CON"]["valor"] == 5 + 2   # Rafael -> à direita dele (Bruno)
    assert r["Bruno"]["atributos"]["INT"]["valor"] == 5 + 4   # Calvin é o último; a esquerda dele volta ao assento 0
