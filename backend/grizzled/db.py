"""Modelo de dados (SQLite + SQLAlchemy).  O banco guarda só fatos; tudo derivado é recalculado."""
from __future__ import annotations

import threading
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, create_engine, event, func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from sqlalchemy.pool import StaticPool


def agora_utc() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


FK = lambda tabela: ForeignKey(f"{tabela}.id", ondelete="CASCADE")  # noqa: E731


class Mesa(Base):
    __tablename__ = "mesa"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    codigo: Mapped[str] = mapped_column(String(6), unique=True, index=True)
    token_mestre: Mapped[str] = mapped_column(String(64))
    estado: Mapped[str] = mapped_column(String(20), default="lobby")  # lobby, esteira, exclusivas, finalizada
    criada_em: Mapped[datetime] = mapped_column(DateTime, default=agora_utc)
    ultima_atividade: Mapped[datetime] = mapped_column(DateTime, default=agora_utc, index=True)


class Jogador(Base):
    __tablename__ = "jogador"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    mesa_id: Mapped[int] = mapped_column(FK("mesa"), index=True)
    nome: Mapped[str] = mapped_column(String(24))
    personagem: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    assento: Mapped[int] = mapped_column(Integer)  # 0 a 5, sentido horário
    token: Mapped[str] = mapped_column(String(64))
    conectado: Mapped[bool] = mapped_column(Boolean, default=False)


class Dado(Base):
    __tablename__ = "dado"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    jogador_id: Mapped[int] = mapped_column(FK("jogador"), index=True)
    tipo: Mapped[str] = mapped_column(String(2))
    valor: Mapped[int] = mapped_column(Integer)
    origem: Mapped[str] = mapped_column(String(8))  # digital | fisica
    gasto_em: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # id da escolha que o consumiu


class PosseFicha(Base):
    __tablename__ = "posse_ficha"
    mesa_id: Mapped[int] = mapped_column(FK("mesa"), primary_key=True)
    ficha_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    jogador_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # vazio: ainda não saiu ou já fechou
    situacao: Mapped[str] = mapped_column(String(12), default="aguardando")
    desde: Mapped[datetime] = mapped_column(DateTime, default=agora_utc)


class Escolha(Base):
    __tablename__ = "escolha"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    jogador_id: Mapped[int] = mapped_column(FK("jogador"), index=True)
    ficha_id: Mapped[str] = mapped_column(String(40))
    linha_roll: Mapped[int] = mapped_column(Integer)
    variante_id: Mapped[str] = mapped_column(String(40))
    slot: Mapped[int] = mapped_column(Integer, default=0)
    dado_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    alvo_jogador_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # só na Rivalidade
    subescolhas: Mapped[Any] = mapped_column(JSON, default=dict)
    confirmada_em: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    reaberta: Mapped[bool] = mapped_column(Boolean, default=False)


class Liberacao(Base):
    __tablename__ = "liberacao"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    jogador_id: Mapped[int] = mapped_column(FK("jogador"), index=True)
    ficha_id: Mapped[str] = mapped_column(String(40))
    tipo: Mapped[str] = mapped_column(String(20), default="linha_livre")
    usada: Mapped[bool] = mapped_column(Boolean, default=False)
    escolha_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)


class Correcao(Base):
    __tablename__ = "correcao"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    jogador_id: Mapped[int] = mapped_column(FK("jogador"), index=True)
    campo: Mapped[str] = mapped_column(String(40))
    valor: Mapped[Any] = mapped_column(JSON)
    autor: Mapped[str] = mapped_column(String(20), default="mestre")


class Pergunta(Base):
    __tablename__ = "pergunta"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    mesa_id: Mapped[int] = mapped_column(FK("mesa"), index=True)
    ficha_id: Mapped[str] = mapped_column(String(40))
    texto: Mapped[str] = mapped_column(Text)
    do_livro: Mapped[bool] = mapped_column(Boolean, default=False)


class Resposta(Base):
    __tablename__ = "resposta"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pergunta_id: Mapped[int] = mapped_column(FK("pergunta"), index=True)
    jogador_id: Mapped[int] = mapped_column(FK("jogador"), index=True)
    texto: Mapped[str] = mapped_column(Text)


class Evento(Base):
    __tablename__ = "evento"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    mesa_id: Mapped[int] = mapped_column(FK("mesa"), index=True)
    momento: Mapped[str] = mapped_column(String(40))
    tipo: Mapped[str] = mapped_column(String(20))
    jogador_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    texto: Mapped[str] = mapped_column(Text)


TABELAS_ID = {"jogadores": Jogador, "dados": Dado, "escolhas": Escolha, "liberacoes": Liberacao, "correcoes": Correcao,
              "perguntas": Pergunta, "respostas": Resposta, "eventos": Evento, "mesas": Mesa}


class Alocador:
    """Ids únicos em todo o processo (um único processo uvicorn; ver a especificação)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._prox: dict[str, int] = {}

    def iniciar(self, sess: Session) -> None:
        with self._lock:
            for nome, modelo in TABELAS_ID.items():
                self._prox[nome] = (sess.scalar(select(func.max(modelo.id))) or 0) + 1

    def __call__(self, colecao: str) -> int:
        with self._lock:
            v = self._prox.get(colecao, 1)
            self._prox[colecao] = v + 1
            return v


def criar_motor(url: str) -> Engine:
    if url.startswith("sqlite:///") and url != "sqlite:///:memory:":
        from pathlib import Path
        Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
    kw: dict[str, Any] = {"connect_args": {"check_same_thread": False}}
    if url in ("sqlite://", "sqlite:///:memory:"):
        kw["poolclass"] = StaticPool

    eng = create_engine(url, **kw)

    @event.listens_for(eng, "connect")
    def _pragma(conn, _):  # noqa: ANN001
        cur = conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(eng)
    return eng


def fabrica_sessoes(eng: Engine) -> sessionmaker[Session]:
    return sessionmaker(eng, expire_on_commit=False)
