"""Todas as ações de uma mesa, validadas pelo motor.  Puras sobre o dict de estado."""
from __future__ import annotations

from typing import Any, Optional

from .calculo import CAMPOS_CORRIGIVEIS, FICHA_CLASSE, calcular_jogador, calcular_mesa
from .conteudo import Conteudo
from .efeitos import efeitos_cruzados
from .esteira import (ErroRegra, MAX_JOGADORES, atualizar_exclusivas, ficha_na_mao, finalizar as _finalizar,
                      iniciar as _iniciar, passar_ficha, slots_necessarios, verificar_transicoes)
from .estado import jogador_por_id, registrar
from .validacao import validar_escolha, validar_escolha_classe

MESTRE = {"papel": "mestre"}


def jogador_ator(jid: int) -> dict:
    return {"papel": "jogador", "jogador_id": jid}


def _mestre(ator: dict) -> None:
    if ator.get("papel") != "mestre":
        raise ErroRegra("so_mestre", "Só o mestre pode fazer isso.")


def _jogador(est: dict, ator: dict) -> dict:
    if ator.get("papel") != "jogador":
        raise ErroRegra("so_jogador", "Só um jogador pode fazer isso.")
    return jogador_por_id(est, ator["jogador_id"])


def _exige_estado(est: dict, *estados: str) -> None:
    if est["estado"] not in estados:
        fase = {"lobby": "Preparação", "esteira": "Criação", "exclusivas": "Equipamento", "finalizada": "Finalizada"}.get(est["estado"], est["estado"])
        raise ErroRegra("estado_invalido", f"Isso não pode ser feito agora: a mesa está na fase de {fase}.")


def _erros_para_regra(erros: list[dict[str, str]]) -> ErroRegra:
    msg = " ".join(e["mensagem"] for e in erros)
    r = ErroRegra(erros[0]["codigo"], msg)
    r.detalhes = erros  # type: ignore[attr-defined]
    return r


def _rotulo_efeito(e: dict) -> str:
    if e["type"] == "attr":
        return f"{e['value']:+d} {e['attr']}"
    return str(e.get("value", e["type"]))


# ------------------------------------------------------------------ lobby
def adicionar_jogador(est: dict, nome: str) -> dict:
    _exige_estado(est, "lobby")
    nome = (nome or "").strip()[:24]
    if not nome:
        raise ErroRegra("nome_invalido", "Digite um nome.")
    if len(est["jogadores"]) >= MAX_JOGADORES:
        raise ErroRegra("mesa_cheia", "A mesa está cheia: o limite é de 6 jogadores.")
    if any(j["nome"].lower() == nome.lower() for j in est["jogadores"]):
        raise ErroRegra("nome_repetido", "Já existe um jogador com esse nome.")
    livres = [a for a in range(MAX_JOGADORES) if all(x["assento"] != a for x in est["jogadores"])]
    j = {"id": est["_ids"]("jogadores"), "nome": nome, "assento": livres[0], "personagem": None, "conectado": False}
    est["jogadores"].append(j)
    registrar(est, "entrada", f"{nome} entrou na mesa", j["id"])
    return j


def _novos_dados(est: dict, jid: int, d8: list[int], d6: list[int], origem: str) -> None:
    est["dados"] = [d for d in est["dados"] if d["jogador_id"] != jid]
    for tipo, valores in (("d8", d8), ("d6", d6)):
        for v in valores:
            est["dados"].append({"id": est["_ids"]("dados"), "jogador_id": jid, "tipo": tipo, "valor": v, "origem": origem, "gasto_em": None})


