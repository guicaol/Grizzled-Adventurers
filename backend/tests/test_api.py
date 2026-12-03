"""API: criar, entrar, ações pelo WebSocket com vários clientes simulados, permissões, expiração e PDF."""
import io
import json
from datetime import timedelta

import pypdf
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from grizzled.db import Mesa, agora_utc
from grizzled.main import criar_app


@pytest.fixture()
def app():
    return criar_app("sqlite://", iniciar_limpeza=False)


@pytest.fixture()
def http(app):
    with TestClient(app) as c:
        yield c


class Cli:
    """Cliente WebSocket simulado: guarda o último estado e os erros recebidos."""

    def __init__(self, http, codigo, token, papel):
        self.cm = http.websocket_connect(f"/ws/{codigo}?token={token}")
        self.ws = self.cm.__enter__()
        self.papel = papel
        self.estado = None
        self.ultimo_erro = None
        self.ler()

    def ler(self):
        msg = json.loads(self.ws.receive_text())
        if msg["tipo"] == "estado":
            self.estado = msg["estado"]
        else:
            self.ultimo_erro = msg
        return msg

    def ler_ate(self, pred):
        for _ in range(10):
            self.ler()
            if self.estado and pred(self.estado):
                return
        raise AssertionError("estado esperado não chegou")

    def enviar(self, **msg):
        self.ws.send_text(json.dumps(msg))
        return self.ler()

    def fechar(self):
        self.cm.__exit__(None, None, None)


def nova_mesa(http, nomes):
    m = http.post("/api/mesas").json()
    jogs = {}
    for n in nomes:
        r = http.post(f"/api/mesas/{m['codigo']}/jogadores", json={"nome": n})
        assert r.status_code == 200, r.text
        jogs[n] = r.json()
    return m, jogs


def test_criar_e_entrar_com_codigo_e_tokens(http):
    m, jogs = nova_mesa(http, ["Ana", "Bruno"])
    assert len(m["codigo"]) == 6 and m["codigo"].isalpha() and m["codigo"].isupper()
    assert len(m["token_mestre"]) >= 43 and jogs["Ana"]["token"] != jogs["Bruno"]["token"]
    assert http.get(f"/api/mesas/{m['codigo'].lower()}").json()["jogadores"] == 2
    assert http.get("/api/mesas/ZZZZZZ").status_code == 404
    assert http.post(f"/api/mesas/{m['codigo']}/jogadores", json={"nome": "ana"}).status_code == 409  # nome repetido
    assert http.post(f"/api/mesas/{m['codigo']}/jogadores", json={"nome": "  "}).status_code == 409


def test_conteudo_e_noindex(http):
    r = http.get("/api/conteudo")
    assert r.status_code == 200 and len(r.json()["fichas"]) == 8
    assert "noindex" in r.headers["x-robots-tag"]
    assert "Disallow: /" in http.get("/robots.txt").text
    ef = r.json()["fichas"][0]["linhas"][0]["variants"][0]["effects"][2]
    assert ef["type"] == "choose" and ef["id"] and ef["options"][0]["type"] == "skill"


def test_ws_recusa_token_invalido(http):
    m, _ = nova_mesa(http, ["Ana"])
    with pytest.raises(WebSocketDisconnect) as e:
        with http.websocket_connect(f"/ws/{m['codigo']}?token=nada") as ws:
            ws.receive_text()
    assert e.value.code == 4401


def _erro(cli, **msg):
    cli.ws.send_text(json.dumps(msg))
    for _ in range(20):
        r = cli.ler()
        if r["tipo"] == "erro":
            return r
    raise AssertionError("erro esperado não chegou")


