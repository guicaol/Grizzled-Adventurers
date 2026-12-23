"""API FastAPI: REST para criar/entrar/baixar PDF e WebSocket para todo o resto."""
from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, Optional

from fastapi import FastAPI, Header, HTTPException, Query, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from . import config
from .engine.esteira import ErroRegra
from .foundry import gerar_json, gerar_zip
from .pdfgen import gerar_pdf, nome_arquivo
from .servico import Servico

log = logging.getLogger("grizzled")
MAX_MSG = 64 * 1024


@dataclass(eq=False)
class Conexao:
    ws: WebSocket
    voce: dict[str, Any]


class Hub:
    """Conexões de cada mesa.  Um único processo uvicorn guarda tudo em memória (sem Redis)."""

    def __init__(self, servico: Servico):
        self.sv = servico
        self.mesas: dict[str, set[Conexao]] = {}
        self.travas: dict[str, asyncio.Lock] = {}

    def trava(self, codigo: str) -> asyncio.Lock:
        return self.travas.setdefault(codigo, asyncio.Lock())

    async def transmitir(self, codigo: str) -> None:
        conns = list(self.mesas.get(codigo, ()))
        if not conns:
            return
        try:
            snaps = self.sv.snapshots(codigo, [c.voce for c in conns])
        except ErroRegra:
            return
        for c, snap in zip(conns, snaps):
            try:
                await c.ws.send_text(json.dumps({"tipo": "estado", "estado": snap}, ensure_ascii=False))
            except Exception:  # conexão morta: o receive_loop limpa
                pass

    async def encerrar(self, codigo: str) -> None:
        for c in list(self.mesas.pop(codigo, ())):
            try:
                await c.ws.close(code=4404)
            except Exception:
                pass
        self.travas.pop(codigo, None)


class NomeIn(BaseModel):
    nome: str


