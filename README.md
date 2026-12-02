# Grizzled Adventurers — Ficha Conjunta (v1)

App web privado para 2–6 jogadores (mais um mestre) criarem personagens coletivamente, seguindo a
"esteira" de seis fichas do Livro Básico v1.0, mais as fichas exclusivas Equipamento e Para Magos.
Saída: um PDF A4 com uma página por personagem.

## Estrutura
- `backend/content/grizzled.json` — todo o conteúdo do livro (fichas, linhas, classes, armas…).
- `backend/grizzled/engine/` — motor de regras puro (`calcular_mesa(conteudo, estado) -> fichas`), esteira e ações.
- `backend/grizzled/{db,persist,servico,main,pdfgen}.py` — SQLite/SQLAlchemy, API REST + WebSocket, PDF (Jinja2 + WeasyPrint).
- `frontend/` — React + Vite + TypeScript (Início, Lobby, Mesa, Final).
- `deploy/` — nginx e systemd.

## Desenvolvimento
```bash
cd backend && python -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt
python -m pytest                      # 136 testes (inclui o exemplo do livro e Hypothesis)
uvicorn grizzled.main:criar_app --factory --port 8000 --no-access-log
```
```bash
cd frontend && npm install && npm run dev      # http://localhost:5173 (proxy para :8000)
```
Produção local: `npm run build` e o próprio uvicorn serve `frontend/dist`.

## Publicação (VPS)
1. Copie o projeto para `/opt/grizzled`, crie o venv e instale `requirements.txt`; rode `npm run build`.
2. `deploy/grizzled.service` → `/etc/systemd/system/`; `systemctl enable --now grizzled`.
3. `deploy/nginx.conf` → `sites-available`, ajuste o domínio, `certbot --nginx -d seu.dominio`.
4. Mantenha **1 worker** e **sem log de acesso** (tokens podem aparecer em `?token=`).
Mesas expiram 6 h após a última atividade (limpeza a cada 15 min; ajustável por `GRIZZLED_EXPIRA_HORAS`).

## Decisões de interpretação
- Salvamentos: o valor mostrado é o alvo (base − bônus), conforme o exemplo do livro.
- Esteira: a ficha k+1 só chega ao assento 0 quando o assento 0 confirma a ficha k; passa ao assento seguinte a cada OK.
- Limite de 4 magos: acima disso as variantes de mago ficam bloqueadas e o mestre recebe aviso se um jogador ficar sem dado válido.
- O exemplo do livro cita "2 táticas extras" no nível 5, enquanto a tabela da classe dá 1; seguimos a tabela.
- Atributos acima de 19 geram aviso (não bloqueio); o mestre pode corrigir campos manualmente.

## Fora do escopo (v2)
Mais de 6 jogadores, 5+ magos, fluxo de jogador atrasado (p. 33), chat, contas, mobile.
