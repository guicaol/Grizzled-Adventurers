import { useEffect, useMemo, useState } from "react";
import type { Conteudo, Escolha, Ficha, Snapshot } from "./types";
import { ESTADOS, faltando, resumo } from "./util";
import { FichaPersonagem } from "./FichaPersonagem";
import { Entradas } from "./Entradas";

type M = { enviar: (m: Record<string, unknown>) => void; erro: { mensagem: string; detalhes?: { mensagem: string }[] | null } | null; limparErro: () => void };
type Rascunho = { roll: number; variante_id: string; alvo: number | null; sub: Record<string, any> };

export function Mesa({ e, m, c }: { e: Snapshot; m: M; c: Conteudo; token: string }) {
  const mestre = e.voce.papel === "mestre";
  const meuId = e.voce.jogador_id;
  const eu = e.jogadores.find(j => j.id === meuId);
  const [aba, setAba] = useState<number | null>(meuId ?? e.jogadores[0]?.id ?? null);
  const personagem = aba !== null ? e.personagens[String(aba)] : null;
  return (
    <div className="mesa">
      <section className="col esq">
        <div className="topo"><b>Mesa {e.mesa.codigo}</b> · {ESTADOS[e.mesa.estado]}</div>
        {m.erro && <div className="erro" onClick={m.limparErro}>{m.erro.mensagem}{m.erro.detalhes?.map((d, i) => <div key={i}>• {d.mensagem}</div>)}</div>}
        {eu && <MinhaMao e={e} m={m} c={c} eu={eu.id} />}
        {mestre && <Mestre e={e} m={m} c={c} />}
      </section>
      <section className="col meio">
        <nav className="abas">{e.jogadores.map(j => <button key={j.id} className={aba === j.id ? "ativa" : ""} onClick={() => setAba(j.id)}>
          {j.personagem}{j.id === meuId ? " (você)" : ""}</button>)}</nav>
        {personagem && <FichaPersonagem p={personagem} />}
      </section>
      <section className="col dir">
        <h3>Andamento</h3>
        <ul className="status">{e.jogadores.map(j => <li key={j.id}><b>{j.nome}</b> {j.conectado ? "●" : "○"}<br />
          <small>{j.na_mao ? `Com: ${nomeFicha(c, j.na_mao)}` : "Esperando ficha"}{j.fila.length ? ` · fila: ${j.fila.length}` : ""}</small></li>)}</ul>
        <h3>Histórico</h3>
        <ul className="feed">{[...e.eventos].reverse().map(ev => <li key={ev.id}>{ev.texto}</li>)}</ul>
      </section>
    </div>
  );
}

const nomeFicha = (c: Conteudo, id: string) => c.fichas.find(f => f.id === id)?.nome ?? (id === "classe" ? "Escolhas de nível" : id);

function MinhaMao({ e, m, c, eu }: { e: Snapshot; m: M; c: Conteudo; eu: number }) {
  const j = e.jogadores.find(x => x.id === eu)!;
  const reabertas = [...new Set(e.escolhas.filter(x => x.jogador_id === eu && x.reaberta && !x.confirmada).map(x => x.ficha_id))];
  const alvos = [...(j.na_mao ? [j.na_mao] : []), ...reabertas.filter(f => f !== j.na_mao)];
  const p = e.personagens[String(eu)];
  const pend = p.pendencias_classe;
  const precisaClasse = e.mesa.estado === "exclusivas" && pend.taticas + pend.armas_extra + pend.pericias > 0;
  return (
    <div>
      {alvos.map(fid => <FichaMao key={fid} e={e} m={m} c={c} eu={eu} ficha={c.fichas.find(f => f.id === fid)!} />)}
      {precisaClasse && <FormClasse m={m} c={c} pend={pend} classe={p.classe} />}
      {!alvos.length && !precisaClasse && <div className="cartao"><h3>Aguardando</h3><p>{e.mesa.estado === "esteira" ? "Nenhuma ficha na sua mão agora. Quando chegar uma, ela aparece aqui." : "Suas escolhas estão completas. Aguarde o mestre finalizar."}</p>
        {j.fila.length > 0 && <p className="mini">Próximas: {j.fila.map(f => nomeFicha(c, f)).join(", ")}</p>}</div>}
    </div>
  );
}

