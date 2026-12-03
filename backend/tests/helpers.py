"""Ajudantes de teste: uma mesa em memória sem banco nem rede."""
from __future__ import annotations

import random
from typing import Any, Optional

from grizzled.engine import acoes
from grizzled.engine.auto import subescolhas_validas
from grizzled.engine.calculo import calcular_mesa, classe_do_jogador
from grizzled.engine.conteudo import carregar_conteudo
from grizzled.engine.esteira import ErroRegra, ficha_na_mao
from grizzled.engine.estado import gerador_ids, novo_estado

CONT = carregar_conteudo()
MESTRE = acoes.MESTRE


class MesaTeste:
    def __init__(self, nomes: list[str], seed: int = 1):
        self.cont = CONT
        self.rng = random.Random(seed)
        self.est = novo_estado(CONT, ids=gerador_ids(), rng=self.rng)
        self.ids: dict[str, int] = {}
        for n in nomes:
            self.ids[n] = acoes.adicionar_jogador(self.est, n)["id"]

    def ator(self, nome: str) -> dict:
        return acoes.jogador_ator(self.ids[nome])

    def exec(self, nome: Optional[str], **msg: Any) -> None:
        acoes.executar(self.cont, self.est, MESTRE if nome is None else self.ator(nome), msg)

    def nomear(self, nome: str, personagem: str) -> None:
        acoes.executar(self.cont, self.est, self.ator(nome), {"acao": "definir_personagem", "nome": personagem})

    def dados(self, nome: str, d8: list[int], d6: list[int]) -> None:
        self.exec(nome, acao="informar_dados", d8=d8, d6=d6)

    def dados_aleatorios(self) -> None:
        for n in self.ids:
            self.exec(n, acao="rolar_dados")

    def iniciar(self) -> None:
        self.exec(None, acao="iniciar")

    def na_mao(self, nome: str) -> Optional[str]:
        return ficha_na_mao(self.cont, self.est, self.ids[nome])

    def dado_livre(self, nome: str, tipo: str, valor: int) -> Optional[int]:
        for d in self.est["dados"]:
            if d["jogador_id"] == self.ids[nome] and d["tipo"] == tipo and d["valor"] == valor and d["gasto_em"] is None:
                return d["id"]
        return None

    def classe(self, nome: str) -> Optional[str]:
        return classe_do_jogador(self.cont, self.est, self.ids[nome])

    def escolher(self, nome: str, ficha: str, roll: int, variante: Optional[str] = None, alvo: Optional[str] = None,
                 sub: Optional[dict] = None, slot: int = 0, livre: bool = False) -> None:
        f = self.cont.ficha(ficha)
        linha = f.linha(roll)
        v = next((v for v in linha.variants if v.id == variante), linha.variants[0]) if variante else linha.variants[0]
        dado = None if (f.dado == "nenhum" or livre) else self.dado_livre(nome, f.dado, roll)
        completo = subescolhas_validas(self.cont, v.effects, self.classe(nome), self.rng)
        completo.update(sub or {})
        self.exec(nome, acao="escolher", ficha_id=ficha, roll=roll, variante_id=v.id, dado_id=dado,
                  alvo=self.ids[alvo] if alvo else None, subescolhas=completo, slot=slot)

    def responder_perguntas(self, nome: str, ficha: str) -> None:
        for p in self.est["perguntas"]:
            if p["ficha_id"] == ficha:
                self.exec(nome, acao="responder", pergunta_id=p["id"], texto="Resposta de teste")

    def jogar(self, nome: str, ficha: str, roll: int, variante: Optional[str] = None, alvo: Optional[str] = None,
              sub: Optional[dict] = None, slot: int = 0, livre: bool = False) -> None:
        """escolher + responder + OK, tudo de uma vez."""
        self.escolher(nome, ficha, roll, variante, alvo, sub, slot, livre)
        self.responder_perguntas(nome, ficha)
        self.exec(nome, acao="confirmar", ficha_id=ficha)

    def fichas(self) -> dict[str, dict]:
        r = calcular_mesa(self.cont, self.est)
        return {n: r[i] for n, i in self.ids.items()}

    def rodada_automatica(self, rng: Optional[random.Random] = None) -> None:
        """Joga a esteira inteira escolhendo, para cada jogador, qualquer linha válida com um dado livre."""
        rng = rng or self.rng
        guarda = 0
        while self.est["estado"] == "esteira" and guarda < 500:
            guarda += 1
            moveu = False
            for n in self.ids:
                f = self.na_mao(n)
                if not f:
                    continue
                ficha = self.cont.ficha(f)
                livres = [d for d in self.est["dados"] if d["jogador_id"] == self.ids[n] and d["tipo"] == ficha.dado and d["gasto_em"] is None]
                rng.shuffle(livres)
                feito = False
                for d in livres:
                    linha = ficha.linha(d["valor"])
                    for v in rng.sample(linha.variants, len(linha.variants)):
                        alvo = None
                        if ficha.compartilhada_com == "qualquer_outro":
                            alvo = rng.choice([x for x in self.ids if x != n])
                        try:
                            self.jogar(n, f, d["valor"], v.id, alvo)
                            feito = True
                            break
                        except ErroRegra:
                            continue
                    if feito:
                        break
                if not feito:
                    self.exec(None, acao="liberar_escolha", jogador_id=self.ids[n], ficha_id=f)
                    linha = ficha.linhas[rng.randrange(len(ficha.linhas))]
                    for v in linha.variants:
                        try:
                            alvo = rng.choice([x for x in self.ids if x != n]) if ficha.compartilhada_com == "qualquer_outro" else None
                            self.jogar(n, f, linha.roll, v.id, alvo, livre=True)
                            feito = True
                            break
                        except ErroRegra:
                            continue
                moveu = moveu or feito
            if not moveu:
                raise AssertionError("esteira travou")

    def fase_exclusivas_automatica(self, rng: Optional[random.Random] = None) -> None:
        rng = rng or self.rng
        guarda = 0
        while self.est["estado"] == "exclusivas" and guarda < 100:
            guarda += 1
            moveu = False
            for n in self.ids:
                f = self.na_mao(n)
                if not f:
                    continue
                ficha = self.cont.ficha(f)
                necessarios = 2 if "repeat_equipment" in self.fichas()[n]["permissoes"] and f == "equipamento" else 1
                for slot in range(necessarios):
                    for l in rng.sample(ficha.linhas, len(ficha.linhas)):
                        try:
                            self.escolher(n, f, l.roll, slot=slot)
                            break
                        except ErroRegra:
                            continue
                self.exec(n, acao="confirmar", ficha_id=f)
                moveu = True
            if not moveu:
                break
        # escolhas de nível
        for n in self.ids:
            p = self.fichas()[n]["pendencias_classe"]
            if p["taticas"] or p["armas_extra"] or p["pericias"]:
                taticas = [t for t in ("Grande Golpe", "Ligeiro", "Resiliência", "Lutador Defensivo")][:p["taticas"]]
                self.exec(n, acao="definir_classe", subescolhas={"taticas": taticas, "armas_extra": ["espada_longa"] * p["armas_extra"],
                                                                  "pericias": ["Escalada"] * p["pericias"]})
        # último passo: dar nome ao personagem (diferente do nome do jogador)
        for n in self.ids:
            if not self.fichas()[n]["personagem_nomeado"]:
                self.nomear(n, f"Herói de {n}")