def test_mesa_completa_com_quatro_clientes(http):
    nomes = ["Ana", "Bruno", "Carla", "Davi"]
    m, jogs = nova_mesa(http, nomes)
    mestre = Cli(http, m["codigo"], m["token_mestre"], "mestre")
    cl = {n: Cli(http, m["codigo"], jogs[n]["token"], "jogador") for n in nomes}
    ids = [jogs[n]["jogador_id"] for n in nomes]
    for n in nomes:
        cl[n].ws.send_text(json.dumps({"acao": "rolar_dados"}))
        cl[n].ler_ate(lambda e, n=n: any(j["nome"] == n and len(j["dados"]) == 6 for j in e["jogadores"]))
    assert _erro(cl["Ana"], acao="iniciar")["codigo"] == "so_mestre"
    mestre.ws.send_text(json.dumps({"acao": "definir_assentos", "jogadores": list(reversed(ids))}))
    mestre.ws.send_text(json.dumps({"acao": "iniciar"}))
    mestre.ler_ate(lambda e: e["mesa"]["estado"] == "esteira")
    for c in cl.values():  # todos veem tudo
        c.ler_ate(lambda e: e["mesa"]["estado"] == "esteira")
    assert [j["id"] for j in cl["Ana"].estado["jogadores"]] == list(reversed(ids))
    primeiro = cl["Davi"]
    assert primeiro.estado["jogadores"][0]["na_mao"] == "juventude"
    assert cl["Ana"].estado["jogadores"][3]["na_mao"] is None
    assert _erro(cl["Ana"], acao="escolher", ficha_id="juventude", roll=1, variante_id="unica", subescolhas={})["codigo"] == "sem_ficha"
    davi = primeiro.estado["jogadores"][0]
    dado = next(d for d in davi["dados"] if d["tipo"] == "d8")
    cont = http.get("/api/conteudo").json()
    linha = next(l for l in cont["fichas"][0]["linhas"] if l["roll"] == dado["valor"])
    ef = next(e for e in linha["variants"][0]["effects"] if e["type"] in ("choose", "free_text"))
    sub = {ef["id"]: [0]} if ef["type"] == "choose" else {ef["id"]: "Ferreiro"}
    primeiro.ws.send_text(json.dumps({"acao": "escolher", "ficha_id": "juventude", "roll": dado["valor"], "variante_id": "unica",
                                      "dado_id": dado["id"], "subescolhas": sub}))
    primeiro.ws.send_text(json.dumps({"acao": "confirmar", "ficha_id": "juventude"}))
    primeiro.ler_ate(lambda e: e["posse"]["juventude"]["jogador_id"] == jogs["Carla"]["jogador_id"])
    pe = primeiro.estado
    assert next(j for j in pe["jogadores"] if j["id"] == jogs["Davi"]["jogador_id"])["na_mao"] == "primeira_aventura"
    assert any(e["tipo"] == "escolha" for e in pe["eventos"])
    assert str(jogs["Davi"]["jogador_id"]) in pe["personagens"]
    for c in [mestre, *cl.values()]:
        c.fechar()


def test_estado_nunca_contem_tokens(http):
    m, jogs = nova_mesa(http, ["Ana", "Bruno"])
    mestre = Cli(http, m["codigo"], m["token_mestre"], "mestre")
    texto = json.dumps(mestre.estado)
    assert m["token_mestre"] not in texto and jogs["Ana"]["token"] not in texto
    mestre.fechar()


def test_reconexao_marca_conectado_e_mantem_a_mesa(http):
    m, jogs = nova_mesa(http, ["Ana", "Bruno"])
    mestre = Cli(http, m["codigo"], m["token_mestre"], "mestre")
    ana = Cli(http, m["codigo"], jogs["Ana"]["token"], "jogador")
    mestre.ler()
    assert next(j for j in mestre.estado["jogadores"] if j["nome"] == "Ana")["conectado"] is True
    ana.enviar(acao="rolar_dados")
    ana.fechar()
    mestre.ler_ate(lambda e: next(j for j in e["jogadores"] if j["nome"] == "Ana")["conectado"] is False)
    ana2 = Cli(http, m["codigo"], jogs["Ana"]["token"], "jogador")  # volta pelo mesmo link/token
    assert len(next(j for j in ana2.estado["jogadores"] if j["nome"] == "Ana")["dados"]) == 6
    ana2.fechar(); mestre.fechar()


def test_mensagem_invalida_nao_derruba_a_conexao(http):
    m, jogs = nova_mesa(http, ["Ana"])
    ana = Cli(http, m["codigo"], jogs["Ana"]["token"], "jogador")
    ana.ws.send_text("não é json")
    assert ana.ler()["codigo"] == "formato"
    r = ana.enviar(acao="inexistente")
    assert r["codigo"] == "acao_desconhecida"
    r = ana.enviar(acao="escolher")  # sem campos
    assert r["tipo"] == "erro"
    r = ana.enviar(acao="rolar_dados")
    assert r["tipo"] == "estado"
    ana.fechar()