function FichaMao({ e, m, c, eu, ficha }: { e: Snapshot; m: M; c: Conteudo; eu: number; ficha: Ficha }) {
  const j = e.jogadores.find(x => x.id === eu)!;
  const slots = ficha.id === "equipamento" ? j.slots_equipamento : 1;
  const classe = e.personagens[String(eu)].classe;
  const existentes = e.escolhas.filter(x => x.jogador_id === eu && x.ficha_id === ficha.id);
  const [slot, setSlot] = useState(0);
  const [rasc, setRasc] = useState<Record<number, Rascunho | null>>({});
  useEffect(() => { // carrega rascunhos já salvos no servidor
    const novo: Record<number, Rascunho | null> = {};
    existentes.forEach(x => { novo[x.slot] = { roll: x.linha_roll, variante_id: x.variante_id, alvo: x.alvo_jogador_id, sub: x.subescolhas }; });
    setRasc(r => ({ ...novo, ...r }));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ficha.id]);
  const atual = rasc[slot] ?? null;
  const linha = atual ? ficha.linhas.find(l => l.roll === atual.roll) : undefined;
  const variante = linha?.variants.find(v => v.id === atual?.variante_id);
  const liberada = e.liberacoes.some(l => l.jogador_id === eu && l.ficha_id === ficha.id && !l.usada)
    || existentes.some(x => x.slot === slot && x.dado_id === null && ficha.dado !== "nenhum");
  const dadoLivre = (roll: number) => j.dados.find(d => d.tipo === ficha.dado && d.valor === roll && (d.gasto_em === null || existentes.some(x => x.slot === slot && x.id === d.gasto_em)));
  const bloqueio = (roll: number, vid: string) => e.bloqueios.find(b => b.ficha_id === ficha.id && b.roll === roll && b.variante_id === vid)?.motivo;
  const ocupada = (roll: number) => { const o = e.ocupadas[ficha.id]?.[String(roll)]; return o !== undefined && !(slot === 0 && o === eu) ? o : undefined; };
  const disponivel = (roll: number) => ficha.dado === "nenhum" ? ocupada(roll) === undefined : (liberada || !!dadoLivre(roll));
  const outros = e.jogadores.filter(x => x.id !== eu);
  const perguntas = e.perguntas.filter(p => p.ficha_id === ficha.id);
  const [resp, setResp] = useState<Record<number, string>>({});
  const respostaSalva = (pid: number) => e.respostas.find(r => r.pergunta_id === pid && r.jogador_id === eu)?.texto ?? "";

  const escolher = (roll: number) => {
    const l = ficha.linhas.find(x => x.roll === roll)!;
    setRasc(r => ({ ...r, [slot]: { roll, variante_id: l.variants[0].id, alvo: null, sub: {} } }));
  };
  const set = (id: string, v: any) => setRasc(r => ({ ...r, [slot]: { ...r[slot]!, sub: { ...r[slot]!.sub, [id]: v } } }));
  const msgEscolha = (s: number) => {
    const r = rasc[s]; if (!r) return null;
    const dado = ficha.dado !== "nenhum" ? j.dados.find(d => d.tipo === ficha.dado && d.valor === r.roll && (d.gasto_em === null || existentes.some(x => x.slot === s && x.id === d.gasto_em))) : undefined;
    const usaLiberacao = ficha.dado !== "nenhum" && !dado;
    return { acao: "escolher", ficha_id: ficha.id, slot: s, roll: r.roll, variante_id: r.variante_id, dado_id: usaLiberacao ? null : dado?.id ?? null, alvo: r.alvo, subescolhas: r.sub };
  };
  const completo = (s: number) => {
    const r = rasc[s]; if (!r) return false;
    const l = ficha.linhas.find(x => x.roll === r.roll); const v = l?.variants.find(x => x.id === r.variante_id);
    if (!v) return false;
    if (ficha.compartilhada_com && r.alvo === null) return false;
    return faltando(v.effects, r.sub).length === 0 && faltando(l!.cross_effects ?? [], r.sub).length === 0;
  };
  const ok = Array.from({ length: slots }, (_, s) => s).every(completo)
    && perguntas.every(p => (resp[p.id] ?? respostaSalva(p.id)).trim());
  const confirmar = () => {
    perguntas.forEach(p => { const t = resp[p.id] ?? respostaSalva(p.id); if (t.trim()) m.enviar({ acao: "responder", pergunta_id: p.id, texto: t }); });
    for (let s = 0; s < slots; s++) { const msg = msgEscolha(s); if (msg) m.enviar(msg); }
    m.enviar({ acao: "confirmar", ficha_id: ficha.id });
    setRasc({});
  };
  const jaConfirmada = (x: Escolha) => x.confirmada;
  if (existentes.length && existentes.every(jaConfirmada)) return null;

  return (
    <div className="cartao mao">
      <h3>{ficha.nome}</h3><p className="mini">{ficha.subtitulo}</p>
      {slots > 1 && <div className="abas pequenas">{Array.from({ length: slots }, (_, s) => <button key={s} className={slot === s ? "ativa" : ""} onClick={() => setSlot(s)}>Pacote {s + 1}{completo(s) ? " ✔" : ""}</button>)}</div>}
      {liberada && ficha.dado !== "nenhum" && <p className="mini">O mestre liberou uma escolha livre: qualquer linha vale.</p>}
      <ul className="linhas">
        {ficha.linhas.map(l => {
          const livre = disponivel(l.roll);
          const sel = atual?.roll === l.roll;
          const oc = ocupada(l.roll);
          return (
            <li key={l.roll} className={(sel ? "sel " : "") + (livre ? "" : "apagada")}>
              <button className="cab" disabled={!livre} onClick={() => escolher(l.roll)}>
                <span className="n">{ficha.dado === "nenhum" ? l.roll : l.roll}</span><span><b>{l.title}</b><br /><small>{l.text || resumo(l.variants[0].effects)}</small></span></button>
              {oc !== undefined && <small className="mini">Já escolhida por {e.jogadores.find(x => x.id === oc)?.nome}.</small>}
              {sel && <div className="detalhe">
                {l.variants.length > 1 && l.variants.map(v => { const b = bloqueio(l.roll, v.id); return (
                  <label key={v.id} className={"var" + (b ? " apagada" : "")}><input type="radio" disabled={!!b} checked={atual!.variante_id === v.id}
                    onChange={() => setRasc(r => ({ ...r, [slot]: { ...r[slot]!, variante_id: v.id, sub: {} } }))} /> {v.rotulo ?? resumo(v.effects)}{b && <small> — {b}</small>}</label>); })}
                {variante && <Entradas efeitos={[...variante.effects, ...(l.cross_effects ?? [])]} sub={atual!.sub} set={set} c={c} classe={classe} />}
                {ficha.compartilhada_com && <label className="entrada">Com quem?<select value={atual!.alvo ?? ""} onChange={ev => setRasc(r => ({ ...r, [slot]: { ...r[slot]!, alvo: ev.target.value ? Number(ev.target.value) : null } }))}>
                  <option value="">— escolha —</option>{outros.map(o => <option key={o.id} value={o.id}>{o.nome}</option>)}</select></label>}
                {l.cross_effects?.length > 0 && <p className="mini">Efeito no outro jogador: {resumo(l.cross_effects)}</p>}
              </div>}
            </li>);
        })}
      </ul>
      {perguntas.map(p => <label key={p.id} className="entrada pergunta">{p.texto}{p.do_livro ? "" : " (do mestre)"}
        <input value={resp[p.id] ?? respostaSalva(p.id)} maxLength={500} onChange={ev => setResp(r => ({ ...r, [p.id]: ev.target.value }))} /></label>)}
      <button className="primario" disabled={!ok} onClick={confirmar}>OK, passar a ficha</button>
    </div>
  );
}