def criar_app(db_url: Optional[str] = None, iniciar_limpeza: bool = True) -> FastAPI:
    sv = Servico(db_url)
    hub = Hub(sv)

    async def tarefa_limpeza() -> None:
        while True:
            await asyncio.sleep(config.LIMPEZA_MINUTOS * 60)
            try:
                for codigo in sv.limpar_vencidas():
                    await hub.encerrar(codigo)
                    log.info("mesa %s expirou e foi apagada", codigo)
            except Exception:  # a limpeza nunca derruba o servidor
                log.exception("falha na limpeza de mesas")

    @asynccontextmanager
    async def vida(_: FastAPI):
        t = asyncio.create_task(tarefa_limpeza()) if iniciar_limpeza else None
        yield
        if t:
            t.cancel()

    app = FastAPI(title="Grizzled Adventurers — Ficha Conjunta", lifespan=vida, docs_url=None, redoc_url=None)
    app.state.servico = sv
    app.state.hub = hub

    @app.exception_handler(ErroRegra)
    async def _erro_regra(_: Request, e: ErroRegra):
        status = 404 if e.codigo == "mesa_inexistente" else 409
        return JSONResponse({"codigo": e.codigo, "mensagem": e.mensagem}, status_code=status)

    @app.middleware("http")
    async def _cabecalhos(request: Request, call_next):
        resp: Response = await call_next(request)
        resp.headers["X-Robots-Tag"] = "noindex, nofollow"  # uso privado: fora de buscadores
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers.setdefault("Cache-Control", "no-store" if request.url.path.startswith(("/api", "/ws")) else "no-cache")
        return resp

    @app.get("/robots.txt", include_in_schema=False)
    def robots() -> Response:
        return Response("User-agent: *\nDisallow: /\n", media_type="text/plain")

    # ------------------------------------------------------------- REST
    @app.get("/api/conteudo")
    def conteudo() -> dict[str, Any]:
        return sv.cont.model_dump(mode="json")

    @app.post("/api/mesas")
    def criar_mesa() -> dict[str, str]:
        return sv.criar_mesa()

    @app.get("/api/mesas/{codigo}")
    def ver_mesa(codigo: str) -> dict[str, Any]:
        m = sv.existe(codigo)
        if not m:
            raise HTTPException(404, {"codigo": "mesa_inexistente", "mensagem": "Mesa não encontrada. Confira o código. Mesas são apagadas 6 horas depois da última atividade."})
        return m

    @app.post("/api/mesas/{codigo}/jogadores")
    async def entrar(codigo: str, corpo: NomeIn) -> dict[str, Any]:
        r = sv.entrar(codigo, corpo.nome)
        await hub.transmitir(r["codigo"])
        return r

    def _ator_http(codigo: str, token: Optional[str], x_token: Optional[str]) -> dict[str, Any]:
        ator = sv.autenticar(codigo, x_token or token or "")
        if ator is None:
            raise HTTPException(403, {"codigo": "token_invalido", "mensagem": "Acesso negado."})
        return ator

    def _exige_finalizada(codigo: str) -> tuple[dict, list[dict]]:
        est, fichas = sv.para_pdf(codigo)
        if est["estado"] != "finalizada":
            raise HTTPException(409, {"codigo": "mesa_nao_finalizada", "mensagem": "Os PDFs ficam disponíveis quando o mestre finalizar a mesa."})
        return est, fichas

    def _pdf(dados: bytes, nome: str) -> Response:
        return Response(dados, media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="{nome}"', "Cache-Control": "no-store"})

    @app.get("/api/mesas/{codigo}/pdf/{jogador_id}")
    def pdf_jogador(codigo: str, jogador_id: int, token: Optional[str] = Query(None), x_token: Optional[str] = Header(None)) -> Response:
        ator = _ator_http(codigo, token, x_token)
        if ator["papel"] != "mestre" and ator["jogador_id"] != jogador_id:
            raise HTTPException(403, {"codigo": "so_dono", "mensagem": "Só o dono da ficha ou o mestre baixa este PDF."})
        _, fichas = _exige_finalizada(codigo)
        f = next((f for f in fichas if f["jogador_id"] == jogador_id), None)
        if f is None:
            raise HTTPException(404, {"codigo": "jogador_inexistente", "mensagem": "Jogador não encontrado."})
        return _pdf(gerar_pdf([f], f["nome_personagem"]), nome_arquivo(f["nome_personagem"]) + ".pdf")

    @app.get("/api/mesas/{codigo}/pdf")
    def pdf_mesa(codigo: str, token: Optional[str] = Query(None), x_token: Optional[str] = Header(None)) -> Response:
        ator = _ator_http(codigo, token, x_token)
        if ator["papel"] != "mestre":
            raise HTTPException(403, {"codigo": "so_mestre", "mensagem": "Só o mestre baixa todas as fichas."})
        _, fichas = _exige_finalizada(codigo)
        return _pdf(gerar_pdf(fichas, f"Mesa {codigo.upper()}"), f"mesa-{codigo.upper()}.pdf")

    @app.get("/api/mesas/{codigo}/foundry/{jogador_id}")
    def foundry_jogador(codigo: str, jogador_id: int, token: Optional[str] = Query(None), x_token: Optional[str] = Header(None)) -> Response:
        ator = _ator_http(codigo, token, x_token)
        if ator["papel"] != "mestre" and ator["jogador_id"] != jogador_id:
            raise HTTPException(403, {"codigo": "so_dono", "mensagem": "Só o dono da ficha ou o mestre baixa este arquivo."})
        _, fichas = _exige_finalizada(codigo)
        f = next((f for f in fichas if f["jogador_id"] == jogador_id), None)
        if f is None:
            raise HTTPException(404, {"codigo": "jogador_inexistente", "mensagem": "Jogador não encontrado."})
        nome = nome_arquivo(f["nome_personagem"])
        return Response(gerar_json(f), media_type="application/json",
                        headers={"Content-Disposition": f'attachment; filename="fvtt-Actor-{nome}.json"', "Cache-Control": "no-store"})

    @app.get("/api/mesas/{codigo}/foundry")
    def foundry_mesa(codigo: str, token: Optional[str] = Query(None), x_token: Optional[str] = Header(None)) -> Response:
        ator = _ator_http(codigo, token, x_token)
        if ator["papel"] != "mestre":
            raise HTTPException(403, {"codigo": "so_mestre", "mensagem": "Só o mestre baixa todas as fichas."})
        _, fichas = _exige_finalizada(codigo)
        return Response(gerar_zip(fichas, nome_arquivo), media_type="application/zip",
                        headers={"Content-Disposition": f'attachment; filename="foundry-mesa-{codigo.upper()}.zip"', "Cache-Control": "no-store"})

    # ------------------------------------------------------------- WebSocket
    @app.websocket("/ws/{codigo}")
    async def ws(socket: WebSocket, codigo: str, token: str = Query("")) -> None:
        codigo = codigo.upper()
        voce = sv.autenticar(codigo, token)
        await socket.accept()
        if voce is None:
            await socket.close(code=4401)
            return
        conn = Conexao(socket, voce)
        hub.mesas.setdefault(codigo, set()).add(conn)
        if voce["papel"] == "jogador":
            sv.marcar_conexao(codigo, voce["jogador_id"], True)
        await hub.transmitir(codigo)
        try:
            while True:
                texto = await socket.receive_text()
                if len(texto) > MAX_MSG:
                    await socket.send_text(json.dumps({"tipo": "erro", "codigo": "mensagem_grande", "mensagem": "Mensagem grande demais."}))
                    continue
                try:
                    msg = json.loads(texto)
                    if not isinstance(msg, dict):
                        raise ValueError
                except ValueError:
                    await socket.send_text(json.dumps({"tipo": "erro", "codigo": "formato", "mensagem": "Não deu para salvar a escolha. Atualize a página e tente de novo."}))
                    continue
                try:
                    async with hub.trava(codigo):
                        sv.aplicar(codigo, voce, msg)
                except ErroRegra as e:
                    await socket.send_text(json.dumps({"tipo": "erro", "codigo": e.codigo, "mensagem": e.mensagem,
                                                       "detalhes": getattr(e, "detalhes", None), "acao": msg.get("acao")}, ensure_ascii=False))
                    continue
                except (KeyError, TypeError, ValueError):
                    log.exception("mensagem malformada")
                    await socket.send_text(json.dumps({"tipo": "erro", "codigo": "formato", "mensagem": "Não deu para salvar a escolha. Atualize a página e tente de novo."}))
                    continue
                await hub.transmitir(codigo)
        except WebSocketDisconnect:
            pass
        finally:
            hub.mesas.get(codigo, set()).discard(conn)
            if voce["papel"] == "jogador":
                ainda = any(c.voce.get("jogador_id") == voce["jogador_id"] for c in hub.mesas.get(codigo, ()))
                if not ainda:
                    try:
                        sv.marcar_conexao(codigo, voce["jogador_id"], False)
                        await hub.transmitir(codigo)
                    except Exception:
                        pass

    # ------------------------------------------------------------- frontend estático
    dist = config.FRONTEND_DIST
    if dist.exists():
        @app.get("/{caminho:path}", include_in_schema=False)
        def spa(caminho: str) -> FileResponse:
            alvo = (dist / caminho).resolve()
            if caminho and alvo.is_file() and dist.resolve() in alvo.parents:
                return FileResponse(alvo)
            return FileResponse(dist / "index.html")

    return app


app = None  # `uvicorn grizzled.main:criar_app --factory`
