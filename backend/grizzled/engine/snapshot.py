"""Monta o estado completo da mesa que o servidor manda aos navegadores."""
from __future__ import annotations

from typing import Any, Optional

from .calculo import FICHA_CLASSE, calcular_mesa
from .conteudo import Conteudo
from .esteira import fila_do_jogador, na_mao_de_todos, pendencias_finalizar, slots_necessarios
from .validacao import avisos_mesa, variante_bloqueada


def montar_snapshot(cont: Conteudo, est: dict, voce: dict[str, Any]) -> dict[str, Any]:
    fichas = calcular_mesa(cont, est)
    na_mao = na_mao_de_todos(cont, est) if est["estado"] in ("esteira", "exclusivas") else {}
    jogs = sorted(est["jogadores"], key=lambda j: j["assento"])
    jogadores = []
    for j in jogs:
        jid = j["id"]
        jogadores.append({
            "id": jid, "nome": j["nome"], "assento": j["assento"], "conectado": bool(j.get("conectado")),
            "personagem": fichas[jid]["nome_personagem"],
            "personagem_nomeado": fichas[jid]["personagem_nomeado"],
            "classe": fichas[jid]["classe"],
            "dados": [{"id": d["id"], "tipo": d["tipo"], "valor": d["valor"], "origem": d["origem"], "gasto_em": d["gasto_em"]}
                      for d in est["dados"] if d["jogador_id"] == jid],
            "fila": fila_do_jogador(cont, est, jid) if est["estado"] in ("esteira", "exclusivas") else [],
            "na_mao": na_mao.get(jid),
            "slots_equipamento": slots_necessarios(cont, est, jid, "equipamento") if est["estado"] != "lobby" else 1,
        })
    bloqueios = []
    if est["estado"] in ("esteira", "exclusivas"):
        pa = cont.ficha("primeira_aventura")
        for l in pa.linhas:
            for v in l.variants:
                motivo = variante_bloqueada(cont, est, -1, pa.id, l.roll, v.id)
                if motivo:
                    bloqueios.append({"ficha_id": pa.id, "roll": l.roll, "variante_id": v.id, "motivo": motivo})
    ocupadas: dict[str, dict[int, int]] = {}
    for e in est["escolhas"]:
        if e["ficha_id"] != FICHA_CLASSE and cont.tem_ficha(e["ficha_id"]) and cont.ficha(e["ficha_id"]).exclusiva:
            ocupadas.setdefault(e["ficha_id"], {})[e["linha_roll"]] = e["jogador_id"]
    snap: dict[str, Any] = {
        "mesa": {"codigo": est["codigo"], "estado": est["estado"]},
        "voce": voce,
        "jogadores": jogadores,
        "posse": {fid: p for fid, p in est["posse"].items()},
        "escolhas": [{k: e.get(k) for k in ("id", "jogador_id", "ficha_id", "linha_roll", "variante_id", "slot", "dado_id",
                                            "alvo_jogador_id", "subescolhas", "confirmada", "reaberta")}
                     for e in est["escolhas"]],
        "perguntas": est["perguntas"],
        "respostas": est["respostas"],
        "eventos": est["eventos"][-200:],
        "personagens": {str(k): v for k, v in fichas.items()},
        "bloqueios": bloqueios,
        "ocupadas": {f: {str(r): j for r, j in o.items()} for f, o in ocupadas.items()},
        "liberacoes": [{"jogador_id": l["jogador_id"], "ficha_id": l["ficha_id"], "usada": bool(l.get("usada"))} for l in est["liberacoes"]],
    }
    if voce.get("papel") == "mestre":
        snap["avisos"] = avisos_mesa(cont, est, na_mao) if na_mao else []
        snap["pode_finalizar"] = est["estado"] == "exclusivas" and not pendencias_finalizar(cont, est)
        snap["pendencias_finalizar"] = pendencias_finalizar(cont, est) if est["estado"] == "exclusivas" else []
    return snap