function FormClasse({ m, c, pend, classe }: { m: M; c: Conteudo; pend: { taticas: number; armas_extra: number; pericias: number }; classe: string | null }) {
  const [t, setT] = useState<string[]>(Array(pend.taticas).fill(""));
  const [a, setA] = useState<string[]>(Array(pend.armas_extra).fill(""));
  const [p, setP] = useState<string[]>(Array(pend.pericias).fill(""));
  useEffect(() => { setT(Array(pend.taticas).fill("")); setA(Array(pend.armas_extra).fill("")); setP(Array(pend.pericias).fill("")); }, [pend.taticas, pend.armas_extra, pend.pericias]);
  const ok = [...t, ...a].every(Boolean) && p.every(x => x.trim());
  const lista = (v: string[], set: (x: string[]) => void, i: number, ops: [string, string][]) => (
    <select key={i} value={v[i]} onChange={ev => set(v.map((x, k) => k === i ? ev.target.value : x))}><option value="">— escolha —</option>{ops.map(([id, n]) => <option key={id} value={id}>{n}</option>)}</select>);
  return (
    <div className="cartao">
      <h3>Escolhas de nível{classe ? ` · ${c.classes[classe]?.nome}` : ""}</h3>
      {pend.taticas > 0 && <fieldset className="entrada"><legend>Táticas ({pend.taticas})</legend>{t.map((_, i) => lista(t, setT, i, Object.entries(c.taticas).map(([id, x]) => [id, `${id} — ${x.descricao}`])))}</fieldset>}
      {pend.armas_extra > 0 && <fieldset className="entrada"><legend>Especialização extra em arma ({pend.armas_extra})</legend>{a.map((_, i) => lista(a, setA, i, Object.entries(c.armas).map(([id, x]) => [id, x.nome])))}</fieldset>}
      {pend.pericias > 0 && <fieldset className="entrada"><legend>Perícias ({pend.pericias}): nova ou melhorar uma em +2</legend>{p.map((v, i) => <input key={i} value={v} maxLength={60} onChange={ev => setP(p.map((x, k) => k === i ? ev.target.value : x))} />)}</fieldset>}
      <button className="primario" disabled={!ok} onClick={() => m.enviar({ acao: "definir_classe", subescolhas: { taticas: t, armas_extra: a, pericias: p } })}>Confirmar escolhas</button>
    </div>
  );
}

