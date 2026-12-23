"""Exporta a ficha calculada como Actor JSON do Foundry VTT (sistema "beyond-the-wall", v1.3.1)."""
from __future__ import annotations

import io
import json
import zipfile
from html import escape
from typing import Any

SISTEMA = "beyond-the-wall"
VERSAO_SISTEMA = "1.3.1"
VERSAO_NUCLEO = "14.369"
ATRIBUTOS = {"str": "FOR", "dex": "DES", "con": "CON", "int": "INT", "wis": "SAB", "cha": "CAR"}
SALVAMENTOS = {"poison": "salv_veneno", "spell": "salv_magia", "breath": "salv_sopro",
               "magicItem": "salv_item_magico", "polymorph": "salv_polimorfia"}


def _n(v: Any, padrao: int = 0) -> int:
    return int(v) if isinstance(v, (int, float)) else padrao


def _lista(titulo: str, itens: list[str]) -> str:
    if not itens:
        return ""
    return f"<h3>{escape(titulo)}</h3><ul>" + "".join(f"<li>{i}</li>" for i in itens) + "</ul>"


def _notas(p: dict[str, Any]) -> str:
    e = escape
    armas = [f"{e(a['nome'])}: acertar {a['acertar']:+d}, dano {e(a['dano'])}" for a in p["armas"]]
    taticas = [f"<b>{e(t['nome'])}</b>" + (f": {e(t['descricao'])}" if t["descricao"] else "") for t in p["taticas"]]
    aliados = [f"<b>{e(a['nome'])}{' ×' + str(a['quantidade']) if a['quantidade'] > 1 else ''}</b> — {e(a['stats'])}" for a in p["aliados"]]
    equip = [e(x) for x in p["equipamento"] + p["itens"]] + [f"✦ {e(x)}" for x in p["itens_magicos"]]
    html = _lista("Habilidades de classe", [e(x) for x in p["habilidades_classe"]] + taticas)
    html += _lista("Perícias", [e(x) for x in p["pericias"]])
    html += _lista("Armas", armas)
    html += _lista("Equipamento", equip)
    m = p.get("magias")
    if m:
        html += (f"<h3>Magias · {e(m['guia'])}</h3><p>Truques: {e(', '.join(m['truques']))}.<br>"
                 f"Feitiços: {e(', '.join(m['feiticos']))}.<br>Rituais: {e(', '.join(m['rituais']))}.</p>")
    html += _lista("Amigos, contratados e aliados", aliados)
    outros = [("Idiomas conhecidos", p.get("idiomas")), ("Nº máximo de aliados", p.get("max_aliados")),
              ("Salvamento contra controle de mente", p.get("salv_controle_mente"))]
    html += _lista("Outros", [f"{e(k)}: {v}" for k, v in outros if v is not None])
    html += _lista("Notas", [e(x) for x in p["notas"]])
    return html


def _historia(p: dict[str, Any]) -> str:
    e = escape
    html = ""
    for h in p["historia"]:
        html += f"<h3>{e(h['ficha'])}: {e(h['titulo'])}</h3>"
        if h.get("com"):
            html += f"<p><i>com {e(h['com'])}</i></p>"
        if h.get("texto"):
            html += f"<p>{e(h['texto'])}</p>"
        for q in h["perguntas"]:
            if q["resposta"]:
                html += f"<p><i>{e(q['pergunta'])}</i> {e(q['resposta'])}</p>"
    return html


def ator_foundry(p: dict[str, Any]) -> dict[str, Any]:
    """`p` é a ficha calculada de um jogador (`calcular_jogador`)."""
    nome = p["nome_personagem"]
    img = "icons/svg/mystery-man.svg"
    atr = p["atributos"]
    return {
        "name": nome,
        "type": "character",
        "img": img,
        "system": {
            "abilities": {k: {"value": _n(atr[v]["valor"], 10), "max": None} for k, v in ATRIBUTOS.items()},
            "ac": _n(p.get("ca"), 10),
            "alignment": "neutral",
            "bab": _n(p.get("bba")),
            "hd": str(_n(p.get("nivel"))),
            "hp": {"value": _n(p.get("pv")), "max": _n(p.get("pv"))},
            "initiative": _n(p.get("iniciativa")),
            "notes": _notas(p),
            "saves": {k: {"value": _n(p.get(v), 20), "max": None} for k, v in SALVAMENTOS.items()},
            "xp": {"value": _n(p.get("xp")), "max": None},
            "background": _historia(p),
            "currency": {"gold": 0, "silver": 0, "copper": 0},
            "fortunePoints": {"value": _n(p.get("sorte")), "max": _n(p.get("sorte"))},
            "level": _n(p.get("nivel")),
        },
        "prototypeToken": {
            "name": nome, "displayName": 0, "actorLink": False, "width": 1, "height": 1, "depth": 1,
            "texture": {"src": img, "anchorX": 0.5, "anchorY": 0.5, "fit": "contain", "scaleX": 1, "scaleY": 1,
                        "tint": "#ffffff", "alphaThreshold": 0.75},
            "lockRotation": False, "rotation": 0, "alpha": 1, "disposition": 1, "displayBars": 0,
            "bar1": {"attribute": "hp"}, "bar2": {"attribute": None},
            "sight": {"enabled": True}, "flags": {}, "randomImg": False, "appendNumber": False, "prependAdjective": False,
        },
        "items": [],
        "effects": [],
        "folder": None,
        "ownership": {"default": 0},
        "flags": {},
        "_stats": {"coreVersion": VERSAO_NUCLEO, "systemId": SISTEMA, "systemVersion": VERSAO_SISTEMA},
    }


def gerar_json(p: dict[str, Any]) -> bytes:
    return json.dumps(ator_foundry(p), ensure_ascii=False, indent=2).encode("utf-8")


def gerar_zip(personagens: list[dict[str, Any]], nome_arquivo) -> bytes:  # noqa: ANN001
    buf = io.BytesIO()
    usados: set[str] = set()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in personagens:
            base = nome_arquivo(p["nome_personagem"]); n = base; i = 2
            while n in usados:
                n = f"{base}-{i}"; i += 1
            usados.add(n)
            z.writestr(f"{n}.json", gerar_json(p))
    return buf.getvalue()
