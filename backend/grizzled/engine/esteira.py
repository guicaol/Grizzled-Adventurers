"""Máquina de estados da mesa e posse das fichas.  Sem rede e sem banco.

estado["estado"]: lobby | esteira | exclusivas | finalizada
estado["posse"]:  {ficha_id: {"jogador_id": int|None, "situacao": "aguardando"|"em_mao"|"fechada"}}
"""
from __future__ import annotations

from typing import Any, Optional

from .calculo import FICHA_CLASSE, calcular_mesa, classe_do_jogador
from .conteudo import Conteudo
from .validacao import permissoes_do_jogador

MIN_JOGADORES, MAX_JOGADORES, MAX_MAGOS = 2, 6, 4


class ErroRegra(Exception):
    def __init__(self, codigo: str, mensagem: str):
        super().__init__(mensagem)
        self.codigo, self.mensagem = codigo, mensagem


def _por_assento(est: dict) -> list[dict]:
    return sorted(est["jogadores"], key=lambda j: j["assento"])


def pode_iniciar(est: dict) -> Optional[str]:
    n = len(est["jogadores"])
    if est["estado"] != "lobby":
        return "A mesa já foi iniciada."
    if n < MIN_JOGADORES or n > MAX_JOGADORES:
        return f"A mesa precisa de {MIN_JOGADORES} a {MAX_JOGADORES} jogadores."
    for j in est["jogadores"]:
        d = [x for x in est.get("dados", []) if x["jogador_id"] == j["id"]]
        if sum(x["tipo"] == "d8" for x in d) != 3 or sum(x["tipo"] == "d6" for x in d) != 3:
            return f"{j['nome']} ainda não tem os dados (3d8 e 3d6)."
    return None


def iniciar(cont: Conteudo, est: dict) -> None:
    erro = pode_iniciar(est)
    if erro:
        raise ErroRegra("nao_pode_iniciar", erro)
    for i, j in enumerate(_por_assento(est)):  # normaliza assentos em 0..n-1
        j["assento"] = i
    est["posse"] = {f.id: {"jogador_id": None, "situacao": "aguardando"} for f in cont.fichas_mesa}
    primeira = cont.fichas_mesa[0].id
    est["posse"][primeira] = {"jogador_id": _por_assento(est)[0]["id"], "situacao": "em_mao"}
    est["estado"] = "esteira"


def fila_do_jogador(cont: Conteudo, est: dict, jid: int) -> list[str]:
    """Fichas (da esteira) na fila de um jogador, na ordem do livro.  A primeira é a que está na mão."""
    if est["estado"] == "esteira":
        ids = [fid for fid, p in est["posse"].items() if p["situacao"] == "em_mao" and p["jogador_id"] == jid]
        return sorted(ids, key=lambda f: cont.ficha(f).ordem)
    if est["estado"] == "exclusivas":
        return [fid for fid in ("equipamento", "magos") if est["posse"].get(fid, {}).get("jogador_id") == jid
                and est["posse"][fid]["situacao"] == "em_mao"]
    return []


def ficha_na_mao(cont: Conteudo, est: dict, jid: int) -> Optional[str]:
    fila = fila_do_jogador(cont, est, jid)
    return fila[0] if fila else None


def na_mao_de_todos(cont: Conteudo, est: dict) -> dict[int, str]:
    out = {}
    for j in est["jogadores"]:
        f = ficha_na_mao(cont, est, j["id"])
        if f:
            out[j["id"]] = f
    return out


def _confirmadas(est: dict, jid: int, ficha_id: str) -> set[int]:
    return {e.get("slot", 0) for e in est["escolhas"]
            if e["jogador_id"] == jid and e["ficha_id"] == ficha_id and e.get("confirmada")}


def slots_necessarios(cont: Conteudo, est: dict, jid: int, ficha_id: str) -> int:
    if ficha_id == "equipamento" and "repeat_equipment" in permissoes_do_jogador(cont, est, jid):
        # ficha única: o 2º pacote só existe se ainda sobrar opção que ninguém pegou
        pegas ={e["linha_roll"] for e in est["escolhas"] if e["ficha_id"] == ficha_id and e["jogador_id"] != jid}
        livres = [l for l in cont.ficha(ficha_id).linhas if l.roll not in pegas]
        # ... e cada jogador que ainda não escolheu o seu primeiro pacote precisa de uma opção
        sem_pacote = sum(1 for j in est["jogadores"] if j["id"] != jid
                         and not any(e["jogador_id"] == j["id"] and e["ficha_id"] == ficha_id for e in est["escolhas"]))
        return 2 if len(livres) - sem_pacote >= 2 else 1
    return 1


def _concluiu(cont: Conteudo, est: dict, jid: int, ficha_id: str) -> bool:
    return len(_confirmadas(est, jid, ficha_id)) >= slots_necessarios(cont, est, jid, ficha_id)


