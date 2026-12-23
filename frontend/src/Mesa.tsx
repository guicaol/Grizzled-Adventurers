import { useEffect, useMemo, useState } from "react";
import type { Conteudo, Efeito, Escolha, Ficha, Snapshot } from "./types";
import { ESTADOS, faltando, listarPericias, OUTRA, resumo, rotuloEfeito } from "./util";
import { FichaPersonagem } from "./FichaPersonagem";
import { Entradas } from "./Entradas";
import { Arte } from "./Arte";
import { Logo } from "./Tema";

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
        <div className="topo"><Logo /><span><b>Mesa {e.mesa.codigo}</b> · {ESTADOS[e.mesa.estado]}</span></div>
        {m.erro && <div className="erro" onClick={m.limparErro}>{m.erro.mensagem}{m.erro.detalhes?.map((d, i) => <div key={i}>• {d.mensagem}</div>)}</div>}
        {eu && <MinhaMao e={e} m={m} c={c} eu={eu.id} />}
        {mestre && <Mestre e={e} m={m} c={c} />}
      </section>
      <section className="col meio">
        <nav className="abas">{e.jogadores.map(j => <button key={j.id} className={aba === j.id ? "ativa" : ""} onClick={() => setAba(j.id)}>
          {j.personagem_nomeado ? j.personagem : j.nome}{j.id === meuId ? " (você)" : ""}</button>)}</nav>
        {personagem && <FichaPersonagem p={personagem} />}
      </section>
      <section className="col dir">
        <h3>Andamento</h3>
        <ul className="status">{e.jogadores.map(j => <li key={j.id}><b>{j.nome}</b> {j.conectado ? "●" : "○"}<br />
          <small>{j.na_mao ? `Com: ${nomeFicha(c, j.na_mao)}` : esperando(e, c, j.id) ?? "Aguardando a próxima ficha"}{j.fila.length > 1 ? ` (mais ${j.fila.length - 1} na fila)` : ""}</small></li>)}</ul>
        <h3>Histórico</h3>
        <ul className="feed">{[...e.eventos].reverse().map(ev => <li key={ev.id}>{ev.texto}</li>)}</ul>
      </section>
    </div>
  );
}

/** Jogador que já confirmou a ficha e espera o próximo assento ficar livre para passá-la. */
const esperando = (e: Snapshot, c: Conteudo, jid: number) => {
  const f = Object.entries(e.posse).find(([, p]) => p.jogador_id === jid && p.situacao === "passando")?.[0];
  return f ? `Pronto — esperando o próximo jogador para passar “${nomeFicha(c, f)}”` : null;
};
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
      {!alvos.length && !precisaClasse && e.mesa.estado === "exclusivas" && <NomePersonagem m={m} jogador={j.nome} nomeado={p.personagem_nomeado} atual={p.personagem_nomeado ? p.nome_personagem : ""} />}
      {!alvos.length && !precisaClasse && e.mesa.estado === "esteira" && <div className="cartao"><h3>Aguardando</h3><p>{esperando(e, c, eu) ?? "Nenhuma ficha com você agora. Quando chegar sua vez, ela aparece aqui."}</p>
        {j.fila.length > 0 && <p className="mini">Próximas: {j.fila.map(f => nomeFicha(c, f)).join(", ")}</p>}</div>}
    </div>
  );
}

/** Último passo da criação: o nome do personagem (o nome do jogador é outro, dado ao entrar na mesa). */
function NomePersonagem({ m, jogador, nomeado, atual }: { m: M; jogador: string; nomeado: boolean; atual: string }) {
  const [nome, setNome] = useState(atual);
  const [editando, setEditando] = useState(!nomeado);
  useEffect(() => { setNome(atual); setEditando(!nomeado); }, [atual, nomeado]);
  const salvar = () => { if (nome.trim()) { m.enviar({ acao: "definir_personagem", nome: nome.trim() }); setEditando(false); } };
  if (!editando) return (
    <div className="cartao nome-final">
      <p className="mini">Seu personagem</p>
      <h2>{atual}</h2>
      <p>Seu personagem está pronto! Aguarde o mestre finalizar a mesa.</p>
      <button className="mini" onClick={() => setEditando(true)}>Trocar nome</button>
    </div>);
  return (
    <div className="cartao nome-final">
      <p className="mini">Último passo</p>
      <h2>Qual é o nome do seu personagem?</h2>
      <p>Suas escolhas estão feitas. {jogador} é o seu nome de jogador; agora dê um nome a quem você criou.</p>
      <label>Nome do personagem<input value={nome} maxLength={40} autoFocus placeholder="Ex.: Brom, o Grisalho" onChange={ev => setNome(ev.target.value)} onKeyDown={ev => ev.key === "Enter" && salvar()} /></label>
      <div className="acao-fixa estatica">
        <span className={"falta" + (nome.trim() ? " pronto" : "")}>{nome.trim() ? "Tudo pronto." : "Escreva um nome."}</span>
        {nomeado && <button onClick={() => { setNome(atual); setEditando(false); }}>Cancelar</button>}
        <button className="primario" disabled={!nome.trim()} onClick={salvar}>Salvar nome</button>
      </div>
    </div>);
}

