"""Converte entre as linhas do banco e o dict de estado que o motor enxerga."""
from __future__ import annotations

import random
from datetime import datetime
from typing import Any, Callable

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .db import Correcao, Dado, Escolha, Evento, Jogador, Liberacao, Mesa, PosseFicha, Pergunta, Resposta, agora_utc
from .engine.estado import COLECOES

CAMPOS = {
    "jogadores": (Jogador, ["id", "nome", "personagem", "assento", "conectado"]),
    "dados": (Dado, ["id", "jogador_id", "tipo", "valor", "origem", "gasto_em"]),
    "liberacoes": (Liberacao, ["id", "jogador_id", "ficha_id", "tipo", "usada", "escolha_id"]),
    "correcoes": (Correcao, ["id", "jogador_id", "campo", "valor", "autor"]),
    "perguntas": (Pergunta, ["id", "ficha_id", "texto", "do_livro"]),
    "respostas": (Resposta, ["id", "pergunta_id", "jogador_id", "texto"]),
    "eventos": (Evento, ["id", "momento", "tipo", "jogador_id", "texto"]),
    "escolhas": (Escolha, ["id", "jogador_id", "ficha_id", "linha_roll", "variante_id", "slot", "dado_id", "alvo_jogador_id",
                           "subescolhas", "reaberta"]),
}


def _ids_jogadores(sess: Session, mesa_id: int) -> list[int]:
    return list(sess.scalars(select(Jogador.id).where(Jogador.mesa_id == mesa_id)))


def carregar_estado(sess: Session, mesa: Mesa, ids: Callable[[str], int]) -> dict[str, Any]:
    est: dict[str, Any] = {"codigo": mesa.codigo, "estado": mesa.estado, "posse": {}, "_ids": ids, "_rng": random.SystemRandom()}
    jids = _ids_jogadores(sess, mesa.id)
    for nome, (modelo, campos) in CAMPOS.items():
        if nome == "jogadores":
            q = select(modelo).where(modelo.mesa_id == mesa.id)
        elif nome in ("perguntas", "eventos"):
            q = select(modelo).where(modelo.mesa_id == mesa.id)
        elif nome == "respostas":
            q = select(modelo).where(modelo.jogador_id.in_(jids)) if jids else select(modelo).where(False)
        else:
            q = select(modelo).where(modelo.jogador_id.in_(jids)) if jids else select(modelo).where(False)
        est[nome] = []
        for r in sess.scalars(q.order_by(modelo.id)):
            d = {c: getattr(r, c) for c in campos}
            if nome == "escolhas":
                d["confirmada"] = r.confirmada_em is not None
                d["subescolhas"] = dict(r.subescolhas or {})
            est[nome].append(d)
    for p in sess.scalars(select(PosseFicha).where(PosseFicha.mesa_id == mesa.id)):
        est["posse"][p.ficha_id] = {"jogador_id": p.jogador_id, "situacao": p.situacao}
    return est


def salvar_estado(sess: Session, mesa: Mesa, est: dict[str, Any]) -> None:
    mesa.estado = est["estado"]
    mesa.ultima_atividade = agora_utc()
    # jogadores primeiro (FKs)
    for nome in ("jogadores", "dados", "escolhas", "liberacoes", "correcoes", "perguntas", "respostas", "eventos"):
        modelo, campos = CAMPOS[nome]
        existentes = {r.id: r for r in sess.scalars(_consulta(modelo, nome, sess, mesa))}
        vistos = set()
        for d in est[nome]:
            vistos.add(d["id"])
            linha = existentes.get(d["id"])
            if linha is None:
                kw = {c: d.get(c) for c in campos}
                if nome == "jogadores":
                    kw.update(mesa_id=mesa.id, token=d["token"])
                if nome in ("perguntas", "eventos"):
                    kw["mesa_id"] = mesa.id
                if nome == "escolhas":
                    kw["confirmada_em"] = agora_utc() if d.get("confirmada") else None
                sess.add(modelo(**kw))
            else:
                for c in campos:
                    if c != "id":
                        setattr(linha, c, d.get(c))
                if nome == "escolhas":
                    if d.get("confirmada") and linha.confirmada_em is None:
                        linha.confirmada_em = agora_utc()
                    elif not d.get("confirmada"):
                        linha.confirmada_em = None
        for i, r in existentes.items():
            if i not in vistos:
                sess.delete(r)
        sess.flush()
    sess.execute(delete(PosseFicha).where(PosseFicha.mesa_id == mesa.id))
    for fid, p in est["posse"].items():
        sess.add(PosseFicha(mesa_id=mesa.id, ficha_id=fid, jogador_id=p["jogador_id"], situacao=p["situacao"], desde=agora_utc()))
    sess.flush()


def _consulta(modelo, nome, sess: Session, mesa: Mesa):  # noqa: ANN001
    if nome in ("jogadores", "perguntas", "eventos"):
        return select(modelo).where(modelo.mesa_id == mesa.id)
    jids = _ids_jogadores(sess, mesa.id)
    if not jids:
        return select(modelo).where(False)
    return select(modelo).where(modelo.jogador_id.in_(jids))
