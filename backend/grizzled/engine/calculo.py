"""calcular_mesa(conteudo, estado) -> fichas.  Função pura, sem banco nem rede.

`estado` é um dict simples:
  jogadores  [{id, nome, assento, personagem}]
  escolhas   [{id, jogador_id, ficha_id, linha_roll, variante_id, slot, alvo_jogador_id,
               subescolhas, confirmada, dado_id}]
  correcoes  [{jogador_id, campo, valor}]
  perguntas  [{id, ficha_id, texto, do_livro}]   respostas [{pergunta_id, jogador_id, texto}]
"""
from __future__ import annotations

from typing import Any, Optional

from .conteudo import ATRIBUTOS, Conteudo
from .efeitos import classe_da_escolha, efeitos_cruzados, efeitos_da_escolha

FICHA_CLASSE = "classe"  # pseudo-ficha: escolhas de nível (táticas, perícias de ladino)

CAMPOS_TEXTO = {"nome_personagem", "classe"}
CAMPOS_ATRIBUTO = set(ATRIBUTOS)
CAMPOS_INICIAIS = CAMPOS_ATRIBUTO | {"xp", "nivel", "classe"}
CAMPOS_CORRIGIVEIS = CAMPOS_INICIAIS | CAMPOS_TEXTO | {
    "pv", "ca", "iniciativa", "sorte", "bba", "salv_veneno", "salv_sopro", "salv_polimorfia",
    "salv_magia", "salv_item_magico", "salv_controle_mente", "idiomas", "max_aliados",
    "ataque_corpo", "ataque_distancia",
}


def alvo_cruzado(cont: Conteudo, est: dict, escolha: dict) -> Optional[int]:
    """Id do jogador que recebe os cross_effects de uma escolha."""
    if not cont.tem_ficha(escolha["ficha_id"]):
        return None
    ficha = cont.ficha(escolha["ficha_id"])
    comp = ficha.compartilhada_com
    if comp is None:
        return None
    if comp == "qualquer_outro":
        return escolha.get("alvo_jogador_id")
    jogs = sorted(est["jogadores"], key=lambda j: j["assento"])
    ids = [j["id"] for j in jogs]
    if escolha["jogador_id"] not in ids or len(ids) < 2:
        return None
    i = ids.index(escolha["jogador_id"])
    return ids[(i + 1) % len(ids)] if comp == "esquerda" else ids[(i - 1) % len(ids)]


def classe_do_jogador(cont: Conteudo, est: dict, jogador_id: int) -> Optional[str]:
    for e in est["escolhas"]:
        if e["jogador_id"] == jogador_id and e.get("confirmada"):
            c = classe_da_escolha(cont, e)
            if c:
                return c
    return None


def _correcoes(est: dict, jogador_id: int) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for c in est.get("correcoes", []):
        if c["jogador_id"] == jogador_id:
            out[c["campo"]] = c["valor"]  # a última vence
    return out


def _nivel_por_xp(cont: Conteudo, classe: str, xp: int) -> int:
    nivel = 1
    for n in cont.classes[classe].niveis:
        if xp >= n.xp:
            nivel = n.nivel
    return nivel


def _fmt_dano(dado: str, mod: int) -> str:
    return f"1{dado}{mod:+d}" if mod else f"1{dado}"


def pendencias_de_classe(cont: Conteudo, classe: Optional[str], nivel: int, taticas_escolhidas: list[str]) -> dict[str, int]:
    """Quantas escolhas de nível cabem ao jogador (táticas, armas extras, perícias)."""
    if classe is None:
        return {"taticas": 0, "armas_extra": 0, "pericias": 0}
    taticas = sum(1 for n in cont.taticas_nivel if nivel >= n) if classe == "guerreiro" else 0
    pericias = sum(1 for n in cont.pericias_ladino_nivel if nivel >= n) if classe == "ladino" else 0
    extra = sum(1 for t in taticas_escolhidas if cont.taticas.get(t, {}).get("especializacao_extra"))
    return {"taticas": taticas, "armas_extra": extra, "pericias": pericias}


