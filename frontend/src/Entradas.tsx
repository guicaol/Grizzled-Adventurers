import type { Conteudo, Efeito } from "./types";
import { armasFiltradas, rotuloEfeito } from "./util";

type Props = { efeitos: Efeito[]; sub: Record<string, any>; set: (id: string, v: any) => void; c: Conteudo; classe: string | null };

/** Desenha as subescolhas de uma variante (choose, texto livre, arma, armadura). */
export function Entradas({ efeitos, sub, set, c, classe }: Props) {
  return <>{efeitos.map((e, i) => <Entrada key={e.id ?? i} e={e} sub={sub} set={set} c={c} classe={classe} />)}</>;
}

function Entrada({ e, sub, set, c, classe }: { e: Efeito } & Omit<Props, "efeitos">) {
  if (e.type === "group") return <Entradas efeitos={e.effects} sub={sub} set={set} c={c} classe={classe} />;
  if (e.type === "choose") {
    const sel: number[] = sub[e.id!] ?? [];
    const alternar = (i: number) => {
      if (e.count === 1) { set(e.id!, [i]); return; }
      const nova = sel.includes(i) ? sel.filter(x => x !== i) : [...sel, i].slice(-e.count);
      set(e.id!, nova.sort((a, b) => a - b));
    };
    return (
      <fieldset className="entrada"><legend>{e.label}{e.count > 1 ? ` (${sel.length}/${e.count})` : ""}</legend>
        {e.options.map((o: Efeito, i: number) => (
          <div key={i}><label><input type={e.count === 1 ? "radio" : "checkbox"} checked={sel.includes(i)} onChange={() => alternar(i)} /> {rotuloEfeito(o)}</label>
            {sel.includes(i) && ["free_text", "choose_weapon", "choose_armor"].includes(o.type) && <div className="aninhada"><Entrada e={o} sub={sub} set={set} c={c} classe={classe} /></div>}
            {sel.includes(i) && o.type === "group" && <div className="aninhada"><Entradas efeitos={o.effects} sub={sub} set={set} c={c} classe={classe} /></div>}</div>))}
      </fieldset>);
  }
  if (e.type === "free_text")
    return <label className="entrada">{e.label}<input value={sub[e.id!] ?? ""} maxLength={200} onChange={ev => set(e.id!, ev.target.value)} placeholder="Escreva aqui" /></label>;
  if (e.type === "choose_weapon") {
    const mx = e.max ?? 1, sel: string[] = sub[e.id!] ?? [];
    const lista = armasFiltradas(c, e.filtro ?? "todas");
    if (mx === 1)
      return <label className="entrada">{e.label}<select value={sel[0] ?? ""} onChange={ev => set(e.id!, ev.target.value ? [ev.target.value] : [])}>
        <option value="">— escolha —</option>{lista.map(([id, a]) => <option key={id} value={id}>{a.nome} ({a.dado})</option>)}</select></label>;
    return <fieldset className="entrada"><legend>{e.label} ({sel.length}/{mx})</legend>
      {lista.map(([id, a]) => <label key={id} className="chk"><input type="checkbox" checked={sel.includes(id)}
        onChange={() => set(e.id!, sel.includes(id) ? sel.filter(x => x !== id) : sel.length < mx ? [...sel, id] : sel)} /> {a.nome} ({a.dado})</label>)}</fieldset>;
  }
  if (e.type === "choose_armor") {
    const v = sub[e.id!] ?? { armadura: undefined, escudo: undefined };
    const maxClasse = classe ? c.classes[classe]?.armadura_max ?? 0 : 0, limite = c.armaduras[e.limite]?.rank ?? 0;
    const teto = Math.min(maxClasse, limite);
    return <div className="entrada duplo">
      <label>Armadura<select value={"armadura" in v ? v.armadura ?? "nenhuma" : ""} onChange={ev => set(e.id!, { escudo: v.escudo, ...v, armadura: ev.target.value === "nenhuma" ? null : ev.target.value })}>
        <option value="" disabled>— escolha —</option><option value="nenhuma">Nenhuma</option>
        {Object.entries(c.armaduras).filter(([, a]) => a.rank <= teto).map(([id, a]) => <option key={id} value={id}>{a.nome} (+{a.ca} CA)</option>)}</select></label>
      {e.escudo ? <label>Escudo<select value={"escudo" in v ? v.escudo ?? "nenhum" : ""} onChange={ev => set(e.id!, { armadura: v.armadura, ...v, escudo: ev.target.value === "nenhum" ? null : ev.target.value })}>
        <option value="" disabled>— escolha —</option><option value="nenhum">Nenhum</option>
        {Object.entries(c.escudos).map(([id, a]) => <option key={id} value={id}>{a.nome} (+{a.ca} CA)</option>)}</select></label>
        : <small>Esta opção não inclui escudo.</small>}
      {maxClasse === 0 && <small>Sua classe não usa armadura.</small>}
    </div>;
  }
  return null;
}
