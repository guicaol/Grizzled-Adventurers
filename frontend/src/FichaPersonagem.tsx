import type { Personagem } from "./types";
import { NOMES_ATR, sinal } from "./util";

const V = (n: number | undefined | null) => (n === undefined || n === null ? "—" : n);

export function FichaPersonagem({ p, riscados }: { p: Personagem; riscados?: boolean }) {
  return (
    <div className="personagem">
      <header>
        <div><h3>{p.personagem_nomeado ? p.nome_personagem : <span className="sem-nome">Sem nome ainda</span>}</h3><small>Jogador: {p.jogador}{p.classe_nome ? ` · ${p.classe_nome}` : " · classe a definir"}{p.nivel ? ` · Nível ${p.nivel}` : ""}</small></div>
        <div className="xp">XP<b>{p.xp.toLocaleString("pt-BR")}</b></div>
      </header>
      {p.avisos.map(a => <div key={a} className="aviso">⚠ {a}</div>)}
      <div className="grade6">
        {Object.entries(NOMES_ATR).map(([k, nome]) => (
          <div key={k} className={"cx" + (p.atributos[k].valor > 19 ? " alerta" : "")}><span>{nome}</span><b>{p.atributos[k].valor}</b><i>{sinal(p.atributos[k].mod)}</i></div>
        ))}
      </div>
      <div className="grade5">
        <div className="cx" title="Classe de armadura"><span>CA</span><b>{V(p.ca)}</b></div><div className="cx"><span>PV</span><b>{V(p.pv)}</b></div>
        <div className="cx"><span>Sorte</span><b>{V(p.sorte)}</b></div><div className="cx"><span>Iniciativa</span><b>{p.iniciativa === undefined ? "—" : sinal(p.iniciativa)}</b></div>
        <div className="cx"><span>Bônus de ataque</span><b>{p.bba === undefined ? "—" : sinal(p.bba)}</b></div>
      </div>
      <div className="grade5 sv">
        {([["Veneno", p.salv_veneno], ["Sopro", p.salv_sopro], ["Polimorfia", p.salv_polimorfia], ["Magia", p.salv_magia], ["Item mágico", p.salv_item_magico]] as const).map(([n, v]) => (
          <div key={n} className="cx"><span>{n}</span><b>{V(v)}</b></div>))}
      </div>
      <p className="mini">Idiomas {V(p.idiomas)} · Aliados até {V(p.max_aliados)} · Salv. controle de mente {V(p.salv_controle_mente)}</p>
      {p.armas.length > 0 && <Bloco t="Armas"><ul>{p.armas.map(a => <li key={a.id + a.nome}>{a.nome}{a.especializada ? " ★" : ""} — {sinal(a.acertar)} para acertar, dano {a.dano}</li>)}</ul></Bloco>}
      <Bloco t="Perícias" vazio={!p.pericias.length}><ul>{p.pericias.map(x => <li key={x}>{x}</li>)}</ul></Bloco>
      <Bloco t="Táticas" vazio={!p.taticas.length}><ul>{p.taticas.map(t => <li key={t.nome}><b>{t.nome}</b> {t.descricao}</li>)}</ul></Bloco>
      <Bloco t="Equipamento" vazio={!p.equipamento.length && !p.itens.length && !p.itens_magicos.length}>
        <ul>{[...p.equipamento, ...p.itens].map((x, i) => <li key={i}>{x}</li>)}{p.itens_magicos.map(x => <li key={x}>✦ {x}</li>)}</ul></Bloco>
      {p.magias && <Bloco t={`Magias · ${p.magias.guia}`}><p className="mini"><b>Truques:</b> {p.magias.truques.join(", ")}<br /><b>Feitiços:</b> {p.magias.feiticos.join(", ")}<br /><b>Rituais:</b> {p.magias.rituais.join(", ")}</p></Bloco>}
      {p.aliados.length > 0 && <Bloco t="Aliados"><ul>{p.aliados.map(a => <li key={a.nome}><b>{a.nome}{a.quantidade > 1 ? ` ×${a.quantidade}` : ""}</b> — {a.stats}</li>)}</ul></Bloco>}
      <Bloco t="História" vazio={!p.historia.length}>
        {p.historia.map(h => (<div key={h.ficha_id} className="hist"><b>{h.ficha}: {h.titulo}</b>{h.com && <em> · Com: {h.com}</em>}
          {h.perguntas.filter(q => q.resposta).map(q => <div key={q.pergunta} className="resp">“{q.pergunta}” {q.resposta}</div>)}</div>))}
      </Bloco>
      {p.notas.length > 0 && <Bloco t="Notas"><ul>{p.notas.map((n, i) => <li key={i}>{n}</li>)}</ul></Bloco>}
      {riscados && <span />}
    </div>
  );
}

function Bloco({ t, children, vazio }: { t: string; children: React.ReactNode; vazio?: boolean }) {
  return <section className="bloco"><h4>{t}</h4>{vazio ? <p className="vazio">—</p> : children}</section>;
}