def rolar_dados(est: dict, ator: dict) -> None:
    j = _jogador(est, ator)
    _exige_estado(est, "lobby")
    # rolar de novo é permitido na preparação; o histórico mostra a troca para o mestre
    de_novo = any(d["jogador_id"] == j["id"] for d in est["dados"])
    rng = est["_rng"]
    d8 = [rng.randint(1, 8) for _ in range(3)]
    d6 = [rng.randint(1, 6) for _ in range(3)]
    _novos_dados(est, j["id"], d8, d6, "digital")
    verbo = "rolou de novo" if de_novo else "rolou"
    registrar(est, "dados", f"{j['nome']} {verbo} 3d8: {', '.join(map(str, d8))} (digital)", j["id"])
    registrar(est, "dados", f"{j['nome']} {verbo} 3d6: {', '.join(map(str, d6))} (digital)", j["id"])


def informar_dados(est: dict, ator: dict, d8: Any, d6: Any) -> None:
    j = _jogador(est, ator)
    _exige_estado(est, "lobby")
    def ok(v: Any, mx: int) -> bool:
        return isinstance(v, list) and len(v) == 3 and all(isinstance(x, int) and not isinstance(x, bool) and 1 <= x <= mx for x in v)
    if not ok(d8, 8) or not ok(d6, 6):
        raise ErroRegra("dados_invalidos", "Informe 3 valores de d8 (1 a 8) e 3 de d6 (1 a 6).")
    antes = [d for d in est["dados"] if d["jogador_id"] == j["id"]]
    _novos_dados(est, j["id"], d8, d6, "fisica")
    if antes:  # edição: deixa claro no histórico o que mudou e de onde vinham os dados
        velhos = lambda t: ", ".join(str(d["valor"]) for d in antes if d["tipo"] == t)
        origem = "do app" if any(d["origem"] == "digital" for d in antes) else "anotados"
        registrar(est, "dados", f"{j['nome']} editou os dados ({origem}): 3d8 {velhos('d8')} → {', '.join(map(str, d8))}; "
                                f"3d6 {velhos('d6')} → {', '.join(map(str, d6))}", j["id"])
    else:
        registrar(est, "dados", f"{j['nome']} anotou 3d8: {', '.join(map(str, d8))} e 3d6: {', '.join(map(str, d6))} (dados físicos)", j["id"])


def definir_personagem(est: dict, ator: dict, nome: str) -> None:
    j = _jogador(est, ator)
    _exige_estado(est, "lobby", "esteira", "exclusivas")
    nome = (nome or "").strip()[:40]
    j["personagem"] = nome or None


def definir_assentos(est: dict, ator: dict, ordem: Any) -> None:
    _mestre(ator)
    _exige_estado(est, "lobby")
    ids = [j["id"] for j in est["jogadores"]]
    if not isinstance(ordem, list) or sorted(ordem) != sorted(ids):
        raise ErroRegra("assentos_invalidos", "A lista precisa conter todos os jogadores, uma vez cada.")
    for i, jid in enumerate(ordem):
        jogador_por_id(est, jid)["assento"] = i
    registrar(est, "assentos", "O mestre definiu os assentos: " + ", ".join(jogador_por_id(est, i)["nome"] for i in ordem))


def escolher_assento(est: dict, ator: dict, assento: Any, jogador_id: Any = None) -> None:
    """O jogador escolhe onde sentar (0 a 5, sentido horário). O mestre pode mover qualquer jogador (e troca se o lugar estiver ocupado)."""
    _exige_estado(est, "lobby")
    if ator.get("papel") == "mestre":
        if not isinstance(jogador_id, int) or isinstance(jogador_id, bool):
            raise ErroRegra("assento_invalido", "Escolha o jogador a mover.")
        j = jogador_por_id(est, jogador_id)
    else:
        j = _jogador(est, ator)
    if not isinstance(assento, int) or isinstance(assento, bool) or not 0 <= assento < MAX_JOGADORES:
        raise ErroRegra("assento_invalido", f"O assento deve ser de 0 a {MAX_JOGADORES - 1}.")
    if j["assento"] == assento:
        return
    ocupante = next((x for x in est["jogadores"] if x["assento"] == assento), None)
    if ocupante is not None:
        if ator.get("papel") != "mestre":
            raise ErroRegra("assento_ocupado", f"Esse lugar já é de {ocupante['nome']}.")
        ocupante["assento"] = j["assento"]  # o mestre troca os dois de lugar
    j["assento"] = assento
    registrar(est, "assentos", f"{j['nome']} sentou no lugar {assento + 1}", j["id"])


