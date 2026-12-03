"""Regras de mesa: dados, exclusividade, 5º mago, alvo da Rivalidade, reabertura."""
import pytest

from grizzled.engine.esteira import ErroRegra

from helpers import MesaTeste


def mesa(n=3, **kw):
    nomes = ["Ana", "Bruno", "Carla", "Davi", "Elis", "Fabio"][:n]
    m = MesaTeste(nomes, **kw)
    for i, nm in enumerate(nomes):
        m.dados(nm, [1 + i % 8, 2 + i % 7, 8 - i % 8], [1 + i % 6, 3, 6 - i % 6])
    return m


def erro(codigo):
    return pytest.raises(ErroRegra, match=".*") if codigo is None else _Erro(codigo)


class _Erro:
    def __init__(self, c): self.c = c
    def __enter__(self): return self
    def __exit__(self, t, v, tb):
        assert t is ErroRegra, f"esperava ErroRegra({self.c}), veio {t}"
        assert v.codigo == self.c, f"codigo {v.codigo}: {v.mensagem}"
        return True


def test_nao_inicia_com_menos_de_2_ou_sem_dados():
    m = MesaTeste(["Ana"])
    m.dados("Ana", [1, 2, 3], [1, 2, 3])
    with erro("nao_pode_iniciar"):
        m.iniciar()
    m2 = MesaTeste(["Ana", "Bruno"])
    m2.dados("Ana", [1, 2, 3], [1, 2, 3])
    with erro("nao_pode_iniciar"):
        m2.iniciar()


def test_nao_entra_depois_do_lobby_nem_passa_de_6():
    m = mesa(6)
    with erro("mesa_cheia"):
        from grizzled.engine import acoes
        acoes.adicionar_jogador(m.est, "Gil")
    m.iniciar()
    from grizzled.engine import acoes
    with erro("estado_invalido"):
        acoes.adicionar_jogador(m.est, "Gil")


def test_dados_podem_ser_rolados_de_novo_ou_editados_e_fisicos_validos():
    m = MesaTeste(["Ana", "Bruno"])
    m.exec("Ana", acao="rolar_dados")
    assert len(m.est["dados"]) == 6
    m.exec("Ana", acao="rolar_dados")  # rolar de novo troca os dados, sem acumular
    assert len(m.est["dados"]) == 6
    m.dados("Ana", [1, 2, 3], [4, 5, 6])  # editar também troca
    assert sorted(d["valor"] for d in m.est["dados"]) == [1, 2, 3, 4, 5, 6]
    assert "editou os dados" in m.est["eventos"][-1]["texto"]
    with erro("dados_invalidos"):
        m.dados("Bruno", [9, 1, 1], [1, 1, 1])
    with erro("dados_invalidos"):
        m.dados("Bruno", [1, 1, 1], [7, 1, 1])
    m.dados("Bruno", [1, 2, 3], [4, 5, 6])
    assert {d["origem"] for d in m.est["dados"] if d["jogador_id"] == m.ids["Bruno"]} == {"fisica"}
    assert any("(dados físicos)" in e["texto"] for e in m.est["eventos"])


def test_so_a_ficha_na_mao_e_so_na_vez():
    m = mesa(3)
    m.iniciar()
    assert m.na_mao("Ana") == "juventude" and m.na_mao("Bruno") is None
    with erro("sem_ficha"):
        m.escolher("Bruno", "juventude", 2)
    with erro("sem_ficha"):
        m.escolher("Ana", "primeira_aventura", 3)


def test_dado_do_tipo_errado_e_valor_diferente_da_linha():
    m = mesa(3)
    m.iniciar()
    d6 = next(d for d in m.est["dados"] if d["jogador_id"] == m.ids["Ana"] and d["tipo"] == "d6")
    v = CONT_V = m.cont.ficha("juventude").linha(d6["valor"]).variants[0]
    with erro("dado_tipo"):
        m.exec("Ana", acao="escolher", ficha_id="juventude", roll=d6["valor"], variante_id=v.id, dado_id=d6["id"], subescolhas={})
    d8 = next(d for d in m.est["dados"] if d["jogador_id"] == m.ids["Ana"] and d["tipo"] == "d8")
    outra = 1 if d8["valor"] != 1 else 2
    with erro("dado_valor"):
        m.exec("Ana", acao="escolher", ficha_id="juventude", roll=outra, variante_id="unica", dado_id=d8["id"], subescolhas={})
    with erro("dado_invalido"):
        outro = next(d for d in m.est["dados"] if d["jogador_id"] == m.ids["Bruno"] and d["tipo"] == "d8")
        m.exec("Ana", acao="escolher", ficha_id="juventude", roll=outro["valor"], variante_id="unica", dado_id=outro["id"], subescolhas={})