def _escolha_classe(est: dict, jogador_id: int) -> Optional[dict]:
    for e in est["escolhas"]:
        if e["jogador_id"] == jogador_id and e["ficha_id"] == FICHA_CLASSE and e.get("confirmada"):
            return e
    return None


def calcular_jogador(cont: Conteudo, est: dict, jogador: dict) -> dict[str, Any]:
    jid = jogador["id"]
    nomes = {j["id"]: j["nome"] for j in est["jogadores"]}
    classe = classe_do_jogador(cont, est, jid)
    ctx = {"classe": classe}
    corr = _correcoes(est, jid)

    efeitos: list[dict[str, Any]] = []
    ordem = {f.id: f.ordem for f in cont.fichas}
    proprias = [e for e in est["escolhas"] if e["jogador_id"] == jid and e.get("confirmada")]
    proprias.sort(key=lambda e: (ordem.get(e["ficha_id"], 99), e.get("slot", 0)))

    for e in proprias:
        if e["ficha_id"] == FICHA_CLASSE or not cont.tem_ficha(e["ficha_id"]):
            continue
        efeitos += efeitos_da_escolha(cont, e, ctx)
    # efeitos cruzados que miram este jogador
    for e in est["escolhas"]:
        if e["jogador_id"] == jid or not e.get("confirmada") or not cont.tem_ficha(e["ficha_id"]):
            continue
        if alvo_cruzado(cont, est, e) == jid:
            for ef in efeitos_cruzados(cont, e):
                ef = dict(ef)
                ef["de"] = nomes.get(e["jogador_id"], "?")
                efeitos.append(ef)

    # escolhas de nível (táticas, perícias)
    taticas: list[str] = [e["value"] for e in efeitos if e["type"] == "tactic"]
    ec = _escolha_classe(est, jid)
    pericias_nivel: list[str] = []
    armas_extra: list[str] = []
    sub_classe: dict[str, Any] = {}
    if ec:
        sub_classe = ec.get("subescolhas") or {}
        taticas += [t for t in sub_classe.get("taticas", []) if t in cont.taticas]
        armas_extra = [a for a in sub_classe.get("armas_extra", []) if a in cont.armas]
        pericias_nivel = [str(p).strip()[:120] for p in sub_classe.get("pericias", []) if str(p).strip()]

    # 2. atributos / xp
    attrs = {a: cont.atributo_base for a in ATRIBUTOS}
    for e in efeitos:
        if e["type"] == "attr":
            attrs[e["attr"]] += e["value"]
    xp = sum(e["value"] for e in efeitos if e["type"] == "xp")
    for k in ATRIBUTOS:
        if k in corr:
            attrs[k] = int(corr[k])
    if "xp" in corr:
        xp = int(corr["xp"])
    if "classe" in corr and corr["classe"] in cont.classes:
        classe = corr["classe"]
    avisos: list[str] = []
    for k, v in attrs.items():
        if v > cont.atributo_aviso_acima:
            avisos.append(f"{k} {v}: acima de {cont.atributo_aviso_acima}; o modificador fica em {cont.modificador(v):+d}.")

    mods = {k: cont.modificador(v) for k, v in attrs.items()}
    nivel = None
    d: dict[str, Any] = {}
    dano_extra = 0
    if classe:
        cl = cont.classes[classe]
        nivel = _nivel_por_xp(cont, classe, xp)
        if "nivel" in corr:
            nivel = max(1, min(len(cl.niveis), int(corr["nivel"])))
        tab = cl.niveis[nivel - 1]
        tat = {"ca": 0, "iniciativa": 0, "dano": 0, "salvamento": 0}
        for t in taticas:
            for k in tat:
                tat[k] += cont.taticas.get(t, {}).get(k, 0)
        itens_ca = sum(e.get("ca", 0) for e in efeitos if e["type"] == "item")
        # só se veste uma armadura e um escudo por vez: vale o melhor de cada
        arm = max((cont.armaduras[e["value"]]["ca"] for e in efeitos if e["type"] == "armor"), default=0)
        esc = max((cont.escudos[e["value"]]["ca"] for e in efeitos if e["type"] == "shield"), default=0)
        bonus_salv = sum(e["value"] for e in efeitos if e["type"] == "save_bonus") + tat["salvamento"]
        d["pv"] = max(1, (cl.dado_vida + mods["CON"]) * nivel)
        d["iniciativa"] = nivel + mods["DES"] + cl.iniciativa + tat["iniciativa"]
        d["ca"] = 10 + mods["DES"] + arm + esc + tat["ca"] + itens_ca
        d["sorte"] = cl.sorte + sum(e["value"] for e in efeitos if e["type"] == "luck" and not e.get("condition"))
        d["bba"] = tab.bba
        # No livro o salvamento é "rolar o valor ou mais": bônus REDUZEM o número-alvo.
        for chave, base in tab.salv.items():
            d[f"salv_{chave}"] = base - bonus_salv
        d["salv_controle_mente"] = d["salv_magia"] - mods["SAB"]
        d["idiomas"] = max(1, 1 + mods["INT"])
        d["max_aliados"] = max(0, 4 + mods["CAR"])
        d["ataque_corpo"] = d["bba"] + mods["FOR"]
        d["ataque_distancia"] = d["bba"] + mods["DES"]
        dano_extra = tat["dano"]
    for k, v in corr.items():
        if k in d and k not in CAMPOS_INICIAIS and k not in CAMPOS_TEXTO:
            d[k] = int(v)

    # armas
    spec_ids: list[str] = []
    if classe == "guerreiro":
        spec_ids = [e["arma"] for e in efeitos if e["type"] == "spec_weapon"] + armas_extra
    armas: list[dict[str, Any]] = []
    if classe:
        def linha_arma(aid: str, bonus: int, rotulo: str, favorita: bool) -> dict[str, Any]:
            a = cont.armas[aid]
            esp = aid in spec_ids
            corpo = a.tipo == "corpo"
            acertar = d["bba"] + (mods["FOR"] if corpo else mods["DES"]) + (1 if esp else 0) + bonus
            dano = (mods["FOR"] if corpo else 0) + (2 if esp else 0) + dano_extra + bonus
            return {"id": aid, "nome": rotulo, "tipo": a.tipo, "dado": a.dado, "acertar": acertar,
                    "dano": _fmt_dano(a.dado, dano), "especializada": esp, "duas_maos": a.duas_maos,
                    "favorita_sem_arma": favorita}
        for e in efeitos:
            if e["type"] == "weapon" and e["arma"] in cont.armas:
                b = e.get("bonus", 0)
                armas.append(linha_arma(e["arma"], b, cont.armas[e["arma"]].nome + (f" +{b}" if b else ""), False))
        ja = {w["id"] for w in armas}
        for aid in spec_ids:  # arma favorita que não veio no equipamento
            if aid in cont.armas and aid not in ja:
                armas.append(linha_arma(aid, 0, cont.armas[aid].nome + " (favorita)", True))
                ja.add(aid)

    # perícias
    pericias: dict[str, int] = {}
    ordem_p: list[str] = []

    def add_p(nome: str, delta: int = 0) -> None:
        chave = nome.strip()
        existente = next((k for k in ordem_p if k.lower() == chave.lower()), None)
        if existente is None:
            ordem_p.append(chave)
            pericias[chave] = delta
        else:
            pericias[existente] += delta

    for e in efeitos:
        if e["type"] == "skill":
            add_p(e["value"])
        elif e["type"] == "skill_mod":
            add_p(e["skill"], e["value"])
    for p in pericias_nivel:
        add_p(p, 2 if any(k.lower() == p.lower() for k in ordem_p) else 0)

    equip: list[str] = []
    itens_magicos: list[str] = []
    itens: list[str] = []
    pacotes: list[str] = []
    for e in efeitos:
        if e["type"] == "equipment_package":
            pacotes.append(e["nome"])
            equip += list(e.get("gear", []))
        elif e["type"] == "item":
            (itens_magicos if e.get("magic") else itens).append(e["value"])
    armadura_nome = max((cont.armaduras[e["value"]] for e in efeitos if e["type"] == "armor"), key=lambda a: a["ca"], default={}).get("nome")
    escudo_nome = max((cont.escudos[e["value"]] for e in efeitos if e["type"] == "shield"), key=lambda a: a["ca"], default={}).get("nome")
    if escudo_nome:
        equip.insert(0, escudo_nome)
    if armadura_nome:
        equip.insert(0, armadura_nome)

    magias = None
    for e in efeitos:
        if e["type"] == "spells":
            magias = {"guia": e["guia"], "truques": e["cantrips"], "feiticos": e["spells"], "rituais": e["rituals"]}
    aliados = [{"nome": e.get("nome", "Aliado"), "quantidade": e["count"], "stats": e.get("stats", "")}
               for e in efeitos if e["type"] == "allies"]
    notas = [e["value"] for e in efeitos if e["type"] == "note"]
    notas += [f"+{e['value']} ponto(s) de sorte {e['condition']}" for e in efeitos if e["type"] == "luck" and e.get("condition")]
    permissoes = sorted({e["value"] for e in efeitos if e["type"] == "permission"})

    # história: as 6 seções, na ordem do livro
    historia: list[dict[str, Any]] = []
    for f in cont.fichas_mesa:
        esc = next((e for e in proprias if e["ficha_id"] == f.id), None)
        if not esc:
            continue
        linha = f.linha(esc["linha_roll"])
        alvo = None
        if f.compartilhada_com:
            a = alvo_cruzado(cont, est, esc)
            alvo = nomes.get(a) if a else None
        resp = []
        for p in est.get("perguntas", []):
            if p["ficha_id"] != f.id:
                continue
            r = next((r for r in est.get("respostas", []) if r["pergunta_id"] == p["id"] and r["jogador_id"] == jid), None)
            resp.append({"pergunta": p["texto"], "resposta": r["texto"] if r else None})
        historia.append({"ficha_id": f.id, "ficha": f.nome, "titulo": linha.title if linha else "?",
                         "texto": linha.text if linha else "", "com": alvo, "perguntas": resp})

    habilidades = list(cont.classes[classe].habilidades) if classe else []
    if classe == "guerreiro" and spec_ids:
        habilidades.append("Arma de especialização: " + ", ".join(cont.armas[a].nome for a in spec_ids if a in cont.armas))

    pend_total = pendencias_de_classe(cont, classe, nivel or 1, taticas)
    pend = {"taticas": max(0, pend_total["taticas"] - len(sub_classe.get("taticas", []))),
            "armas_extra": max(0, pend_total["armas_extra"] - len(sub_classe.get("armas_extra", []))),
            "pericias": max(0, pend_total["pericias"] - len(sub_classe.get("pericias", [])))}
    pend["necessarias"] = pend_total

    return {
        "jogador_id": jid, "jogador": jogador["nome"], "assento": jogador["assento"],
        # nome do jogador e nome do personagem são coisas diferentes: sem nome, a ficha diz isso (nunca usa o do jogador)
        "nome_personagem": corr.get("nome_personagem") or jogador.get("personagem") or f"Personagem de {jogador['nome']}",
        "personagem_nomeado": bool(corr.get("nome_personagem") or jogador.get("personagem")),
        "classe": classe, "classe_nome": cont.classes[classe].nome if classe else None,
        "nivel": nivel, "xp": xp,
        "atributos": {k: {"valor": attrs[k], "mod": mods[k]} for k in ATRIBUTOS},
        **d,
        "armas": armas,
        "pericias": [f"{n} ({pericias[n]:+d})" if pericias[n] else n for n in ordem_p],
        "habilidades_classe": habilidades,
        "taticas": [{"nome": t, "descricao": cont.taticas.get(t, {}).get("descricao", "")} for t in taticas],
        "equipamento": equip, "pacotes_equipamento": pacotes, "itens": itens, "itens_magicos": itens_magicos,
        "magias": magias, "aliados": aliados, "notas": notas, "permissoes": permissoes,
        "historia": historia, "avisos": avisos, "pendencias_classe": pend,
        "correcoes": corr,
        "dados": {t: [d["valor"] for d in est.get("dados", []) if d["jogador_id"] == jid and d["tipo"] == t] for t in ("d6", "d8")},
    }


def calcular_mesa(cont: Conteudo, est: dict) -> dict[int, dict[str, Any]]:
    """Recalcula as fichas de todos os jogadores. Chamada a cada mudança."""
    return {j["id"]: calcular_jogador(cont, est, j) for j in est["jogadores"]}
