"""Estado de uma mesa como dicts simples (o que o motor enxerga)."""
from __future__ import annotations

import itertools
import random
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from .conteudo import Conteudo

COLECOES = ("jogadores", "dados", "escolhas", "liberacoes", "correcoes", "perguntas", "respostas", "eventos")


def agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def gerador_ids(inicio: int = 1) -> Callable[[str], int]:
    c = itertools.count(inicio)
    return lambda _colecao: next(c)


def novo_estado(cont: Conteudo, codigo: str = "ABCDEF", ids: Optional[Callable[[str], int]] = None,
                rng: Optional[random.Random] = None) -> dict[str, Any]:
    ids = ids or gerador_ids()
    est: dict[str, Any] = {
        "codigo": codigo, "estado": "lobby", "posse": {},
        **{c: [] for c in COLECOES},
        "_ids": ids, "_rng": rng or random.SystemRandom(),
    }
    for f in cont.fichas_mesa:  # as 3 perguntas do livro
        if f.pergunta_mestre:
            est["perguntas"].append({"id": ids("perguntas"), "ficha_id": f.id, "texto": f.pergunta_mestre, "do_livro": True})
    return est


def jogador_por_id(est: dict, jid: int) -> dict:
    for j in est["jogadores"]:
        if j["id"] == jid:
            return j
    raise KeyError(jid)


def registrar(est: dict, tipo: str, texto: str, jogador_id: Optional[int] = None) -> dict:
    ev = {"id": est["_ids"]("eventos"), "momento": agora(), "tipo": tipo, "jogador_id": jogador_id, "texto": texto}
    est["eventos"].append(ev)
    return ev
