import type { Conteudo, Efeito } from "./types";

export const NOMES_ATR: Record<string, string> = { FOR: "Força", DES: "Destreza", CON: "Constituição", INT: "Inteligência", SAB: "Sabedoria", CAR: "Carisma" };
export const ESTADOS: Record<string, string> = { lobby: "Lobby", esteira: "Esteira", exclusivas: "Equipamento e Para Magos", finalizada: "Finalizada" };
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
    case "free_text": case "choose_weapon": case "choose_armor": case "choose": return e.label ?? "";
    case "spells": return `Guia ${e.guia}`;
    case "equipment_package": return e.nome;
    default: return e.type;
  }
}

export function resumo(efeitos: Efeito[]): string {
  return efeitos.filter(e => !["class"].includes(e.type) || true).map(e => {
    if (e.type === "choose") return e.label ? `${e.label}…` : "escolha…";
    if (["free_text", "choose_weapon", "choose_armor"].includes(e.type)) return `${e.label ?? ""}…`;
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
    else if (e.type === "free_text") { if (!String(sub[e.id!] ?? "").trim()) out.push(e.id!); }
    else if (e.type === "choose_weapon") { const s = sub[e.id!]; if (!Array.isArray(s) || s.length < (e.min ?? 1) || s.length > (e.max ?? 1)) out.push(e.id!); }
    else if (e.type === "choose_armor") { const s = sub[e.id!]; if (!s || !("armadura" in s) || !("escudo" in s)) out.push(e.id!); }
  }
  return out;
}

export function armasFiltradas(c: Conteudo, filtro: string) {
  return Object.entries(c.armas).filter(([, a]) => filtro === "todas" || a.tipo === filtro);
}

export function baixar(url: string, token: string, nome: string, onErro: (m: string) => void) {
  fetch(url, { headers: { "X-Token": token } }).then(async r => {
    if (!r.ok) { const j = await r.json().catch(() => ({})); onErro(j?.detail?.mensagem ?? j?.mensagem ?? "Não foi possível baixar o PDF."); return; }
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