def test_expiracao_apaga_mesa_e_tudo_que_depende_dela(app, http):
    sv = app.state.servico
    m, jogs = nova_mesa(http, ["Ana", "Bruno"])
    for n in jogs.values():
        sv.aplicar(m["codigo"], {"papel": "jogador", "jogador_id": n["jogador_id"]}, {"acao": "rolar_dados"})
    novo = http.post("/api/mesas").json()
    from sqlalchemy import select, func
    from grizzled.db import Dado, Jogador, Evento, Pergunta
    with sv.Sessao() as s:
        mesa = s.scalar(select(Mesa).where(Mesa.codigo == m["codigo"]))
        mesa.ultima_atividade = agora_utc() - timedelta(hours=6, minutes=1)
        s.commit()
    assert sv.limpar_vencidas() == [m["codigo"]]
    assert http.get(f"/api/mesas/{m['codigo']}").status_code == 404
    assert http.get(f"/api/mesas/{novo['codigo']}").status_code == 200  # a outra mesa fica
    with sv.Sessao() as s:
        for modelo in (Jogador, Dado):
            assert s.scalar(select(func.count()).select_from(modelo)) == 0  # cascade
        assert s.scalar(select(func.count()).select_from(Pergunta)) == 3  # só as da mesa nova


def test_atividade_renova_a_validade(app, http):
    sv = app.state.servico
    m, jogs = nova_mesa(http, ["Ana"])
    from sqlalchemy import select
    with sv.Sessao() as s:
        mesa = s.scalar(select(Mesa).where(Mesa.codigo == m["codigo"]))
        mesa.ultima_atividade = agora_utc() - timedelta(hours=5, minutes=59)
        s.commit()
    sv.aplicar(m["codigo"], {"papel": "jogador", "jogador_id": jogs["Ana"]["jogador_id"]}, {"acao": "rolar_dados"})
    assert sv.limpar_vencidas() == []


def _mesa_finalizada(http, app, n=3):
    from helpers import MesaTeste  # noqa: F401  (usa o motor puro para jogar rápido, via serviço)
    sv = app.state.servico
    nomes = ["Ana", "Bruno", "Carla", "Davi"][:n]
    m, jogs = nova_mesa(http, nomes)
    ator = lambda nome: {"papel": "jogador", "jogador_id": jogs[nome]["jogador_id"]}  # noqa: E731
    mestre = {"papel": "mestre"}
    for nome in nomes:
        sv.aplicar(m["codigo"], ator(nome), {"acao": "rolar_dados"})
    sv.aplicar(m["codigo"], mestre, {"acao": "iniciar"})
    return sv, m, jogs, ator, mestre


