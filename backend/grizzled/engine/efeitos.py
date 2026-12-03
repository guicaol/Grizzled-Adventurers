"""Interpretação dos efeitos: transforma efeitos + subescolhas em efeitos concretos."""
from __future__ import annotations

from typing import Any, Optional

from .conteudo import Conteudo, Efeito


def _plano(e: Efeito) -> dict[str, Any]:
    d = {"type": e.type}
    d.update(e.model_extra or {})
    return d


def rotulo_opcao(e: Efeito) -> str:
    """Texto curto para mostrar uma opção de `choose` na interface."""
    if e.type == "group":
        return e.get("label", "Pacote")
    if e.type in ("free_text", "choose_weapon", "choose_armor", "choose_spell"):
        return e.get("label", e.type)
    if e.type == "attr":
        return f"{e['value']:+d} {e['attr']}"
    if e.type == "skill_mod":
        return f"{e['value']:+d} em {e.get('skill', 'uma perícia')}"
    if e.type == "skill":
        return f"Perícia: {e['value']}"
    return str(e.get("value") or e.get("nome") or e.type)


def resolver(
    cont: Conteudo,
    efeitos: list[Efeito],
    sub: Optional[dict[str, Any]],
    ctx: Optional[dict[str, Any]] = None,
    erros: Optional[list[dict[str, str]]] = None,
) -> list[dict[str, Any]]:
    """Devolve os efeitos concretos.  `erros` acumula subescolhas faltando ou inválidas."""
    sub = sub or {}
    ctx = ctx or {}
    erros = erros if erros is not None else []
    saida: list[dict[str, Any]] = []

    def erro(e: Efeito, msg: str) -> None:
        erros.append({"id": e.id or "", "mensagem": msg})

    for e in efeitos:
        t = e.type
        if t == "choose":
            sel = sub.get(e.id)
            n = e["count"]
            opcoes = e["options"]
            ok = (
                isinstance(sel, list)
                and len(sel) == n
                and len(set(sel)) == n
                and all(isinstance(i, int) and not isinstance(i, bool) and 0 <= i < len(opcoes) for i in sel)
            )
            if not ok:
                erro(e, f"Escolha {n} opção(ões): {e.get('label', '')}".strip())
                continue
            saida += resolver(cont, [opcoes[i] for i in sel], sub, ctx, erros)
        elif t == "group":
            saida += resolver(cont, e["effects"], sub, ctx, erros)
        elif t == "free_text":
            txt = sub.get(e.id)
            if not isinstance(txt, str) or not txt.strip():
                erro(e, f"Preencha: {e.get('label', '')}")
                continue
            txt = txt.strip()[:200]
            como = e.get("as", "note")
            if como == "skill":
                saida.append({"type": "skill", "value": txt})
            elif como == "skill_mod":
                saida.append({"type": "skill_mod", "skill": txt, "value": e.get("value", 0)})
            elif como == "item":
                saida.append({"type": "item", "value": txt})
            else:
                saida.append({"type": "note", "value": f"{e.get('label', '')}: {txt}"})
        elif t == "choose_spell":
            nome = sub.get(e.id)
            if not isinstance(nome, str) or nome not in cont.lista_magias(e["kind"]):
                erro(e, f"Escolha na lista: {e.get('label', '')}")
                continue
            saida.append({"type": "note", "value": f"{e.get('label', '')}: {nome}"})
        elif t == "choose_weapon":
            sel = sub.get(e.id)
            mn, mx, filtro = e.get("min", 1), e.get("max", 1), e.get("filtro", "todas")
            ok = (
                isinstance(sel, list)
                and mn <= len(sel) <= mx
                and len(set(sel)) == len(sel)
                and all(isinstance(a, str) and a in cont.armas and (filtro == "todas" or cont.armas[a].tipo == filtro) for a in sel)
            )
            if not ok:
                erro(e, f"Escolha a arma: {e.get('label', '')}")
                continue
            for a in sel:
                if e.get("especializacao"):
                    saida.append({"type": "spec_weapon", "arma": a})
                else:
                    saida.append({"type": "weapon", "arma": a, "bonus": e.get("bonus", 0)})
        elif t == "choose_armor":
            sel = sub.get(e.id)
            if not isinstance(sel, dict) or "armadura" not in sel or "escudo" not in sel:
                erro(e, "Escolha a armadura e o escudo (ou nenhum)")
                continue
            arm, esc = sel.get("armadura"), sel.get("escudo")
            limite = cont.armaduras[e["limite"]]["rank"] if e["limite"] in cont.armaduras else 0
            classe = ctx.get("classe")
            max_classe = cont.classes[classe].armadura_max if classe in cont.classes else 0
            if arm is not None:
                if arm not in cont.armaduras:
                    erro(e, "Armadura inválida")
                    continue
                rank = cont.armaduras[arm]["rank"]
                if rank > limite:
                    erro(e, "Esta opção não permite uma armadura tão pesada")
                    continue
                if rank > max_classe:
                    erro(e, "Sua classe não pode usar esta armadura")
                    continue
                saida.append({"type": "armor", "value": arm})
            if esc is not None:
                if not e.get("escudo") or esc not in cont.escudos:
                    erro(e, "Esta opção não inclui escudo")
                    continue
                saida.append({"type": "shield", "value": esc})
        else:
            saida.append(_plano(e))
    return saida


def efeitos_da_escolha(cont: Conteudo, escolha: dict[str, Any], ctx: Optional[dict[str, Any]] = None,
                       erros: Optional[list[dict[str, str]]] = None) -> list[dict[str, Any]]:
    """Efeitos próprios de uma escolha (variante escolhida, com subescolhas)."""
    if not cont.tem_ficha(escolha["ficha_id"]):
        return []
    ficha = cont.ficha(escolha["ficha_id"])
    linha = ficha.linha(escolha["linha_roll"])
    if linha is None:
        return []
    variante = next((v for v in linha.variants if v.id == escolha["variante_id"]), None)
    if variante is None:
        return []
    return resolver(cont, variante.effects, escolha.get("subescolhas") or {}, ctx, erros)


def efeitos_cruzados(cont: Conteudo, escolha: dict[str, Any]) -> list[dict[str, Any]]:
    ficha = cont.ficha(escolha["ficha_id"])
    linha = ficha.linha(escolha["linha_roll"])
    return resolver(cont, linha.cross_effects, {}) if linha else []


def classe_da_escolha(cont: Conteudo, escolha: dict[str, Any]) -> Optional[str]:
    if not cont.tem_ficha(escolha["ficha_id"]):
        return None
    linha = cont.ficha(escolha["ficha_id"]).linha(escolha["linha_roll"])
    if not linha:
        return None
    v = next((v for v in linha.variants if v.id == escolha["variante_id"]), None)
    if not v:
        return None
    for e in v.effects:
        if e.type == "class":
            return e["value"]
    return None