def iniciar(cont: Conteudo, est: dict, ator: dict) -> None:
    _mestre(ator)
    _iniciar(cont, est)
    registrar(est, "inicio", "O mestre iniciou a mesa. A ficha “%s” vai para %s." % (
        cont.fichas_mesa[0].nome, sorted(est["jogadores"], key=lambda j: j["assento"])[0]["nome"]))


# ------------------------------------------------------------------ escolhas
def _achar_escolha(est: dict, jid: int, ficha_id: str, slot: int) -> Optional[dict]:
    return next((e for e in est["escolhas"] if e["jogador_id"] == jid and e["ficha_id"] == ficha_id and e.get("slot", 0) == slot), None)


def _liberar_recursos(est: dict, esc: dict) -> None:
    for d in est["dados"]:
        if d.get("gasto_em") == esc["id"]:
            d["gasto_em"] = None
    for l in est["liberacoes"]:
        if l.get("escolha_id") == esc["id"]:
            l["usada"] = False
            l["escolha_id"] = None


def escolher(cont: Conteudo, est: dict, ator: dict, msg: dict) -> None:
    """Grava (ou troca) o rascunho da escolha de uma ficha.  O OK vem em `confirmar`."""
    j = _jogador(est, ator)
    _exige_estado(est, "esteira", "exclusivas")
    jid = j["id"]
    fid = msg.get("ficha_id")
    if not isinstance(fid, str) or not cont.tem_ficha(fid) or fid == FICHA_CLASSE:
        raise ErroRegra("ficha_invalida", "Ficha inexistente.")
    slot = msg.get("slot", 0)
    if slot not in (0, 1):
        raise ErroRegra("slot_invalido", "Você só tem direito a um pacote.")
    existente = _achar_escolha(est, jid, fid, slot)
    if existente and existente.get("confirmada"):
        raise ErroRegra("ja_confirmada", "Esta escolha já foi confirmada; peça ao mestre para reabri-la.")
    na_mao = ficha_na_mao(cont, est, jid) == fid
    if not na_mao and not (existente and existente.get("reaberta")):
        raise ErroRegra("sem_ficha", "Essa ficha não está com você agora.")
    sub = msg.get("subescolhas") or {}
    if not isinstance(sub, dict):
        raise ErroRegra("formato", "Não deu para salvar a escolha. Atualize a página e tente de novo.")
    cand = {
        "id": existente["id"] if existente else est["_ids"]("escolhas"),
        "jogador_id": jid, "ficha_id": fid, "linha_roll": msg.get("roll"), "variante_id": msg.get("variante_id"),
        "slot": slot, "dado_id": msg.get("dado_id"), "alvo_jogador_id": msg.get("alvo"), "subescolhas": sub,
        "confirmada": False, "reaberta": bool(existente and existente.get("reaberta")),
    }
    if existente:
        _liberar_recursos(est, existente)  # a validação vê o dado antigo livre
    erros = validar_escolha(cont, est, jid, cand, completa=False)
    if erros:
        if existente:  # devolve o dado ao rascunho antigo
            _prender_recursos(est, existente)
        raise _erros_para_regra(erros)
    if existente:
        existente.update(cand)
        cand = existente
    else:
        est["escolhas"].append(cand)
    _prender_recursos(est, cand)


def _prender_recursos(est: dict, esc: dict) -> None:
    if esc.get("dado_id") is not None:
        for d in est["dados"]:
            if d["id"] == esc["dado_id"]:
                d["gasto_em"] = esc["id"]
    else:
        for l in est["liberacoes"]:
            if (l["jogador_id"] == esc["jogador_id"] and l["ficha_id"] == esc["ficha_id"] and not l.get("usada")):
                l["usada"] = True
                l["escolha_id"] = esc["id"]
                break