def atualizar_exclusivas(cont: Conteudo, est: dict) -> None:
    """Equipamento passa por todos em ordem de assento; depois Para Magos só pelos magos."""
    jogs = _por_assento(est)
    posse = est["posse"]
    proximo = next((j for j in jogs if not _concluiu(cont, est, j["id"], "equipamento")), None)
    posse["equipamento"] = ({"jogador_id": proximo["id"], "situacao": "em_mao"} if proximo
                            else {"jogador_id": None, "situacao": "fechada"})
    if proximo:
        posse["magos"] = {"jogador_id": None, "situacao": "aguardando"}
        return
    magos = [j for j in jogs if classe_do_jogador(cont, est, j["id"]) == "mago"]
    prox_mago = next((j for j in magos if not _concluiu(cont, est, j["id"], "magos")), None)
    posse["magos"] = ({"jogador_id": prox_mago["id"], "situacao": "em_mao"} if prox_mago
                      else {"jogador_id": None, "situacao": "fechada"})


def _tudo_confirmado(est: dict) -> bool:
    return all(e.get("confirmada") for e in est["escolhas"] if e["ficha_id"] != FICHA_CLASSE)


def verificar_transicoes(cont: Conteudo, est: dict) -> list[str]:
    """Passagens automáticas: esteira -> exclusivas.  Devolve eventos."""
    eventos: list[str] = []
    if est["estado"] == "esteira":
        todas = all(est["posse"].get(f.id, {}).get("situacao") == "fechada" for f in cont.fichas_mesa)
        if todas and _tudo_confirmado(est):
            est["estado"] = "exclusivas"
            atualizar_exclusivas(cont, est)
            eventos.append("As 6 fichas fecharam. Começa a fase de Equipamento e Para Magos.")
    elif est["estado"] == "exclusivas":
        atualizar_exclusivas(cont, est)
    return eventos


def _ocupa_a_mao(est: dict, jid: int) -> bool:
    """O jogador está segurando uma ficha (em uso ou já confirmada, esperando o vizinho ficar livre)?"""
    return any(p["jogador_id"] == jid and p["situacao"] in ("em_mao", "passando") for p in est["posse"].values())


def _avancar_esteira(cont: Conteudo, est: dict) -> list[str]:
    """Passa as fichas UMA A UMA: cada jogador segura no máximo uma ficha, e a ficha confirmada só anda
    quando o próximo assento está livre.  A última do assento final fecha; uma ficha nova só entra no assento 0 quando ele fica livre."""
    eventos: list[str] = []
    jogs = _por_assento(est)
    n = len(jogs)
    mexeu = True
    while mexeu:
        mexeu = False
        for seat in range(n - 1, -1, -1):  # de trás para frente: libera as vagas à frente primeiro
            jid = jogs[seat]["id"]
            for fid, p in est["posse"].items():
                if p["jogador_id"] != jid or p["situacao"] != "passando":
                    continue
                if seat + 1 >= n:
                    est["posse"][fid] = {"jogador_id": None, "situacao": "fechada"}
                    eventos.append(f"A ficha “{cont.ficha(fid).nome}” fechou.")
                    mexeu = True
                elif not _ocupa_a_mao(est, jogs[seat + 1]["id"]):
                    est["posse"][fid] = {"jogador_id": jogs[seat + 1]["id"], "situacao": "em_mao"}
                    mexeu = True
                break
        if n and not _ocupa_a_mao(est, jogs[0]["id"]):
            nova = next((f for f in cont.fichas_mesa if est["posse"].get(f.id, {}).get("situacao") == "aguardando"), None)
            if nova:
                est["posse"][nova.id] = {"jogador_id": jogs[0]["id"], "situacao": "em_mao"}
                mexeu = True
    return eventos


def passar_ficha(cont: Conteudo, est: dict, jid: int, ficha_id: str) -> list[str]:
    """Chamada após o OK de `jid` sobre `ficha_id` (que estava na sua mão)."""
    eventos: list[str] = []
    if est["estado"] == "esteira":
        est["posse"][ficha_id] = {"jogador_id": jid, "situacao": "passando"}
        eventos += _avancar_esteira(cont, est)
    eventos += verificar_transicoes(cont, est)
    return eventos


def pendencias_finalizar(cont: Conteudo, est: dict) -> list[str]:
    motivos: list[str] = []
    if est["estado"] != "exclusivas":
        return ["A mesa ainda não chegou à fase final."]
    if not _tudo_confirmado(est):
        motivos.append("Há escolhas reabertas esperando confirmação.")
    for fid in ("equipamento", "magos"):
        if est["posse"].get(fid, {}).get("situacao") != "fechada":
            motivos.append(f"“{cont.ficha(fid).nome}” ainda não fechou.")
    fichas = calcular_mesa(cont, est)
    for j in est["jogadores"]:
        p = fichas[j["id"]]["pendencias_classe"]
        if p["taticas"] or p["armas_extra"] or p["pericias"]:
            motivos.append(f"{j['nome']} ainda tem escolhas de nível a fazer.")
        if not fichas[j["id"]]["personagem_nomeado"]:
            motivos.append(f"{j['nome']} ainda não deu nome ao personagem.")
    return motivos


def finalizar(cont: Conteudo, est: dict) -> None:
    motivos = pendencias_finalizar(cont, est)
    if motivos:
        raise ErroRegra("nao_pode_finalizar", " ".join(motivos))
    est["estado"] = "finalizada"