def test_dado_gasto_duas_vezes():
    m = MesaTeste(["Ana", "Bruno"])
    m.dados("Ana", [3, 3, 5], [1, 2, 3])
    m.dados("Bruno", [1, 2, 4], [1, 2, 3])
    m.iniciar()
    usado = m.dado_livre("Ana", "d8", 3)
    m.jogar("Ana", "juventude", 3)
    assert next(d for d in m.est["dados"] if d["id"] == usado)["gasto_em"] is not None
    v = m.cont.ficha("primeira_aventura").linha(3).variants[0]
    with erro("dado_gasto"):
        m.exec("Ana", acao="escolher", ficha_id="primeira_aventura", roll=3, variante_id=v.id, dado_id=usado, subescolhas={})
    m.jogar("Ana", "primeira_aventura", 3, "ladino")  # o outro 3 serve


def test_trocar_o_rascunho_devolve_o_dado():
    m = MesaTeste(["Ana", "Bruno"])
    m.dados("Ana", [3, 4, 5], [1, 2, 3])
    m.dados("Bruno", [1, 2, 4], [1, 2, 3])
    m.iniciar()
    m.escolher("Ana", "juventude", 3)
    m.escolher("Ana", "juventude", 4)
    livres = {d["valor"] for d in m.est["dados"] if d["jogador_id"] == m.ids["Ana"] and d["tipo"] == "d8" and d["gasto_em"] is None}
    assert livres == {3, 5}


def test_subescolhas_obrigatorias_antes_do_ok():
    m = mesa(2)
    m.iniciar()
    roll = next(d["valor"] for d in m.est["dados"] if d["jogador_id"] == m.ids["Ana"] and d["tipo"] == "d8")
    dado = m.dado_livre("Ana", "d8", roll)
    m.exec("Ana", acao="escolher", ficha_id="juventude", roll=roll, variante_id="unica", dado_id=dado, subescolhas={})
    with erro("subescolha"):
        m.exec("Ana", acao="confirmar", ficha_id="juventude")
    assert m.na_mao("Ana") == "juventude"  # não passou


def test_pergunta_do_mestre_precisa_de_resposta_antes_do_ok():
    m = MesaTeste(["Ana", "Bruno"])
    m.dados("Ana", [2, 2, 2], [1, 1, 1])
    m.dados("Bruno", [1, 2, 3], [1, 1, 1])
    m.iniciar()
    m.jogar("Ana", "juventude", 2)
    m.jogar("Bruno", "juventude", 1)
    m.escolher("Ana", "primeira_aventura", 2)
    with erro("pergunta"):
        m.exec("Ana", acao="confirmar", ficha_id="primeira_aventura")
    m.responder_perguntas("Ana", "primeira_aventura")
    m.exec("Ana", acao="confirmar", ficha_id="primeira_aventura")


def test_pergunta_criada_pelo_mestre_e_perguntas_do_livro():
    m = mesa(2)
    livro = [p for p in m.est["perguntas"] if p["do_livro"]]
    assert [p["ficha_id"] for p in livro] == ["primeira_aventura", "escapamos", "rivalidade"]
    m.iniciar()
    m.exec(None, acao="criar_pergunta", ficha_id="juventude", texto="Qual era o nome da sua aldeia?")
    assert any(not p["do_livro"] for p in m.est["perguntas"])
    with erro("so_mestre"):
        m.exec("Ana", acao="criar_pergunta", ficha_id="juventude", texto="x")


def test_escolha_livre_do_mestre_nao_gasta_dado():
    m = mesa(2)
    m.iniciar()
    with erro("sem_dado"):
        m.escolher("Ana", "juventude", 8, livre=True)
    m.exec(None, acao="liberar_escolha", jogador_id=m.ids["Ana"], ficha_id="juventude")
    m.jogar("Ana", "juventude", 8, livre=True)
    assert all(d["gasto_em"] is None for d in m.est["dados"] if d["jogador_id"] == m.ids["Ana"])
    assert m.na_mao("Bruno") == "juventude"
    assert all(l["usada"] for l in m.est["liberacoes"])  # a liberação vale uma vez só