def test_pdf_so_depois_de_finalizar_e_so_dono_ou_mestre(app, http):
    import random
    from helpers import CONT
    from grizzled.engine.auto import subescolhas_validas
    sv, m, jogs, ator, mestre = _mesa_finalizada(http, app, 3)
    cod = m["codigo"]
    r = http.get(f"/api/mesas/{cod}/pdf/{jogs['Ana']['jogador_id']}", headers={"X-Token": jogs["Ana"]["token"]})
    assert r.status_code == 409  # antes de finalizar
    # joga tudo via serviço
    rng = random.Random(3)
    for _ in range(200):
        snap = sv.snapshot(cod, {"papel": "mestre"})
        if snap["mesa"]["estado"] != "esteira":
            break
        for j in snap["jogadores"]:
            if not j["na_mao"]:
                continue
            ficha = CONT.ficha(j["na_mao"])
            livres = [d for d in j["dados"] if d["tipo"] == ficha.dado and d["gasto_em"] is None]
            feito = False
            for d in livres:
                linha = ficha.linha(d["valor"])
                for v in linha.variants:
                    sub = subescolhas_validas(CONT, v.effects, snap["personagens"][str(j["id"])]["classe"], rng)
                    outros = [x["id"] for x in snap["jogadores"] if x["id"] != j["id"]]
                    a = ator([n for n in jogs if jogs[n]["jogador_id"] == j["id"]][0])
                    try:
                        sv.aplicar(cod, a, {"acao": "escolher", "ficha_id": ficha.id, "roll": linha.roll, "variante_id": v.id,
                                            "dado_id": d["id"], "alvo": outros[0] if ficha.compartilhada_com == "qualquer_outro" else None, "subescolhas": sub})
                        for p in snap["perguntas"]:
                            if p["ficha_id"] == ficha.id:
                                sv.aplicar(cod, a, {"acao": "responder", "pergunta_id": p["id"], "texto": "Foi assim."})
                        sv.aplicar(cod, a, {"acao": "confirmar", "ficha_id": ficha.id})
                        feito = True
                        break
                    except Exception:
                        continue
                if feito:
                    break
            if not feito:
                sv.aplicar(cod, mestre, {"acao": "liberar_escolha", "jogador_id": j["id"], "ficha_id": ficha.id})
    assert sv.snapshot(cod, {"papel": "mestre"})["mesa"]["estado"] == "exclusivas"
    for _ in range(30):
        snap = sv.snapshot(cod, {"papel": "mestre"})
        for j in snap["jogadores"]:
            if not j["na_mao"]:
                continue
            ficha = CONT.ficha(j["na_mao"])
            a = ator([n for n in jogs if jogs[n]["jogador_id"] == j["id"]][0])
            for l in ficha.linhas:
                sub = subescolhas_validas(CONT, l.variants[0].effects, snap["personagens"][str(j["id"])]["classe"], rng)
                try:
                    sv.aplicar(cod, a, {"acao": "escolher", "ficha_id": ficha.id, "roll": l.roll, "variante_id": l.variants[0].id, "subescolhas": sub, "slot": 0})
                    break
                except Exception:
                    continue
            nec = snap["jogadores"][0]["slots_equipamento"]
            sv.aplicar(cod, a, {"acao": "confirmar", "ficha_id": ficha.id})
    snap = sv.snapshot(cod, {"papel": "mestre"})
    for j in snap["jogadores"]:
        pend = snap["personagens"][str(j["id"])]["pendencias_classe"]
        a = ator([n for n in jogs if jogs[n]["jogador_id"] == j["id"]][0])
        if pend["taticas"] or pend["pericias"] or pend["armas_extra"]:
            sv.aplicar(cod, a, {"acao": "definir_classe", "subescolhas": {"taticas": ["Ligeiro"] * pend["taticas"], "armas_extra": ["adaga"] * pend["armas_extra"], "pericias": ["Escalada"] * pend["pericias"]}})
        sv.aplicar(cod, a, {"acao": "definir_personagem", "nome": f"Herói {j['nome']}"})
    sv.aplicar(cod, mestre, {"acao": "finalizar"})

    ana = jogs["Ana"]
    r = http.get(f"/api/mesas/{cod}/pdf/{ana['jogador_id']}", headers={"X-Token": ana["token"]})
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert len(pypdf.PdfReader(io.BytesIO(r.content)).pages) == 1
    assert ".pdf" in r.headers["content-disposition"]
    # outro jogador não baixa a ficha alheia; o mestre baixa a de qualquer um e o PDF da mesa
    assert http.get(f"/api/mesas/{cod}/pdf/{ana['jogador_id']}", headers={"X-Token": jogs["Bruno"]["token"]}).status_code == 403
    assert http.get(f"/api/mesas/{cod}/pdf/{ana['jogador_id']}", headers={"X-Token": "x"}).status_code == 403
    assert http.get(f"/api/mesas/{cod}/pdf/{ana['jogador_id']}", headers={"X-Token": m["token_mestre"]}).status_code == 200
    assert http.get(f"/api/mesas/{cod}/pdf", headers={"X-Token": ana["token"]}).status_code == 403
    r = http.get(f"/api/mesas/{cod}/pdf", headers={"X-Token": m["token_mestre"]})
    assert r.status_code == 200 and f"mesa-{cod}.pdf" in r.headers["content-disposition"]
    assert len(pypdf.PdfReader(io.BytesIO(r.content)).pages) == 3  # uma página por jogador