const CAMPOS: [string, string][] = [["nome_personagem", "Nome"], ["classe", "Classe"], ["xp", "XP"], ["FOR", "FOR"], ["DES", "DES"], ["CON", "CON"], ["INT", "INT"], ["SAB", "SAB"], ["CAR", "CAR"], ["pv", "PV"], ["ca", "CA"], ["sorte", "Sorte"]];

function Mestre({ e, m, c }: { e: Snapshot; m: M; c: Conteudo }) {
  const [jid, setJid] = useState<number>(e.jogadores[0]?.id ?? 0);
  const [fid, setFid] = useState("juventude");
  const [campo, setCampo] = useState("nome_personagem");
  const [valor, setValor] = useState("");
  const [pf, setPf] = useState("juventude");
  const [pt, setPt] = useState("");
  const fichas = useMemo(() => c.fichas.map(f => [f.id, f.nome] as const), [c]);
  const outras = [...fichas, ["classe", "Escolhas de nível"] as const];
  return (
    <div className="cartao mestre">
      <h3>Controles do mestre</h3>
      {e.avisos?.map(a => <div key={a} className="aviso">⚠ {a}</div>)}
      <label>Jogador<select value={jid} onChange={ev => setJid(Number(ev.target.value))}>{e.jogadores.map(j => <option key={j.id} value={j.id}>{j.nome}</option>)}</select></label>
      <div className="linha"><select value={fid} onChange={ev => setFid(ev.target.value)}>{outras.map(([id, n]) => <option key={id} value={id}>{n}</option>)}</select>
        <button onClick={() => m.enviar({ acao: "liberar_escolha", jogador_id: jid, ficha_id: fid })}>Liberar escolha livre</button>
        <button onClick={() => confirm("Reabrir esta ficha para o jogador?") && m.enviar({ acao: "reabrir", jogador_id: jid, ficha_id: fid })}>Reabrir</button></div>
      <div className="linha"><select value={campo} onChange={ev => setCampo(ev.target.value)}>{CAMPOS.map(([id, n]) => <option key={id} value={id}>{n}</option>)}</select>
        <input value={valor} onChange={ev => setValor(ev.target.value)} placeholder="valor (vazio remove)" />
        <button onClick={() => { m.enviar({ acao: "corrigir", jogador_id: jid, campo, valor }); setValor(""); }}>Corrigir</button></div>
      <div className="linha"><select value={pf} onChange={ev => setPf(ev.target.value)}>{fichas.filter(([id]) => c.fichas.find(f => f.id === id && !f.exclusiva)).map(([id, n]) => <option key={id} value={id}>{n}</option>)}</select>
        <input value={pt} onChange={ev => setPt(ev.target.value)} placeholder="Nova pergunta" maxLength={300} />
        <button disabled={!pt.trim()} onClick={() => { m.enviar({ acao: "criar_pergunta", ficha_id: pf, texto: pt }); setPt(""); }}>Adicionar</button></div>
      {e.mesa.estado === "exclusivas" && <>
        {e.pendencias_finalizar?.map(p => <div key={p} className="mini">Pendente: {p}</div>)}
        <button className="primario" disabled={!e.pode_finalizar} onClick={() => confirm("Finalizar a mesa e liberar os PDFs?") && m.enviar({ acao: "finalizar" })}>Finalizar mesa</button></>}
    </div>
  );
}