def responder(est: dict, ator: dict, pergunta_id: int, texto: str) -> None:
    j = _jogador(est, ator)
    _exige_estado(est, "esteira", "exclusivas")
    p = next((p for p in est["perguntas"] if p["id"] == pergunta_id), None)
    if p is None:
        raise ErroRegra("pergunta_invalida", "Pergunta inexistente.")
    texto = (texto or "").strip()[:500]
    if not texto:
        raise ErroRegra("resposta_vazia", "Escreva a resposta.")
    r = next((r for r in est["respostas"] if r["pergunta_id"] == pergunta_id and r["jogador_id"] == j["id"]), None)
    if r:
        r["texto"] = texto
    else:
        est["respostas"].append({"id": est["_ids"]("respostas"), "pergunta_id": pergunta_id, "jogador_id": j["id"], "texto": texto})


def confirmar(cont: Conteudo, est: dict, ator: dict, ficha_id: str) -> None:
    j = _jogador(est, ator)
    _exige_estado(est, "esteira", "exclusivas")
    jid = j["id"]
    if not isinstance(ficha_id, str) or not cont.tem_ficha(ficha_id) or ficha_id == FICHA_CLASSE:
        raise ErroRegra("ficha_invalida", "Ficha inexistente.")
    ficha = cont.ficha(ficha_id)
    na_mao = ficha_na_mao(cont, est, jid) == ficha_id
    pendentes = [e for e in est["escolhas"] if e["jogador_id"] == jid and e["ficha_id"] == ficha_id and not e.get("confirmada")]
    reaberta = bool(pendentes) and all(e.get("reaberta") for e in pendentes)
    if not na_mao and not reaberta:
        raise ErroRegra("sem_ficha", "Essa ficha não está com você agora.")
    necessarios = slots_necessarios(cont, est, jid, ficha_id) if na_mao and not reaberta else 1
    slots_ok = {e.get("slot", 0) for e in est["escolhas"] if e["jogador_id"] == jid and e["ficha_id"] == ficha_id}
    faltam = [s for s in range(necessarios) if s not in slots_ok]
    if faltam and not reaberta:
        raise ErroRegra("sem_escolha", "Escolha uma opção antes de confirmar." if necessarios == 1 else "Faça as duas escolhas de equipamento antes de confirmar.")
    alvo = [e for e in est["escolhas"] if e["jogador_id"] == jid and e["ficha_id"] == ficha_id]
    if not alvo:
        raise ErroRegra("sem_escolha", "Escolha uma opção antes de confirmar.")
    todos_erros: list[dict[str, str]] = []
    for e in alvo:
        if not e.get("confirmada"):
            todos_erros += validar_escolha(cont, est, jid, e, completa=True)
    if todos_erros:
        raise _erros_para_regra(todos_erros)
    resumos = []
    for e in alvo:
        e["confirmada"] = True
        e["reaberta"] = False
        _prender_recursos(est, e)
        linha = ficha.linha(e["linha_roll"])
        txt = linha.title
        if ficha.compartilhada_com:
            from .calculo import alvo_cruzado
            a = alvo_cruzado(cont, est, e)
            cruz = ", ".join(_rotulo_efeito(x) for x in efeitos_cruzados(cont, e))
            if a:
                txt += f" (com {jogador_por_id(est, a)['nome']}" + (f", {cruz}" if cruz else "") + ")"
        resumos.append(txt)
    registrar(est, "escolha", f"{j['nome']}: " + " + ".join(resumos), jid)
    if na_mao and not reaberta:
        for ev in passar_ficha(cont, est, jid, ficha_id):
            registrar(est, "mesa", ev)
    else:
        for ev in verificar_transicoes(cont, est):
            registrar(est, "mesa", ev)
    if est["estado"] == "exclusivas":
        atualizar_exclusivas(cont, est)


