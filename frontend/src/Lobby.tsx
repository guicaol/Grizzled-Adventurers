import { base } from "./util";
import { useState } from "react";
import type { Snapshot } from "./types";
import { Logo } from "./Tema";
import { Assentos } from "./Assentos";

type M = { enviar: (m: Record<string, unknown>) => void; erro: { mensagem: string } | null };

export function Lobby({ e, m }: { e: Snapshot; m: M; token: string }) {
  const mestre = e.voce.papel === "mestre";
  const eu = e.jogadores.find(j => j.id === e.voce.jogador_id);
  const [d8, setD8] = useState(["", "", ""]), [d6, setD6] = useState(["", "", ""]);
  const pronto = (j: { dados: unknown[] }) => j.dados.length === 6;
  const todos = e.jogadores.length >= 2 && e.jogadores.length <= 6 && e.jogadores.every(pronto);
  const link = `${location.origin}${base}/m/${e.mesa.codigo}`;
  const nums = (a: string[]) => a.map(x => parseInt(x, 10));
  const [editando, setEditando] = useState(false);
  const valores = (t: string) => { const v = (eu?.dados ?? []).filter(d => d.tipo === t).map(d => String(d.valor)); return [0, 1, 2].map(k => v[k] ?? ""); };
  const [copiado, setCopiado] = useState(false);
  const copiar = () => { navigator.clipboard?.writeText(link).then(() => { setCopiado(true); setTimeout(() => setCopiado(false), 2000); }); };
  const semDados = e.jogadores.filter(j => !pronto(j)).map(j => j.nome);
  const lista = (n: string[]) => n.length > 1 ? `${n.slice(0, -1).join(", ")} e ${n[n.length - 1]}` : n[0];
  const falta = e.jogadores.length < 2 ? `Faltam ${2 - e.jogadores.length} jogador${2 - e.jogadores.length > 1 ? "es" : ""} para começar.`
    : semDados.length ? `Falta: ${lista(semDados)} ${semDados.length > 1 ? "rolarem" : "rolar"} os dados.` : null;
  return (
    <main className="lobby">
      <div className="cabeca"><Logo /><h1>Lobby · mesa {e.mesa.codigo}</h1></div>
      {!mestre && <p>Compartilhe o link: <code>{link}</code> <button onClick={copiar}>{copiado ? "Copiado ✓" : "Copiar"}</button></p>}
      {m.erro && <p className="erro">{m.erro.mensagem}</p>}
      <section className="cartao"><h2>Lugares à mesa ({e.jogadores.length}/6)</h2>
        <Assentos jogadores={e.jogadores} euId={e.voce.jogador_id} souMestre={mestre} sentar={(assento, jogadorId) => m.enviar({ acao: "escolher_assento", assento, jogador_id: jogadorId })} />
      </section>
      <div className="duas">
        <section className="cartao"><h2>Jogadores</h2>
          <ol className="assentos">
            {[...e.jogadores].sort((x, y) => x.assento - y.assento).map(j => (
              <li key={j.id} data-lugar={j.assento + 1}><b>{j.nome}</b>{j.id === e.voce.jogador_id ? " (você)" : ""} {j.conectado ? "●" : "○"}
                <span className="dados">{j.dados.length ? j.dados.map(d => <i key={d.id}>{d.tipo} · {d.valor}</i>) : <em>sem dados</em>}</span></li>))}
          </ol>
        </section>
        {mestre && <section className="cartao convite"><h2>Convide os jogadores</h2>
          <p className="mini">Código da mesa</p>
          <div className="codigo">{e.mesa.codigo}</div>
          <div className="linha"><code className="link">{link}</code><button onClick={copiar}>{copiado ? "Copiado ✓" : "Copiar link"}</button></div>
          <h3>Antes de começar</h3>
          <ul className="checklist">
            <li className={e.jogadores.length >= 2 ? "ok" : ""}>De 2 a 6 jogadores à mesa ({e.jogadores.length}/6)</li>
            {e.jogadores.map(j => <li key={j.id} className={pronto(j) ? "ok" : ""}>{j.nome} {pronto(j) ? "rolou os dados" : "ainda não rolou os dados"}</li>)}
          </ul>
          <div className="acao-fixa estatica">
            <span className={"falta" + (falta ? "" : " pronto")}>{falta ?? "Tudo pronto para começar."}</span>
            <button className="primario" disabled={!todos} onClick={() => m.enviar({ acao: "iniciar" })}>Iniciar mesa</button>
          </div>
        </section>}
        {!mestre && eu && <section className="cartao"><h2>Seus dados</h2>
          {pronto(eu) && !editando ? <>
            <p className="meus-dados">{eu.dados.map(d => <span key={d.id} className="dado-chip"><small>{d.tipo}</small>{d.valor}</span>)}</p>
            <div className="linha">
              <button onClick={() => m.enviar({ acao: "rolar_dados" })}>Rolar de novo</button>
              <button onClick={() => { setD8(valores("d8")); setD6(valores("d6")); setEditando(true); }}>Editar dados</button>
            </div>
            <p className="mini">Você pode trocar os dados até o mestre iniciar a mesa. Cada troca aparece no histórico.</p>
          </> : <>
            {!editando && <button className="primario" onClick={() => m.enviar({ acao: "rolar_dados" })}>Rolar os dados no app</button>}
            <p className="mini">{editando ? "Corrija os valores:" : "Rolou dados de verdade? Anote os resultados:"}</p>
            <div className="linha">3d8 {d8.map((v, i) => <input key={i} className="num" inputMode="numeric" aria-label={`d8 nº ${i + 1}`} value={v} onChange={ev => setD8(d8.map((x, k) => k === i ? ev.target.value : x))} />)}</div>
            <div className="linha">3d6 {d6.map((v, i) => <input key={i} className="num" inputMode="numeric" aria-label={`d6 nº ${i + 1}`} value={v} onChange={ev => setD6(d6.map((x, k) => k === i ? ev.target.value : x))} />)}</div>
            <div className="linha">
              <button className={editando ? "primario" : ""} onClick={() => { m.enviar({ acao: "informar_dados", d8: nums(d8), d6: nums(d6) }); setEditando(false); }}>{editando ? "Salvar dados" : "Salvar dados anotados"}</button>
              {editando && <button onClick={() => setEditando(false)}>Cancelar</button>}
            </div></>}
        </section>}
      </div>
    </main>
  );
}
