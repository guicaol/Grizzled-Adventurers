import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from grizzled.engine.conteudo import CAMINHO_PADRAO, Conteudo, TIPOS_EFEITO, carregar_conteudo

cont = carregar_conteudo()


def test_carrega_o_arquivo_real():
    assert [f.id for f in cont.fichas] == ["juventude", "primeira_aventura", "doce_recompensa", "escapamos",
                                            "recompensa_amarga", "rivalidade", "equipamento", "magos"]


def test_linhas_por_tipo_de_dado():
    for f in cont.fichas:
        if f.dado == "d8":
            assert len(f.linhas) == 8, f.id
        elif f.dado == "d6":
            assert len(f.linhas) == 6, f.id
    assert sum(f.dado == "d8" for f in cont.fichas) == 3 and sum(f.dado == "d6" for f in cont.fichas) == 3


def test_toda_primeira_aventura_da_classe():
    for l in cont.ficha("primeira_aventura").linhas:
        for v in l.variants:
            assert any(e.type == "class" for e in v.effects)


def test_compartilhamento_e_perguntas_como_na_especificacao():
    esperado = {"primeira_aventura": "esquerda", "escapamos": "direita", "rivalidade": "qualquer_outro"}
    for f in cont.fichas:
        assert f.compartilhada_com == esperado.get(f.id)
    assert {f.id for f in cont.fichas if f.pergunta_mestre} == {"primeira_aventura", "escapamos", "rivalidade"}
    assert {f.id for f in cont.fichas if f.exclusiva} == {"equipamento", "magos"}


def _todos(efeitos):
    for e in efeitos:
        yield e
        if e.type == "choose":
            yield from _todos(e["options"])
        if e.type == "group":
            yield from _todos(e["effects"])


def test_todo_efeito_tem_tipo_conhecido():
    for f in cont.fichas:
        for l in f.linhas:
            for v in l.variants:
                for e in _todos(v.effects):
                    assert e.type in TIPOS_EFEITO
            for e in _todos(l.cross_effects):
                assert e.type in TIPOS_EFEITO


def test_tipo_desconhecido_e_rejeitado():
    dados = json.loads(Path(CAMINHO_PADRAO).read_text(encoding="utf-8"))
    dados["fichas"][0]["linhas"][0]["variants"][0]["effects"].append({"type": "voar"})
    with pytest.raises(ValidationError):
        Conteudo.model_validate(dados)


def test_linhas_a_menos_e_rejeitado():
    dados = json.loads(Path(CAMINHO_PADRAO).read_text(encoding="utf-8"))
    dados["fichas"][0]["linhas"].pop()
    with pytest.raises(ValidationError):
        Conteudo.model_validate(dados)


def test_primeira_aventura_sem_classe_e_rejeitada():
    dados = json.loads(Path(CAMINHO_PADRAO).read_text(encoding="utf-8"))
    dados["fichas"][1]["linhas"][0]["variants"][0]["effects"] = [{"type": "xp", "value": 1}]
    with pytest.raises(ValidationError):
        Conteudo.model_validate(dados)


def test_tabelas_de_classe_tem_10_niveis():
    for nome, c in cont.classes.items():
        assert [n.nivel for n in c.niveis] == list(range(1, 11)), nome
        xps = [n.xp for n in c.niveis]
        assert xps == sorted(xps)


def test_modificadores():
    esperado = {1: -4, 2: -3, 3: -3, 4: -2, 5: -2, 6: -1, 8: -1, 9: 0, 12: 0, 13: 1, 15: 1, 16: 2, 17: 2, 18: 3, 19: 3, 25: 3, 40: 3}
    for v, m in esperado.items():
        assert cont.modificador(v) == m, v