def _rivalidade_na_mao(m, nome):
    m.est["estado"] = "esteira"
    m.est["posse"]["rivalidade"] = {"jogador_id": m.ids[nome], "situacao": "em_mao"}
    return next(d["valor"] for d in m.est["dados"] if d["jogador_id"] == m.ids[nome] and d["tipo"] == "d6")


def test_alvo_da_rivalidade_e_outro_jogador():
    m = mesa(3)
    roll = _rivalidade_na_mao(m, "Ana")
    with erro("alvo"):
        m.escolher("Ana", "rivalidade", roll, alvo="Ana")
    m.escolher("Ana", "rivalidade", roll, alvo="Bruno")
    m.responder_perguntas("Ana", "rivalidade")
    m.exec("Ana", acao="confirmar", ficha_id="rivalidade")
    assert any(e["alvo_jogador_id"] == m.ids["Bruno"] for e in m.est["escolhas"])


def test_rivalidade_exige_alvo_para_o_ok():
    m = mesa(3)
    roll = _rivalidade_na_mao(m, "Ana")
    m.escolher("Ana", "rivalidade", roll)
    m.responder_perguntas("Ana", "rivalidade")
    with erro("alvo"):
        m.exec("Ana", acao="confirmar", ficha_id="rivalidade")


def test_reabertura_tira_os_efeitos_e_reentra_depois_da_nova_confirmacao():
    m = MesaTeste(["Ana", "Bruno"])
    m.dados("Ana", [8, 1, 2], [1, 2, 3])
    m.dados("Bruno", [1, 2, 3], [1, 2, 3])
    m.iniciar()
    m.jogar("Ana", "juventude", 8)
    assert m.fichas()["Ana"]["atributos"]["SAB"]["valor"] == 9
    m.exec(None, acao="reabrir", jogador_id=m.ids["Ana"], ficha_id="juventude")
    assert m.fichas()["Ana"]["atributos"]["SAB"]["valor"] == 5  # efeitos saíram
    assert any("reabriu" in e["texto"] for e in m.est["eventos"])
    m.jogar("Ana", "juventude", 1)  # refaz sem a ficha na mão (reaberta)
    f = m.fichas()["Ana"]["atributos"]
    assert f["CON"]["valor"] == 9 and f["SAB"]["valor"] == 5
    estado = {d["valor"]: d["gasto_em"] is not None for d in m.est["dados"] if d["jogador_id"] == m.ids["Ana"] and d["tipo"] == "d8"}
    assert estado == {8: False, 1: True, 2: False}
    assert m.na_mao("Bruno") == "juventude"  # reabrir não devolve a ficha


def test_reabrir_recalcula_o_cruzado_dos_outros():
    m = MesaTeste(["Ana", "Bruno"])
    m.dados("Ana", [1, 3, 5], [1, 2, 3])
    m.dados("Bruno", [1, 2, 4], [1, 2, 3])
    m.iniciar()
    m.jogar("Ana", "juventude", 1)
    m.jogar("Bruno", "juventude", 1)
    antes = m.fichas()["Bruno"]["atributos"]["SAB"]["valor"]
    m.jogar("Ana", "primeira_aventura", 3, "ladino")  # cruzado: +4 SAB à esquerda de Ana = Bruno
    assert m.fichas()["Bruno"]["atributos"]["SAB"]["valor"] == antes + 4
    m.exec(None, acao="reabrir", jogador_id=m.ids["Ana"], ficha_id="primeira_aventura")
    assert m.fichas()["Bruno"]["atributos"]["SAB"]["valor"] == antes


def test_so_o_mestre_reabre_corrige_e_finaliza():
    m = mesa(2)
    m.iniciar()
    for acao, extra in (("reabrir", dict(jogador_id=1, ficha_id="juventude")), ("corrigir", dict(jogador_id=1, campo="pv", valor=3)),
                        ("finalizar", {}), ("liberar_escolha", dict(jogador_id=1, ficha_id="juventude"))):
        with erro("so_mestre"):
            m.exec("Ana", acao=acao, **extra)


