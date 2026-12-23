import type { Conteudo, Efeito } from "./types";

export const NOMES_ATR: Record<string, string> = { FOR: "Força", DES: "Destreza", CON: "Constituição", INT: "Inteligência", SAB: "Sabedoria", CAR: "Carisma" };
export const ESTADOS: Record<string, string> = { lobby: "Preparação", esteira: "Criação", exclusivas: "Equipamento", finalizada: "Finalizada" };
const sinal = (n: number) => (n >= 0 ? `+${n}` : `${n}`);
export { sinal };

export function rotuloEfeito(e: Efeito): string {
  switch (e.type) {
    case "attr": return `${sinal(e.value)} ${e.attr}`;
    case "xp": return `${sinal(e.value)} XP`.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    case "class": return String(e.value).replace(/^./, (c: string) => c.toUpperCase());
    case "skill": return `Perícia: ${e.value}`;
    case "skill_mod": return `${sinal(e.value)} em ${e.skill ?? "uma perícia"}`;
    case "tactic": return `Tática: ${e.value}`;
    case "save_bonus": return `${sinal(e.value)} nos salvamentos`;
    case "allies": return `${e.nome ?? "Aliados"} ×${e.count}`;
    case "item": return String(e.value);
    case "luck": return `${sinal(e.value)} sorte`;
    case "note": return String(e.value);
    case "permission": return "Pode repetir um pacote de equipamento";
    case "group": return e.label;
    case "free_text": case "choose_weapon": case "choose_armor": case "choose_spell": case "choose": return e.label ?? "";
    case "spells": return `Guia ${e.guia}`;
    case "equipment_package": return e.nome;
    case "weapon": return `Arma: ${String(e.arma).replace(/^./, (c: string) => c.toUpperCase())}${e.bonus ? ` ${sinal(e.bonus)}` : ""}`;
    default: return e.type;
  }
}

export function resumo(efeitos: Efeito[]): string {
  return efeitos.filter(e => !["class"].includes(e.type) || true).map(e => {
    if (e.type === "choose") return e.label ? `${e.label}…` : "escolha…";
    if (["free_text", "choose_weapon", "choose_armor", "choose_spell"].includes(e.type)) return `${e.label ?? ""}…`;
    return rotuloEfeito(e);
  }).filter(Boolean).join(", ");
}

/** Espelho no cliente do que o servidor exige: ids de entrada ainda sem resposta. */
export function faltando(efeitos: Efeito[], sub: Record<string, any>, out: string[] = []): string[] {
  for (const e of efeitos) {
    if (e.type === "choose") {
      const sel = sub[e.id!];
      if (!Array.isArray(sel) || sel.length !== e.count) { out.push(e.id!); continue; }
      faltando(sel.map((i: number) => e.options[i]).filter(Boolean), sub, out);
    } else if (e.type === "group") faltando(e.effects, sub, out);
    else if (e.type === "free_text" || e.type === "choose_spell") { if (!String(sub[e.id!] ?? "").trim()) out.push(e.id!); }
    else if (e.type === "choose_weapon") { const s = sub[e.id!]; if (!Array.isArray(s) || s.length < (e.min ?? 1) || s.length > (e.max ?? 1)) out.push(e.id!); }
    else if (e.type === "choose_armor") { const s = sub[e.id!]; if (!s || s.armadura === undefined || s.escudo === undefined) out.push(e.id!); }
  }
  return out;
}

/** Marca "Outra… (digitar)" nas listas de perícia. */
export const OUTRA = "__outra__";

/** Todas as perícias citadas nas fichas do livro, sem repetir (a lista é sugestão: o jogador pode digitar outra). */
export const listarPericias = (c: unknown): string[] => {
  const r = new Set<string>();
  const ir = (o: unknown): void => {
    if (Array.isArray(o)) o.forEach(ir);
    else if (o && typeof o === "object") {
      const x = o as Record<string, unknown>;
      if (x.type === "skill" && typeof x.value === "string") r.add(x.value);
      Object.values(x).forEach(ir);
    }
  };
  ir(c);
  return [...r].sort((a, b) => a.localeCompare(b, "pt"));
};

/** Feitiços ("feitico") ou rituais ("ritual") de todos os guias de magia do livro, sem repetir. */
export function listarMagias(c: Conteudo, tipo: "feitico" | "ritual"): string[] {
  const chave = tipo === "feitico" ? "spells" : "rituals", r = new Set<string>();
  for (const f of c.fichas) for (const l of f.linhas) for (const v of l.variants) for (const e of v.effects)
    if (e.type === "spells") (e[chave] ?? []).forEach((n: string) => r.add(n));
  return [...r].sort((a, b) => a.localeCompare(b, "pt"));
}

export function armasFiltradas(c: Conteudo, filtro: string) {
  return Object.entries(c.armas).filter(([, a]) => filtro === "todas" || a.tipo === filtro);
}

/** Prefixo do app ("" em dev, "/grizzled" em produção). */
export const base = import.meta.env.BASE_URL.replace(/\/$/, "");

export function baixar(url: string, token: string, nome: string, onErro: (m: string) => void) {
  fetch(base + url, { headers: { "X-Token": token } }).then(async r => {
    if (!r.ok) { const j = await r.json().catch(() => ({})); onErro(j?.detail?.mensagem ?? j?.mensagem ?? "Não foi possível baixar o arquivo."); return; }
    const disp = r.headers.get("content-disposition") ?? "";
    const m = /filename="([^"]+)"/.exec(disp);
    const blob = await r.blob();
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = m?.[1] ?? nome; a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  }).catch(() => onErro("Sem conexão com o servidor."));
}

export type Credencial = { token: string; mestre: boolean; jogador_id?: number };
export const guardar = (codigo: string, c: Credencial) => { try { localStorage.setItem(`grizzled:${codigo}`, JSON.stringify(c)); } catch { /* sem storage */ } };
export const lembrar = (codigo: string): Credencial | null => { try { const v = localStorage.getItem(`grizzled:${codigo}`); return v ? JSON.parse(v) : null; } catch { return null; } };
