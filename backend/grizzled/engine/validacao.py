"""Validações de uma escolha antes do OK (spec: "Validações antes do OK")."""
from __future__ import annotations

from typing import Any, Optional

from .calculo import FICHA_CLASSE, alvo_cruzado, classe_do_jogador, pendencias_de_classe
from .conteudo import Conteudo
from .efeitos import classe_da_escolha, efeitos_da_escolha, resolver

LIMITE_MAGOS = 4


def permissoes_do_jogador(cont: Conteudo, est: dict, jid: int) -> set[str]:
    out: set[str] = set()
    for e in est["escolhas"]:
        if e["jogador_id"] == jid and e.get("confirmada") and cont.tem_ficha(e["ficha_id"]) and e["ficha_id"] != FICHA_CLASSE:
            out |= {x["value"] for x in efeitos_da_escolha(cont, e, {"classe": None}) if x["type"] == "permission"}
    return out


def magos_na_mesa(cont: Conteudo, est: dict, excluindo: Optional[int] = None) -> int:
    n = 0
    for j in est["jogadores"]:
        if j["id"] != excluindo and classe_do_jogador(cont, est, j["id"]) == "mago":
            n += 1
    return n


def variante_bloqueada(cont: Conteudo, est: dict, jid: int, ficha_id: str, linha_roll: int, variante_id: str) -> Optional[str]:
    """Motivo pelo qual a variante não pode ser escolhida agora, ou None (5º mago)."""
    esc = {"ficha_id": ficha_id, "linha_roll": linha_roll, "variante_id": variante_id}
    if classe_da_escolha(cont, esc) == "mago" and ficha_id == "primeira_aventura":
        if magos_na_mesa(cont, est, excluindo=jid) >= LIMITE_MAGOS:
            return f"A mesa já tem {LIMITE_MAGOS} magos."
    return None


def _e(codigo: str, msg: str) -> dict[str, str]:
    return {"codigo": codigo, "mensagem": msg}


def _slots_necessarios(cont: Conteudo, est: dict, jid: int, ficha_id: str) -> int:
    from .esteira import slots_necessarios  # import tardio: esteira importa este módulo
    return slots_necessarios(cont, est, jid, ficha_id)


def validar_escolha(cont: Conteudo, est: dict, jid: int, esc: dict[str, Any], completa: bool) -> list[dict[str, str]]:
    erros: list[dict[str, str]] = []
    if not cont.tem_ficha(esc["ficha_id"]) or esc["ficha_id"] == FICHA_CLASSE:
        return [_e("ficha_invalida", "Ficha inexistente.")]
    ficha = cont.ficha(esc["ficha_id"])
    linha = ficha.linha(esc["linha_roll"])
    if linha is None:
        return [_e("linha_invalida", "Essa opção não existe mais. Atualize a página.")]
    variante = next((v for v in linha.variants if v.id == esc["variante_id"]), None)
    if variante is None:
        return [_e("variante_invalida", "Essa opção não existe mais. Atualize a página.")]
    slot = esc.get("slot", 0)
    classe = classe_do_jogador(cont, est, jid)
    if ficha.apenas_magos and classe != "mago":
        erros.append(_e("so_magos", "Esta ficha é só para magos."))
    perms = permissoes_do_jogador(cont, est, jid)
    if slot != 0 and not (ficha.id == "equipamento" and slot == 1 and "repeat_equipment" in perms):
        erros.append(_e("slot_invalido", "Você não tem direito a uma segunda escolha."))
    elif slot == 1 and _slots_necessarios(cont, est, jid, ficha.id) < 2:
        erros.append(_e("slot_invalido", "Não sobram pacotes suficientes para uma segunda escolha."))

    # dado
    if ficha.dado != "nenhum":
        dado_id = esc.get("dado_id")
        if dado_id is None:
            lib = [l for l in est.get("liberacoes", []) if l["jogador_id"] == jid and l["ficha_id"] == ficha.id
                   and (not l.get("usada") or l.get("escolha_id") == esc.get("id"))]
            if not lib:
                erros.append(_e("sem_dado", "Você não tem dado com esse valor. Escolha outra opção ou peça ao mestre para liberar uma escolha livre."))
        else:
            d = next((d for d in est.get("dados", []) if d["id"] == dado_id and d["jogador_id"] == jid), None)
            if d is None:
                erros.append(_e("dado_invalido", "Esse dado não é seu."))
            else:
                if d["tipo"] != ficha.dado:
                    erros.append(_e("dado_tipo", f"Esta ficha usa {ficha.dado}."))
                if d.get("gasto_em") not in (None, esc.get("id")):
                    erros.append(_e("dado_gasto", "Você já usou esse dado em outra ficha."))
                if d["valor"] != linha.roll:
                    erros.append(_e("dado_valor", f"O dado marca {d['valor']}, mas essa é a opção {linha.roll}."))

    # exclusividade
    if ficha.exclusiva:
        # ficha única compartilhada: cada opção só pode ser pega uma vez (inclusive o 2º pacote de quem tem direito a dois)
        for o in est["escolhas"]:
            if o["ficha_id"] == ficha.id and o["linha_roll"] == linha.roll and o["id"] != esc.get("id"):
                erros.append(_e("ja_pega", "Outro jogador já pegou essa opção. Escolha outra."))
                break

    motivo = variante_bloqueada(cont, est, jid, ficha.id, linha.roll, variante.id)
    if motivo:
        erros.append(_e("limite_magos", motivo))

    if ficha.compartilhada_com == "qualquer_outro":
        alvo = esc.get("alvo_jogador_id")
        if alvo is None:
            if completa:
                erros.append(_e("alvo", "Escolha o jogador da Rivalidade Amigável."))
        elif alvo == jid or not any(j["id"] == alvo for j in est["jogadores"]):
            erros.append(_e("alvo", "O alvo deve ser outro jogador da mesa."))

    if completa:
        sub_erros: list[dict[str, str]] = []
        resolver(cont, variante.effects, esc.get("subescolhas") or {}, {"classe": classe}, sub_erros)
        for se in sub_erros:
            erros.append({"codigo": "subescolha", "mensagem": se["mensagem"], "id": se["id"]})
        for p in est.get("perguntas", []):
            if p["ficha_id"] == ficha.id and not any(
                r["pergunta_id"] == p["id"] and r["jogador_id"] == jid and r["texto"].strip() for r in est.get("respostas", [])
            ):
                erros.append({"codigo": "pergunta", "mensagem": f"Responda: {p['texto']}", "pergunta_id": p["id"]})
    return erros