def definir_classe(cont: Conteudo, est: dict, ator: dict, sub: Any) -> None:
    j = _jogador(est, ator)
    _exige_estado(est, "exclusivas")
    if not isinstance(sub, dict):
        raise ErroRegra("formato", "Não deu para salvar a escolha. Atualize a página e tente de novo.")
    f = calcular_jogador(cont, est, j)
    erros = validar_escolha_classe(cont, est, j["id"], sub, f["nivel"] or 1, f["classe"])
    if erros:
        raise _erros_para_regra(erros)
    esc = _achar_escolha(est, j["id"], FICHA_CLASSE, 0)
    dados = {"subescolhas": {k: sub.get(k, []) for k in ("taticas", "armas_extra", "pericias")}, "confirmada": True, "reaberta": False}
    if esc:
        esc.update(dados)
    else:
        est["escolhas"].append({"id": est["_ids"]("escolhas"), "jogador_id": j["id"], "ficha_id": FICHA_CLASSE, "linha_roll": 0,
                                "variante_id": "unica", "slot": 0, "dado_id": None, "alvo_jogador_id": None, **dados})
    registrar(est, "escolha", f"{j['nome']} fez as escolhas de nível", j["id"])


# ------------------------------------------------------------------ mestre
def criar_pergunta(cont: Conteudo, est: dict, ator: dict, ficha_id: str, texto: str) -> None:
    _mestre(ator)
    if not isinstance(ficha_id, str) or not cont.tem_ficha(ficha_id) or cont.ficha(ficha_id).exclusiva:
        raise ErroRegra("ficha_invalida", "Escolha uma das 6 fichas da mesa.")
    texto = (texto or "").strip()[:300]
    if not texto:
        raise ErroRegra("texto_vazio", "Escreva a pergunta.")
    est["perguntas"].append({"id": est["_ids"]("perguntas"), "ficha_id": ficha_id, "texto": texto, "do_livro": False})
    registrar(est, "pergunta", f"O mestre adicionou uma pergunta em “{cont.ficha(ficha_id).nome}”: {texto}")


def liberar_escolha(cont: Conteudo, est: dict, ator: dict, jogador_id: int, ficha_id: str) -> None:
    _mestre(ator)
    _exige_estado(est, "esteira", "exclusivas")
    j = jogador_por_id(est, jogador_id)
    if not cont.tem_ficha(ficha_id) or cont.ficha(ficha_id).dado == "nenhum":
        raise ErroRegra("ficha_invalida", "Esta ficha não usa dados.")
    est["liberacoes"].append({"id": est["_ids"]("liberacoes"), "jogador_id": jogador_id, "ficha_id": ficha_id, "tipo": "linha_livre",
                              "usada": False, "escolha_id": None})
    registrar(est, "mestre", f"O mestre liberou {j['nome']} para escolher livremente em “{cont.ficha(ficha_id).nome}”", jogador_id)


def reabrir(cont: Conteudo, est: dict, ator: dict, jogador_id: int, ficha_id: str) -> None:
    _mestre(ator)
    _exige_estado(est, "esteira", "exclusivas")
    j = jogador_por_id(est, jogador_id)
    alvo = [e for e in est["escolhas"] if e["jogador_id"] == jogador_id and e["ficha_id"] == ficha_id and e.get("confirmada")]
    if not alvo:
        raise ErroRegra("nada_a_reabrir", "Não há escolha confirmada nessa ficha.")
    for e in alvo:
        e["confirmada"] = False
        if ficha_id == FICHA_CLASSE:
            e["reaberta"] = False
            est["escolhas"].remove(e)
        else:
            e["reaberta"] = True
            _liberar_recursos(est, e)
    nome = cont.ficha(ficha_id).nome if cont.tem_ficha(ficha_id) and ficha_id != FICHA_CLASSE else "escolhas de nível"
    registrar(est, "mestre", f"O mestre reabriu {nome} de {j['nome']}", jogador_id)
    if est["estado"] == "exclusivas":
        atualizar_exclusivas(cont, est)