/** O que a carta dá (atributos, perícias, itens…), para dar para ler a opção inteira sem abri-la. */
export function EfeitosCarta({ l }: { l: Ficha["linhas"][number] }) {
  // "Escolha uma perícia" passa a listar as opções: "Escolha uma perícia: Fazendeiro ou Lidar Com Animais"
  const um = (x: Efeito) => rotuloEfeito(x).replace(/^Perícia: |^Tática: /, "");
  const rotulo = (x: Efeito) => x.type === "choose" && Array.isArray(x.options) && x.options.length
    ? `${x.label ?? "Escolha"}: ${x.options.map(um).join(" ou ")}` : rotuloEfeito(x);
  const chips = (efs: Efeito[]) => efs.filter(x => x.type !== "note" && x.type !== "equipment_package").map(rotulo).filter(Boolean);
  const lista = l.variants.map(v => ({ id: v.id, rotulo: l.variants.length > 1 ? v.rotulo : null, itens: chips(v.effects) })).filter(v => v.itens.length);
  if (!lista.length) return null;
  return <span className="efeitos">{lista.map(v => <span key={v.id} className="efvar">{v.rotulo && <em>{v.rotulo}</em>}{v.itens.map((t, i) => <i key={i}>{t}</i>)}</span>)}</span>;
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
  // a mesma lista serve para todas as escolhas: cada linha escolhida pertence a um "slot" (1º ou 2º pacote)
  const slotDe = (roll: number) => { for (let s = 0; s < slots; s++) if (rasc[s]?.roll === roll) return s; return undefined; };
  const bloqueio = (roll: number, vid: string) => e.bloqueios.find(b => b.ficha_id === ficha.id && b.roll === roll && b.variante_id === vid)?.motivo;
  // ficha exclusiva: opção que outro jogador já pegou não pode ser pega de novo
  const ocupada = (roll: number) => { const o = e.ocupadas[ficha.id]?.[String(roll)]; return o !== undefined && o !== eu ? o : undefined; };
  // a escolha é livre por padrão: só as regras do jogo bloqueiam (opção já pega em ficha exclusiva; variante bloqueada fica no detalhe)
  const disponivel = (roll: number) => ocupada(roll) === undefined;
  const cheia = Array.from({ length: slots }, (_, s) => s).every(s => rasc[s]);
  const outros = e.jogadores.filter(x => x.id !== eu);
  // "esquerda"/"direita" seguem a ordem da mesa (sentido horário: o próximo assento fica à sua esquerda), igual ao cálculo do servidor
  const vizinho = (lado: string) => {
    const ord = [...e.jogadores].sort((a, b) => a.assento - b.assento), i = ord.findIndex(x => x.id === eu);
    if (ord.length < 2 || i < 0) return null;
    return ord[(i + (lado === "esquerda" ? 1 : -1) + ord.length) % ord.length];
  };
  const perguntas = e.perguntas.filter(p => p.ficha_id === ficha.id);
  const [resp, setResp] = useState<Record<number, string>>({});
  const respostaSalva = (pid: number) => e.respostas.find(r => r.pergunta_id === pid && r.jogador_id === eu)?.texto ?? "";

  const escolher = (roll: number) => {
    if (slotDe(roll) !== undefined) return;  // já escolhida: os detalhes já estão abertos
    const l = ficha.linhas.find(x => x.roll === roll)!;
    const alvo = Array.from({ length: slots }, (_, s) => s).find(s => !rasc[s]) ?? slot;  // 1º espaço vazio; se cheio, troca a escolha atual
    setSlot(alvo);
    setRasc(r => ({ ...r, [alvo]: { roll, variante_id: l.variants[0].id, alvo: null, sub: {} } }));
  };
  const set = (s: number, id: string, v: any) => setRasc(r => ({ ...r, [s]: { ...r[s]!, sub: { ...r[s]!.sub, [id]: v } } }));
  const msgEscolha = (s: number) => {
    const r = rasc[s]; if (!r) return null;
    return { acao: "escolher", ficha_id: ficha.id, slot: s, roll: r.roll, variante_id: r.variante_id, dado_id: null, alvo: r.alvo, subescolhas: r.sub };
  };
  const completo = (s: number) => {
    const r = rasc[s]; if (!r) return false;
    const l = ficha.linhas.find(x => x.roll === r.roll); const v = l?.variants.find(x => x.id === r.variante_id);
    if (!v) return false;
    if (ficha.compartilhada_com === "qualquer_outro" && r.alvo === null) return false;
    return faltando(v.effects, r.sub).length === 0 && faltando(l!.cross_effects ?? [], r.sub).length === 0;
  };
  const ok = Array.from({ length: slots }, (_, s) => s).every(completo)
    && perguntas.every(p => (resp[p.id] ?? respostaSalva(p.id)).trim());
  // o que ainda impede o OK, mostrado ao lado do botão
  const faltaMsg = (() => {
    const todas = Array.from({ length: slots }, (_, k) => k), feitas = todas.filter(k => rasc[k]).length;
    if (feitas < slots) return slots > 1 ? `Escolha mais ${slots - feitas} ${slots - feitas > 1 ? "opções" : "opção"}.` : "Escolha uma opção.";
    if (!todas.every(completo)) return "Complete os campos da opção escolhida.";
    if (!perguntas.every(p => (resp[p.id] ?? respostaSalva(p.id)).trim())) return "Responda à pergunta.";
    return null;
  })();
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
      {slots > 1 && <p className="mini">Você tem direito a {slots} escolhas desta ficha ({Array.from({ length: slots }, (_, k) => k).filter(k => rasc[k]).length}/{slots}). Clique nas opções livres para escolher{cheia ? "; para trocar, desfaça uma escolha ou clique em outra opção livre." : "."}</p>}
      <ul className="linhas">
        {ficha.linhas.map(l => {
          const livre = disponivel(l.roll);
          const sl = slotDe(l.roll);
          const sel = sl !== undefined;
          const atual = sel ? rasc[sl!]! : null;
          const variante = atual ? l.variants.find(v => v.id === atual.variante_id) : undefined;
          const oc = ocupada(l.roll);
          // dois motivos diferentes: já pega por outro jogador (riscada) x sem dado com esse valor (só esmaecida)
          const estado = sel ? "sel" : oc !== undefined ? "pega" : livre ? "livre" : "semdado";
          return (
            <li key={l.roll} className={estado}>
              <button className="cab" data-ficha={ficha.id} data-longo={l.title.length > 40 ? "2" : l.title.length > 30 ? "1" : undefined} data-tipo={ficha.nome} data-cod={`${ficha.id.slice(0, 3).toUpperCase()}-${String(l.roll).padStart(2, "0")}`} disabled={!livre && !sel} onClick={() => escolher(l.roll)}>
                <span className="n">{l.roll}</span><Arte ficha={ficha.id} roll={l.roll} /><span className="txt"><b>{l.title}</b><br /><small>{l.text && <span className="historia">{l.text}</span>}<EfeitosCarta l={l} /></small></span>{estado === "livre" && <span className="selo">Disponível</span>}{sel && <span className="selo escolhida">Escolhida</span>}</button>
              {oc !== undefined && <small className="mini motivo">Já escolhida por {e.jogadores.find(x => x.id === oc)?.nome}.</small>}
              {sel && <div className="detalhe">
                {l.variants.length > 1 && l.variants.map(v => { const b = bloqueio(l.roll, v.id); return (
                  <label key={v.id} className={"var" + (b ? " apagada" : "")}><input type="radio" disabled={!!b} checked={atual!.variante_id === v.id}
                    onChange={() => setRasc(r => ({ ...r, [sl!]: { ...r[sl!]!, variante_id: v.id, sub: {} } }))} /> {v.rotulo ?? resumo(v.effects)}{b && <small> — {b}</small>}</label>); })}
                {variante && <Entradas efeitos={[...variante.effects, ...(l.cross_effects ?? [])]} sub={atual!.sub} set={(id, v) => set(sl!, id, v)} c={c} classe={classe} />}
                {(ficha.compartilhada_com === "esquerda" || ficha.compartilhada_com === "direita") && <p className="entrada">O jogador à sua {ficha.compartilhada_com}: <b>{vizinho(ficha.compartilhada_com)?.nome ?? "—"}</b> <span className="mini">(definido pela ordem da mesa)</span></p>}
                {ficha.compartilhada_com === "qualquer_outro" && <label className="entrada">Com quem?<select value={atual!.alvo ?? ""} onChange={ev => setRasc(r => ({ ...r, [sl!]: { ...r[sl!]!, alvo: ev.target.value ? Number(ev.target.value) : null } }))}>
                  <option value="">— escolha —</option>{outros.map(o => <option key={o.id} value={o.id}>{o.nome}</option>)}</select></label>}
                {l.cross_effects?.length > 0 && <p className="mini">Efeito no outro jogador{ficha.compartilhada_com === "esquerda" || ficha.compartilhada_com === "direita" ? ` (${vizinho(ficha.compartilhada_com)?.nome ?? "?"})` : ""}: {resumo(l.cross_effects)}</p>}
                {slots > 1 && <button className="mini" onClick={() => setRasc(r => ({ ...r, [sl!]: null }))}>Desfazer esta escolha</button>}
              </div>}
            </li>);
        })}
      </ul>
      {perguntas.map(p => <label key={p.id} className="entrada pergunta">{p.texto}{p.do_livro ? "" : " (do mestre)"}
        <input value={resp[p.id] ?? respostaSalva(p.id)} maxLength={500} onChange={ev => setResp(r => ({ ...r, [p.id]: ev.target.value }))} /></label>)}
      <div className="acao-fixa">
        <span className={"falta" + (faltaMsg ? "" : " pronto")}>{faltaMsg ?? "Tudo pronto."}</span>
        <button className="primario" disabled={!ok} onClick={confirmar}>Confirmar e passar a ficha</button>
      </div>
    </div>
  );
}