def _qtd(n: int, um: str, varios: str) -> str:
    return f"{n} {um if n == 1 else varios}"


def validar_escolha_classe(cont: Conteudo, est: dict, jid: int, sub: dict[str, Any], nivel: int, classe: Optional[str]) -> list[dict[str, str]]:
    """Escolhas de nível (táticas do guerreiro, perícias do ladino)."""
    erros: list[dict[str, str]] = []
    if classe is None:
        return [_e("sem_classe", "Você ainda não tem classe.")]
    # táticas de criação vêm da Primeira Aventura; contam como já escolhidas
    base: list[str] = []
    for e in est["escolhas"]:
        if e["jogador_id"] == jid and e.get("confirmada") and e["ficha_id"] != FICHA_CLASSE and cont.tem_ficha(e["ficha_id"]):
            base += [x["value"] for x in efeitos_da_escolha(cont, e, {"classe": classe}) if x["type"] == "tactic"]
    taticas = sub.get("taticas", [])
    armas = sub.get("armas_extra", [])
    pericias = sub.get("pericias", [])
    if not (isinstance(taticas, list) and isinstance(armas, list) and isinstance(pericias, list)):
        return [_e("formato", "Não deu para salvar a escolha. Atualize a página e tente de novo.")]
    need = pendencias_de_classe(cont, classe, nivel, base + [t for t in taticas if isinstance(t, str)])
    if len(taticas) != need["taticas"] or any(t not in cont.taticas for t in taticas):
        erros.append(_e("taticas", f"Escolha {_qtd(need['taticas'], 'tática', 'táticas')}."))
    if len(armas) != need["armas_extra"] or any(a not in cont.armas for a in armas):
        erros.append(_e("armas_extra", f"Escolha {_qtd(need['armas_extra'], 'arma', 'armas')} de especialização extra."))
    if len(pericias) != need["pericias"] or any(not str(p).strip() for p in pericias):
        erros.append(_e("pericias", f"Informe {_qtd(need['pericias'], 'perícia', 'perícias')} (nova ou uma que já tem, melhorada em +2)."))
    return erros


def avisos_mesa(cont: Conteudo, est: dict, na_mao: dict[int, str]) -> list[str]:
    """Avisos para o mestre: jogador sem nenhum dado livre que leve a uma opção válida (5º mago)."""
    avisos: list[str] = []
    nomes = {j["id"]: j["nome"] for j in est["jogadores"]}
    for jid, fid in na_mao.items():
        ficha = cont.ficha(fid)
        if ficha.dado == "nenhum":
            continue
        if any(l["jogador_id"] == jid and l["ficha_id"] == fid and not l.get("usada") for l in est.get("liberacoes", [])):
            continue
        livres = [d for d in est.get("dados", []) if d["jogador_id"] == jid and d["tipo"] == ficha.dado and d.get("gasto_em") is None]
        possivel = False
        for d in livres:
            l = ficha.linha(d["valor"])
            if l and any(variante_bloqueada(cont, est, jid, fid, l.roll, v.id) is None for v in l.variants):
                possivel = True
        if livres and not possivel:
            avisos.append(f"{nomes.get(jid, '?')} não tem dado livre que leve a uma opção válida em “{ficha.nome}”: conceda uma escolha livre.")
    return avisos
