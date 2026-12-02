import { useState } from "react";
import type { Snapshot } from "./types";

type M = { enviar: (m: Record<string, unknown>) => void; erro: { mensagem: string } | null };

export function Lobby({ e, m }: { e: Snapshot; m: M; token: string }) {
  const mestre = e.voce.papel === "mestre";
  const eu = e.jogadores.find(j => j.id === e.voce.jogador_id);
  const [d8, setD8] = useState(["", "", ""]), [d6, setD6] = useState(["", "", ""]);
  const [nome, setNome] = useState(eu?.personagem ?? "");
  const pronto = (j: { dados: unknown[] }) => j.dados.length === 6;
  const todos = e.jogadores.length >= 2 && e.jogadores.length <= 6 && e.jogadores.every(pronto);
  const link = `${location.origin}/m/${e.mesa.codigo}`;
  const mover = (i: number, d: number) => {
    const ids = e.jogadores.map(j => j.id), k = i + d;
    if (k < 0 || k >= ids.length) return;
    [ids[i], ids[k]] = [ids[k], ids[i]];
    m.enviar({ acao: "definir_assentos", jogadores: ids });
  };
  const nums = (a: string[]) => a.map(x => parseInt(x, 10));
  return (
    <main className="lobby">
      <h1>Lobby · mesa {e.mesa.codigo}</h1>
      <p>Compartilhe o link: <code>{link}</code> <button onClick={() => navigator.clipboard?.writeText(link)}>Copiar</button></p>
      {m.erro && <p className="erro">{m.erro.mensagem}</p>}
      <div className="duas">
        <section className="cartao"><h2>Jogadores ({e.jogadores.length}/6)</h2>
          <ol className="assentos">
            {e.jogadores.map((j, i) => (
              <li key={j.id}><b>{j.nome}</b>{j.id === e.voce.jogador_id ? " (você)" : ""} {j.conectado ? "●" : "○"}
                <span className="dados">{j.dados.length ? j.dados.map(d => <i key={d.id} className={d.tipo}>{d.tipo}:{d.valor}</i>) : <em>sem dados</em>}</span>
                {mestre && <span><button onClick={() => mover(i, -1)} disabled={i === 0}>↑</button><button onClick={() => mover(i, 1)} disabled={i === e.jogadores.length - 1}>↓</button></span>}</li>))}
          </ol>
          <p className="mini">A ordem dos assentos é o sentido em que as fichas circulam.</p>
          {mestre && <><button className="primario" disabled={!todos} onClick={() => m.enviar({ acao: "iniciar" })}>Iniciar mesa</button>
            {!todos && <p className="mini">Precisa de 2 a 6 jogadores, todos com os dados definidos.</p>}</>}
        </section>
        {!mestre && eu && <section className="cartao"><h2>Seus dados</h2>
          {pronto(eu) ? <p>Dados definidos ✔</p> : <>
            <button className="primario" onClick={() => m.enviar({ acao: "rolar_dados" })}>Rolar 3d8 e 3d6 aqui</button>
            <p className="mini">…ou informe os dados rolados na mesa:</p>
            <div className="linha">3d8 {d8.map((v, i) => <input key={i} className="num" inputMode="numeric" value={v} onChange={ev => setD8(d8.map((x, k) => k === i ? ev.target.value : x))} />)}</div>
            <div className="linha">3d6 {d6.map((v, i) => <input key={i} className="num" inputMode="numeric" value={v} onChange={ev => setD6(d6.map((x, k) => k === i ? ev.target.value : x))} />)}</div>
            <button onClick={() => m.enviar({ acao: "informar_dados", d8: nums(d8), d6: nums(d6) })}>Usar estes dados</button></>}
          <h2>Seu personagem</h2>
          <label>Nome do personagem<input value={nome} maxLength={40} onChange={ev => setNome(ev.target.value)} onBlur={() => m.enviar({ acao: "definir_personagem", nome })} /></label>
        </section>}
      </div>
    </main>
  );
}