function FormClasse({ m, c, pend, classe }: { m: M; c: Conteudo; pend: { taticas: number; armas_extra: number; pericias: number }; classe: string | null }) {
  const [t, setT] = useState<string[]>(Array(pend.taticas).fill(""));
  const [a, setA] = useState<string[]>(Array(pend.armas_extra).fill(""));
  const [p, setP] = useState<string[]>(Array(pend.pericias).fill(""));
  useEffect(() => { setT(Array(pend.taticas).fill("")); setA(Array(pend.armas_extra).fill("")); setP(Array(pend.pericias).fill("")); }, [pend.taticas, pend.armas_extra, pend.pericias]);
  const periciasConhecidas = useMemo(() => listarPericias(c), [c]);
  const ok = [...t, ...a].every(Boolean) && p.every(x => x.trim() && x !== OUTRA);
  const lista = (v: string[], set: (x: string[]) => void, i: number, ops: [string, string][]) => (
    <select key={i} value={v[i]} onChange={ev => set(v.map((x, k) => k === i ? ev.target.value : x))}><option value="">— escolha —</option>{ops.map(([id, n]) => <option key={id} value={id}>{n}</option>)}</select>);
  return (
    <div className="cartao">
      <h3>Escolhas de nível{classe ? ` · ${c.classes[classe]?.nome}` : ""}</h3>
      {pend.taticas > 0 && <fieldset className="entrada"><legend>Táticas ({pend.taticas})</legend>{t.map((_, i) => lista(t, setT, i, Object.entries(c.taticas).map(([id, x]) => [id, `${id} — ${x.descricao}`])))}</fieldset>}
      {pend.armas_extra > 0 && <fieldset className="entrada"><legend>Especialização extra em arma ({pend.armas_extra})</legend>{a.map((_, i) => lista(a, setA, i, Object.entries(c.armas).map(([id, x]) => [id, x.nome])))}</fieldset>}
      {pend.pericias > 0 && <fieldset className="entrada"><legend>Perícias ({pend.pericias}): nova ou melhorar uma em +2</legend>{p.map((v, i) => {
        const outra = v === OUTRA || (v !== "" && !periciasConhecidas.includes(v));
        const setI = (x: string) => setP(p.map((y, k) => k === i ? x : y));
        return <span key={i}>
          <select value={outra ? OUTRA : v} onChange={ev => setI(ev.target.value)}><option value="">— escolha —</option>{periciasConhecidas.map(n => <option key={n} value={n}>{n}</option>)}<option value={OUTRA}>Outra… (digitar)</option></select>
          {outra && <input placeholder="Nome da perícia" value={v === OUTRA ? "" : v} maxLength={60} onChange={ev => setI(ev.target.value || OUTRA)} />}
        </span>;
      })}</fieldset>}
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
  const [pedir, setPedir] = useState<"reabrir" | "finalizar" | null>(null);  // confirmação na tela (confirm() é bloqueado em alguns navegadores)
  const fichas = useMemo(() => c.fichas.map(f => [f.id, f.nome] as const), [c]);
  const outras = [...fichas, ["classe", "Escolhas de nível"] as const];
  return (
    <div className="cartao mestre">
      <h3>Controles do mestre</h3>
      {e.avisos?.map(a => <div key={a} className="aviso">⚠ {a}</div>)}
      <label>Jogador<select value={jid} onChange={ev => setJid(Number(ev.target.value))}>{e.jogadores.map(j => <option key={j.id} value={j.id}>{j.nome}</option>)}</select></label>
      <div className="linha"><select value={fid} onChange={ev => setFid(ev.target.value)}>{outras.map(([id, n]) => <option key={id} value={id}>{n}</option>)}</select>
        {pedir === "reabrir"
          ? <><span>Reabrir “{outras.find(([id]) => id === fid)?.[1]}” de {e.jogadores.find(x => x.id === jid)?.nome}? Poderá refazer essa escolha.</span>
              <button className="primario" onClick={() => { m.enviar({ acao: "reabrir", jogador_id: jid, ficha_id: fid }); setPedir(null); }}>Reabrir ficha</button><button onClick={() => setPedir(null)}>Voltar</button></>
          : <button onClick={() => setPedir("reabrir")}>Reabrir ficha</button>}</div>
      <div className="linha"><select value={campo} onChange={ev => setCampo(ev.target.value)}>{CAMPOS.map(([id, n]) => <option key={id} value={id}>{n}</option>)}</select>
        <input value={valor} onChange={ev => setValor(ev.target.value)} placeholder="Novo valor" title="Deixe vazio para desfazer a correção" />
        <button onClick={() => { m.enviar({ acao: "corrigir", jogador_id: jid, campo, valor }); setValor(""); }}>Corrigir</button></div>
      <div className="linha"><select value={pf} onChange={ev => setPf(ev.target.value)}>{fichas.filter(([id]) => c.fichas.find(f => f.id === id && !f.exclusiva)).map(([id, n]) => <option key={id} value={id}>{n}</option>)}</select>
        <input value={pt} onChange={ev => setPt(ev.target.value)} placeholder="Nova pergunta" maxLength={300} />
        <button disabled={!pt.trim()} onClick={() => { m.enviar({ acao: "criar_pergunta", ficha_id: pf, texto: pt }); setPt(""); }}>Adicionar</button></div>
      {e.mesa.estado === "exclusivas" && <>
        {e.pendencias_finalizar?.map(p => <div key={p} className="mini">Pendente: {p}</div>)}
        {pedir === "finalizar"
          ? <div className="linha"><span><b>Finalizar a mesa?</b> Os PDFs serão liberados e ninguém poderá mais mudar as escolhas.</span><button className="primario" onClick={() => { m.enviar({ acao: "finalizar" }); setPedir(null); }}>Finalizar mesa</button><button onClick={() => setPedir(null)}>Voltar</button></div>
          : <button className="primario" disabled={!e.pode_finalizar} onClick={() => setPedir("finalizar")}>Finalizar mesa</button>}</>}
    </div>
  );
}
