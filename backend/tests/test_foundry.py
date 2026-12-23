"""Exportação para o Foundry VTT: mesmo formato do Actor de modelo (sistema beyond-the-wall)."""
import json
import zipfile
import io

from grizzled.foundry import ator_foundry, gerar_json, gerar_zip
from grizzled.pdfgen import nome_arquivo

from test_exemplo_livro import mesa  # noqa: F401  (fixture da mesa do exemplo do livro)

CHAVES_SISTEMA = {"abilities", "ac", "alignment", "bab", "hd", "hp", "initiative", "notes", "saves", "xp",
                  "background", "currency", "fortunePoints", "level"}


def test_ator_tem_o_formato_do_modelo(mesa):  # noqa: F811
    p = mesa.fichas()["Rafael"]
    a = ator_foundry(p)
    assert a["type"] == "character" and a["name"] == p["nome_personagem"]
    assert set(a["system"]) == CHAVES_SISTEMA
    assert set(a["system"]["abilities"]) == {"str", "dex", "con", "int", "wis", "cha"}
    assert set(a["system"]["saves"]) == {"poison", "spell", "breath", "magicItem", "polymorph"}
    assert a["system"]["abilities"]["wis"]["value"] == 14 and a["system"]["abilities"]["str"]["value"] == 11
    assert a["system"]["ac"] == p["ca"] and a["system"]["hp"] == {"value": p["pv"], "max": p["pv"]}
    assert a["system"]["saves"]["poison"]["value"] == p["salv_veneno"]
    assert a["_stats"]["systemId"] == "beyond-the-wall"
    assert json.loads(gerar_json(p).decode("utf-8")) == a


def test_zip_com_um_json_por_personagem(mesa):  # noqa: F811
    z = zipfile.ZipFile(io.BytesIO(gerar_zip(list(mesa.fichas().values()), nome_arquivo)))
    assert len(z.namelist()) == 3 and all(n.endswith(".json") for n in z.namelist())
    assert all(json.loads(z.read(n))["type"] == "character" for n in z.namelist())
