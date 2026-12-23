import { useEffect, useState } from "react";
import type { Conteudo } from "./types";
import { base, guardar, lembrar, type Credencial } from "./util";
import { useMesa } from "./useMesa";
import { Lobby } from "./Lobby";
import { Mesa } from "./Mesa";
import { Final } from "./Final";
import { BotaoTema, Logo } from "./Tema";

const rota = () => {
  const m = /^\/m\/([A-Za-z0-9]+)(\/mestre)?/.exec(location.pathname.slice(base.length));
  return m ? { codigo: m[1].toUpperCase(), mestre: !!m[2] } : null;
};

async function api(url: string, corpo?: object) {
  const r = await fetch(base + url, { method: corpo ? "POST" : "GET", headers: { "Content-Type": "application/json" }, body: corpo ? JSON.stringify(corpo) : undefined });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j?.detail?.mensagem ?? "Algo deu errado do nosso lado. Tente de novo em instantes.");
  return j;
}

export function App() { return <><Interno /><BotaoTema /></>; }

function Interno() {
  const [r, setR] = useState(rota());
  const [c, setC] = useState<Conteudo | null>(null);
  const [errC, setErrC] = useState("");
  useEffect(() => { api("/api/conteudo").then(setC).catch(e => setErrC(e.message)); }, []);
  useEffect(() => { const f = () => setR(rota()); window.addEventListener("popstate", f); return () => window.removeEventListener("popstate", f); }, []);
  const ir = (p: string) => { history.pushState(null, "", base + p); setR(rota()); };
  if (errC) return <main className="centro"><p className="erro">{errC}</p></main>;
  if (!c) return <main className="centro"><p>Carregando…</p></main>;
  if (!r) return <Inicio ir={ir} />;
  return <Entrada codigo={r.codigo} mestre={r.mestre} c={c} ir={ir} />;
}

function Inicio({ ir }: { ir: (p: string) => void }) {
  const [codigo, setCodigo] = useState("");
  const [msg, setMsg] = useState("");
  const criar = async () => {
    try { const m = await api("/api/mesas", {}); guardar(m.codigo, { token: m.token_mestre, mestre: true }); ir(`/m/${m.codigo}/mestre`); }
    catch (e: any) { setMsg(e.message); }
  };
  const entrar = async () => {
    const cod = codigo.trim().toUpperCase();
    if (!cod) return;
    try { await api(`/api/mesas/${cod}`); ir(`/m/${cod}`); } catch (e: any) { setMsg(e.message); }
  };
  return (
    <main className="centro inicio">
      <h1 className="sr-only">Grizzled Adventurers</h1><Logo grande /><p className="sub">Ficha conjunta — criem os personagens juntos, em volta da mesa.</p>
      <div className="cartao"><h2>Vou mestrar</h2><button className="primario" onClick={criar}>Criar mesa</button></div>
      <div className="cartao"><h2>Vou jogar</h2>
        <label>Código da mesa<input value={codigo} onChange={e => setCodigo(e.target.value.toUpperCase())} maxLength={8} onKeyDown={e => e.key === "Enter" && entrar()} /></label>
        <button onClick={entrar} disabled={!codigo.trim()}>Entrar na mesa</button></div>
      {msg && <p className="erro">{msg}</p>}
    </main>
  );
}

function Entrada({ codigo, mestre, c, ir }: { codigo: string; mestre: boolean; c: Conteudo; ir: (p: string) => void }) {
  const [cred, setCred] = useState<Credencial | null>(() => lembrar(codigo));
  const [nome, setNome] = useState("");
  const [msg, setMsg] = useState("");
  if (mestre && !cred) return <main className="centro"><p className="erro">Esta mesa foi criada em outro navegador. Abra-a no mesmo navegador em que você a criou.</p><button onClick={() => ir("/")}>Início</button></main>;
  if (!cred) {
    const entrar = async () => {
      try { const r = await api(`/api/mesas/${codigo}/jogadores`, { nome }); const k = { token: r.token, mestre: false, jogador_id: r.jogador_id }; guardar(codigo, k); setCred(k); }
      catch (e: any) { setMsg(e.message); }
    };
    return (
      <main className="centro"><div className="cartao"><h2>Mesa {codigo}</h2>
        <label>Seu nome de jogador<input value={nome} maxLength={30} onChange={e => setNome(e.target.value)} onKeyDown={e => e.key === "Enter" && nome.trim() && entrar()} autoFocus /></label>
        <p className="mini">O nome do personagem você escolhe no fim da criação.</p>
        <button className="primario" disabled={!nome.trim()} onClick={entrar}>Entrar na mesa</button>{msg && <p className="erro">{msg}</p>}</div></main>
    );
  }
  return <Sala codigo={codigo} cred={cred} c={c} ir={ir} />;
}

function Sala({ codigo, cred, c, ir }: { codigo: string; cred: Credencial; c: Conteudo; ir: (p: string) => void }) {
  const m = useMesa(codigo, cred.token);
  if (m.invalida) return <main className="centro"><p className="erro">{m.invalida}</p><button onClick={() => ir("/")}>Início</button></main>;
  const e = m.estado;
  if (!e) return <main className="centro"><p>Conectando à mesa…</p></main>;
  return (
    <>
      {!m.online && <div className="faixa">Conexão perdida. Reconectando…</div>}
      {e.mesa.estado === "lobby" && <Lobby e={e} m={m} token={cred.token} />}
      {(e.mesa.estado === "esteira" || e.mesa.estado === "exclusivas") && <Mesa e={e} m={m} c={c} token={cred.token} />}
      {e.mesa.estado === "finalizada" && <Final e={e} token={cred.token} codigo={codigo} />}
    </>
  );
}
