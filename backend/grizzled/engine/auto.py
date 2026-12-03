"""Preenchimento automático de subescolhas válidas (usado em testes e simulações)."""
from __future__ import annotations

import random
from typing import Any, Optional

from .conteudo import Conteudo, Efeito


def subescolhas_validas(cont: Conteudo, efeitos: list[Efeito], classe: Optional[str], rng: Optional[random.Random] = None,
                        _sub: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    rng = rng or random.Random(0)
    sub = _sub if _sub is not None else {}
    for e in efeitos:
        if e.type == "choose":
            idx = sorted(rng.sample(range(len(e["options"])), e["count"]))
            sub[e.id] = idx
            subescolhas_validas(cont, [e["options"][i] for i in idx], classe, rng, sub)
        elif e.type == "group":
            subescolhas_validas(cont, e["effects"], classe, rng, sub)
        elif e.type == "free_text":
            sub[e.id] = "Exemplo"
        elif e.type == "choose_spell":
            sub[e.id] = cont.lista_magias(e["kind"])[0]
        elif e.type == "choose_weapon":
            filtro, mn, mx = e.get("filtro", "todas"), e.get("min", 1), e.get("max", 1)
            ids = [a for a, v in cont.armas.items() if filtro == "todas" or v.tipo == filtro]
            sub[e.id] = rng.sample(ids, rng.randint(mn, mx))
        elif e.type == "choose_armor":
            limite = cont.armaduras[e["limite"]]["rank"]
            maxc = cont.classes[classe].armadura_max if classe else 0
            ok = [a for a, v in cont.armaduras.items() if v["rank"] <= min(limite, maxc)]
            sub[e.id] = {"armadura": rng.choice(ok + [None]), "escudo": rng.choice(list(cont.escudos) + [None]) if e.get("escudo") else None}
    return sub
