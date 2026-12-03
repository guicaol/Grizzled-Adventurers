"""Camada de serviço: abre a mesa no banco, aplica a ação no motor, grava e devolve o estado."""
from __future__ import annotations

import secrets
import threading
from datetime import timedelta
from pathlib import Path
from typing import Any, Optional

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from . import config
from .db import Alocador, Jogador, Mesa, agora_utc, criar_motor, fabrica_sessoes
from .engine import acoes
from .engine.calculo import calcular_mesa
from .engine.conteudo import Conteudo, carregar_conteudo
from .engine.esteira import ErroRegra
from .engine.estado import novo_estado, registrar
from .engine.snapshot import montar_snapshot
from .persist import carregar_estado, salvar_estado

ALFABETO = "ABCDEFGHJKMNPQRSTUVWXYZ"  # sem I, L e O, que se confundem com 1 e 0


class Servico:
    def __init__(self, db_url: Optional[str] = None, conteudo: Optional[Path | str] = None):
        self.cont: Conteudo = carregar_conteudo(conteudo or config.CONTEUDO)
        self.eng = criar_motor(db_url or config.DB_URL)
        self.Sessao = fabrica_sessoes(self.eng)
        self.ids = Alocador()
        with self.Sessao() as s:
            self.ids.iniciar(s)
        self.lock = threading.RLock()

    # ---------------------------------------------------------------- mesas
    def _codigo_novo(self, s: Session) -> str:
        while True:
            c = "".join(secrets.choice(ALFABETO) for _ in range(6))
            if not s.scalar(select(Mesa.id).where(Mesa.codigo == c)):
                return c

    def criar_mesa(self) -> dict[str, str]:
        with self.lock, self.Sessao() as s:
            mesa = Mesa(id=self.ids("mesas"), codigo=self._codigo_novo(s), token_mestre=secrets.token_urlsafe(32), estado="lobby")
            s.add(mesa)
            s.flush()
            est = novo_estado(self.cont, mesa.codigo, ids=self.ids)
            registrar(est, "mesa", "Mesa criada. Compartilhe o código com os jogadores.")
            salvar_estado(s, mesa, est)
            s.commit()
            return {"codigo": mesa.codigo, "token_mestre": mesa.token_mestre}

    def _mesa(self, s: Session, codigo: str) -> Mesa:
        mesa = s.scalar(select(Mesa).where(Mesa.codigo == (codigo or "").upper()))
        if mesa is None:
            raise ErroRegra("mesa_inexistente", "Mesa não encontrada. Confira o código. Mesas são apagadas 6 horas depois da última atividade.")
        return mesa

    def existe(self, codigo: str) -> Optional[dict[str, Any]]:
        with self.Sessao() as s:
            mesa = s.scalar(select(Mesa).where(Mesa.codigo == (codigo or "").upper()))
            if mesa is None:
                return None
            n = len(list(s.scalars(select(Jogador.id).where(Jogador.mesa_id == mesa.id))))
            return {"codigo": mesa.codigo, "estado": mesa.estado, "jogadores": n}

    def entrar(self, codigo: str, nome: str) -> dict[str, Any]:
        with self.lock, self.Sessao() as s:
            mesa = self._mesa(s, codigo)
            est = carregar_estado(s, mesa, self.ids)
            j = acoes.adicionar_jogador(est, nome)
            j["token"] = secrets.token_urlsafe(32)
            salvar_estado(s, mesa, est)
            s.commit()
            return {"jogador_id": j["id"], "token": j["token"], "codigo": mesa.codigo}

    def autenticar(self, codigo: str, token: str) -> Optional[dict[str, Any]]:
        if not token:
            return None
        with self.Sessao() as s:
            mesa = s.scalar(select(Mesa).where(Mesa.codigo == (codigo or "").upper()))
            if mesa is None:
                return None
            if secrets.compare_digest(mesa.token_mestre, token):
                return {"papel": "mestre"}
            for j in s.scalars(select(Jogador).where(Jogador.mesa_id == mesa.id)):
                if secrets.compare_digest(j.token, token):
                    return {"papel": "jogador", "jogador_id": j.id}
        return None

    # ---------------------------------------------------------------- ações
    def aplicar(self, codigo: str, ator: dict[str, Any], msg: dict[str, Any]) -> None:
        with self.lock, self.Sessao() as s:
            mesa = self._mesa(s, codigo)
            est = carregar_estado(s, mesa, self.ids)
            try:
                acoes.executar(self.cont, est, ator, msg)
            except ErroRegra:
                s.rollback()
                raise
            salvar_estado(s, mesa, est)
            s.commit()

    def marcar_conexao(self, codigo: str, jogador_id: int, conectado: bool) -> None:
        with self.lock, self.Sessao() as s:
            mesa = s.scalar(select(Mesa).where(Mesa.codigo == codigo))
            if mesa is None:
                return
            j = s.get(Jogador, jogador_id)
            if j is not None and j.mesa_id == mesa.id:
                j.conectado = conectado
            mesa.ultima_atividade = agora_utc()
            s.commit()

    def snapshot(self, codigo: str, voce: dict[str, Any]) -> dict[str, Any]:
        with self.Sessao() as s:
            mesa = self._mesa(s, codigo)
            est = carregar_estado(s, mesa, self.ids)
            return montar_snapshot(self.cont, est, voce)

    def snapshots(self, codigo: str, vozes: list[dict[str, Any]]) -> list[dict[str, Any]]:
        with self.Sessao() as s:
            mesa = self._mesa(s, codigo)
            est = carregar_estado(s, mesa, self.ids)
            return [montar_snapshot(self.cont, est, v) for v in vozes]

    def para_pdf(self, codigo: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        with self.Sessao() as s:
            mesa = self._mesa(s, codigo)
            est = carregar_estado(s, mesa, self.ids)
            fichas = calcular_mesa(self.cont, est)
            ordenadas = sorted(fichas.values(), key=lambda f: f["assento"])
            return est, ordenadas

    # ---------------------------------------------------------------- limpeza
    def limpar_vencidas(self, agora=None, horas: Optional[float] = None) -> list[str]:
        """Apaga as mesas sem atividade há mais de 6 horas, com tudo que depende delas (cascade)."""
        limite = (agora or agora_utc()) - timedelta(hours=horas if horas is not None else config.EXPIRA_HORAS)
        with self.lock, self.Sessao() as s:
            codigos = list(s.scalars(select(Mesa.codigo).where(Mesa.ultima_atividade < limite)))
            if codigos:
                s.execute(delete(Mesa).where(Mesa.ultima_atividade < limite))
                s.commit()
            return codigos