def corrigir(cont: Conteudo, est: dict, ator: dict, jogador_id: int, campo: str, valor: Any) -> None:
    _mestre(ator)
    _exige_estado(est, "esteira", "exclusivas", "finalizada")
    j = jogador_por_id(est, jogador_id)
    if campo not in CAMPOS_CORRIGIVEIS:
        raise ErroRegra("campo_invalido", f"Campo não corrigível: {campo}")
    est["correcoes"] = [c for c in est["correcoes"] if not (c["jogador_id"] == jogador_id and c["campo"] == campo)]
    if valor is None or valor == "":
        registrar(est, "mestre", f"O mestre removeu a correção de {campo} de {j['nome']}", jogador_id)
        return
    if campo in ("nome_personagem",):
        valor = str(valor).strip()[:40]
    elif campo == "classe":
        if valor not in cont.classes:
            raise ErroRegra("valor_invalido", "Classe inválida.")
    else:
        try:
            valor = int(valor)
        except (TypeError, ValueError):
            raise ErroRegra("valor_invalido", "Informe um número inteiro.")
    est["correcoes"].append({"id": est["_ids"]("correcoes"), "jogador_id": jogador_id, "campo": campo, "valor": valor, "autor": "mestre"})
    registrar(est, "mestre", f"O mestre corrigiu {campo} de {j['nome']} para {valor}", jogador_id)


def finalizar(cont: Conteudo, est: dict, ator: dict) -> None:
    _mestre(ator)
    _finalizar(cont, est)
    registrar(est, "fim", "O mestre finalizou a mesa. Os PDFs estão liberados.")


# ------------------------------------------------------------------ despacho
def executar(cont: Conteudo, est: dict, ator: dict, msg: dict) -> None:
    acao = msg.get("acao")
    if est["estado"] == "finalizada" and acao not in ("corrigir",):
        raise ErroRegra("finalizada", "A mesa já foi finalizada.")
    if acao == "rolar_dados":
        rolar_dados(est, ator)
    elif acao == "informar_dados":
        informar_dados(est, ator, msg.get("d8"), msg.get("d6"))
    elif acao == "definir_personagem":
        definir_personagem(est, ator, msg.get("nome", ""))
    elif acao == "escolher":
        escolher(cont, est, ator, msg)
    elif acao == "responder":
        responder(est, ator, msg.get("pergunta_id"), msg.get("texto", ""))
    elif acao == "confirmar":
        confirmar(cont, est, ator, msg.get("ficha_id"))
    elif acao == "definir_classe":
        definir_classe(cont, est, ator, msg.get("subescolhas"))
    elif acao == "escolher_assento":
        escolher_assento(est, ator, msg.get("assento"), msg.get("jogador_id"))
    elif acao == "definir_assentos":
        definir_assentos(est, ator, msg.get("jogadores"))
    elif acao == "iniciar":
        iniciar(cont, est, ator)
    elif acao == "criar_pergunta":
        criar_pergunta(cont, est, ator, msg.get("ficha_id"), msg.get("texto", ""))
    elif acao == "liberar_escolha":
        liberar_escolha(cont, est, ator, msg.get("jogador_id"), msg.get("ficha_id"))
    elif acao == "reabrir":
        reabrir(cont, est, ator, msg.get("jogador_id"), msg.get("ficha_id"))
    elif acao == "corrigir":
        corrigir(cont, est, ator, msg.get("jogador_id"), msg.get("campo"), msg.get("valor"))
    elif acao == "finalizar":
        finalizar(cont, est, ator)
    else:
        raise ErroRegra("acao_desconhecida", "Não deu para salvar a escolha. Atualize a página e tente de novo.")