def test_corrigir_campo_invalido():
    m = mesa(2)
    m.iniciar()
    with erro("campo_invalido"):
        m.exec(None, acao="corrigir", jogador_id=m.ids["Ana"], campo="dinheiro", valor=3)
    with erro("valor_invalido"):
        m.exec(None, acao="corrigir", jogador_id=m.ids["Ana"], campo="pv", valor="muito")


def test_ficha_2_so_chega_ao_assento_0_depois_que_ele_passa_a_1():
    m = MesaTeste(["Ana", "Bruno", "Carla"])
    for n in m.ids:
        m.dados(n, [1, 2, 3], [1, 2, 3])
    m.iniciar()
    assert [m.na_mao(n) for n in ("Ana", "Bruno", "Carla")] == ["juventude", None, None]
    m.jogar("Ana", "juventude", 1)
    assert m.na_mao("Ana") == "primeira_aventura" and m.na_mao("Bruno") == "juventude"


def test_fichas_passam_uma_a_uma_sem_acumular_na_fila():
    """Cada jogador segura uma ficha só; a confirmada espera o próximo assento ficar livre."""
    from grizzled.engine.esteira import fila_do_jogador
    m = MesaTeste(["Ana", "Bruno", "Carla"])
    for n in m.ids:
        m.dados(n, [1, 2, 3], [1, 2, 3])
    m.iniciar()
    m.jogar("Ana", "juventude", 1)
    assert (m.na_mao("Ana"), m.na_mao("Bruno")) == ("primeira_aventura", "juventude")
    m.jogar("Ana", "primeira_aventura", 2, "guerreiro")
    # Bruno ainda segura a juventude: a 2ª ficha espera com a Ana e ela não recebe a 3ª
    assert m.na_mao("Ana") is None and m.na_mao("Bruno") == "juventude"
    assert fila_do_jogador(m.cont, m.est, m.ids["Bruno"]) == ["juventude"]
    assert m.est["posse"]["primeira_aventura"]["situacao"] == "passando"
    assert m.est["posse"]["doce_recompensa"]["situacao"] == "aguardando"
    m.jogar("Bruno", "juventude", 1)
    # tudo anda um passo junto: Carla pega a 1ª, Bruno a 2ª, Ana a 3ª
    assert (m.na_mao("Ana"), m.na_mao("Bruno"), m.na_mao("Carla")) == ("doce_recompensa", "primeira_aventura", "juventude")


def test_cinco_magos_variante_bloqueada_alternativa_ladina_vale():
    m = MesaTeste(["A", "B", "C", "D", "E"])
    for n in m.ids:
        m.dados(n, [6, 6, 6], [1, 1, 1])
    m.iniciar()
    for n in m.ids:
        m.jogar(n, "juventude", 6)
    for n in ("A", "B", "C", "D"):
        m.jogar(n, "primeira_aventura", 6, "mago")
    assert sum(m.classe(n) == "mago" for n in "ABCD") == 4
    with erro("limite_magos"):
        m.escolher("E", "primeira_aventura", 6, "mago")
    m.jogar("E", "primeira_aventura", 6, "ladino")
    assert m.classe("E") == "ladino"


def test_cinco_magos_linha_7_bloqueada_e_interface_avisa_o_mestre():
    from grizzled.engine.snapshot import montar_snapshot
    m = MesaTeste(["A", "B", "C", "D", "E"])
    for n in "ABCD":
        m.dados(n, [6, 6, 6], [1, 1, 1])
    m.dados("E", [7, 7, 7], [1, 1, 1])
    m.iniciar()
    for n in m.ids:
        m.jogar(n, "juventude", 7 if n == "E" else 6)
    for n in "ABCD":
        m.jogar(n, "primeira_aventura", 6, "mago")
    with erro("limite_magos"):
        m.escolher("E", "primeira_aventura", 7)
    snap = montar_snapshot(m.cont, m.est, {"papel": "mestre"})
    assert any(a.startswith("E ") and "escolha livre" in a for a in snap["avisos"])
    assert {(b["roll"], b["variante_id"]) for b in snap["bloqueios"]} == {(6, "mago"), (7, "mago"), (8, "mago")}
    m.exec(None, acao="liberar_escolha", jogador_id=m.ids["E"], ficha_id="primeira_aventura")
    m.jogar("E", "primeira_aventura", 6, "ladino", livre=True)
