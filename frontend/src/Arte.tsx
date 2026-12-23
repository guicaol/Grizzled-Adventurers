import type { ReactNode } from "react";

/* Arte das cartas: um símbolo por opção do livro, em silhueta. Cores e contornos vêm do CSS (.arte svg).
   Classe "d" = detalhe escuro; classe "l" = traço (sem preenchimento). */
const espada = <><path d="M32 3 L37 9 V42 H27 V9 Z" /><path d="M16 42 H48 V48 H16 Z" /><path d="M29 48 H35 V57 H29 Z" /><circle cx="32" cy="59" r="3.5" /><path className="d" d="M32 12 V40" /></>;

const ICONE_CHAMA = <><path d="M32 3 C35 16 51 22 51 40 C51 52 43 60 32 60 C21 60 13 52 13 40 C13 32 17 28 21 22 C22 29 26 32 28 32 C25 22 27 11 32 3 Z" /><path className="d" d="M32 30 C35 38 41 41 41 49 C41 55 37 58 32 58 C27 58 23 55 23 49 C23 43 29 40 32 30 Z" /></>;

const ICONES: Record<string, ReactNode> = {
  espada,
  espadas: <><g transform="rotate(42 32 32) scale(.92) translate(2.6 2.6)">{espada}</g><g transform="rotate(-42 32 32) scale(.92) translate(2.6 2.6)">{espada}</g></>,
  adaga: <><path d="M32 4 L38 10 V36 H26 V10 Z" /><path d="M20 36 H44 V41 H20 Z" /><path d="M29 41 H35 V53 H29 Z" /><circle cx="32" cy="56" r="3.5" /></>,
  escudo: <><path d="M32 5 L55 13 V32 C55 46 45 55 32 61 C19 55 9 46 9 32 V13 Z" /><path className="d" d="M32 12 V54 M14 28 H50" /></>,
  coroa: <><path d="M7 46 L7 18 L21 31 L32 12 L43 31 L57 18 L57 46 Z" /><path d="M7 50 H57 V57 H7 Z" /><circle className="d" cx="32" cy="40" r="3.5" /><circle className="d" cx="18" cy="42" r="2.5" /><circle className="d" cx="46" cy="42" r="2.5" /></>,
  livro: <><path d="M32 15 C24 10 14 10 5 14 V51 C14 47 24 47 32 52 Z" /><path d="M32 15 C40 10 50 10 59 14 V51 C50 47 40 47 32 52 Z" /><path className="d" d="M32 16 V52 M11 22 C16 21 20 21 26 23 M11 30 C16 29 20 29 26 31 M38 23 C44 21 48 21 53 22 M38 31 C44 29 48 29 53 30" /></>,
  arvore: <><path d="M28 40 H36 V59 H28 Z" /><circle cx="32" cy="22" r="16" /><circle cx="19" cy="34" r="12" /><circle cx="45" cy="34" r="12" /></>,
  lua: <><path d="M40 6 A26 26 0 1 0 58 42 A21 21 0 1 1 40 6 Z" /><path d="M50 12 L52 17 L57 19 L52 21 L50 26 L48 21 L43 19 L48 17 Z" /></>,
  estrela: <path d="M32 4 L39 23 L59 24 L43 37 L49 57 L32 46 L15 57 L21 37 L5 24 L25 23 Z" />,
  chama: ICONE_CHAMA,
  raio: <path d="M39 3 L15 36 H29 L23 61 L50 26 H35 Z" />,
  caveira: <><path d="M32 5 C18 5 9 15 9 28 C9 36 13 40 18 43 V53 H26 V48 H30 V53 H34 V48 H38 V53 H46 V43 C51 40 55 36 55 28 C55 15 46 5 32 5 Z" /><circle className="d" cx="22" cy="29" r="6" /><circle className="d" cx="42" cy="29" r="6" /><path className="d" d="M32 36 L28 44 H36 Z" /></>,
  coracao: <path d="M32 58 C10 41 5 27 5 20 C5 12 11 7 18 7 C24 7 30 11 32 17 C34 11 40 7 46 7 C53 7 59 12 59 20 C59 27 54 41 32 58 Z" />,
  gema: <><path d="M17 9 H47 L59 25 L32 59 L5 25 Z" /><path className="d" d="M5 25 H59 M17 9 L25 25 L32 59 L39 25 L47 9 M25 25 L32 9 L39 25" /></>,
  moeda: <><circle cx="32" cy="32" r="26" /><circle className="d" cx="32" cy="32" r="19" /><path d="M32 18 L36 28 L47 29 L39 36 L41 47 L32 41 L23 47 L25 36 L17 29 L28 28 Z" /></>,
  olho: <><path d="M3 32 C13 15 23 11 32 11 C41 11 51 15 61 32 C51 49 41 53 32 53 C23 53 13 49 3 32 Z" /><circle className="d" cx="32" cy="32" r="12" /><circle cx="36" cy="28" r="4" /></>,
  espiral: <path className="l" d="M32 33 a3 3 0 0 1 6 0 a7 7 0 0 1 -14 0 a11 11 0 0 1 22 0 a15 15 0 0 1 -30 0 a19 19 0 0 1 38 0 a23 23 0 0 1 -46 0" />,
  trigo: <><path d="M30 24 H34 V60 H30 Z" /><path d="M32 3 C27 8 27 14 32 19 C37 14 37 8 32 3 Z" />{[18, 29, 40].map(y => <g key={y}><path d={`M31 ${y + 9} C21 ${y + 8} 15 ${y} 14 ${y - 6} C25 ${y - 5} 31 ${y + 1} 31 ${y + 9} Z`} /><path d={`M33 ${y + 9} C43 ${y + 8} 49 ${y} 50 ${y - 6} C39 ${y - 5} 33 ${y + 1} 33 ${y + 9} Z`} /></g>)}</>,
  cidade: <><path d="M5 59 V32 L12 25 L19 32 V59 Z" /><path d="M21 59 V14 H35 V59 Z" /><path d="M37 59 V27 H46 V59 Z" /><path d="M48 59 V37 H59 V59 Z" /><path className="d" d="M26 22 H30 M26 30 H30 M26 38 H30 M26 46 H30 M41 34 H43 M41 42 H43 M53 44 H55 M10 38 H14" /></>,
  bigorna: <><path d="M5 17 H46 C54 17 59 21 61 27 C52 26 46 29 44 34 C44 40 40 42 37 43 V48 H46 V57 H18 V48 H27 V43 C19 41 17 36 17 31 H5 Z" /></>,
  estrada: <><path d="M26 5 H38 L60 59 H4 Z" /><path className="d" d="M32 9 V19 M32 25 V37 M32 43 V59" strokeWidth="4" /></>,
  estandarte: <><path d="M11 4 H16 V61 H11 Z" /><path d="M18 7 H55 L46 20 L55 33 H18 Z" /><path className="d" d="M28 13 L36 20 L28 27 M40 14 V26" /></>,
  pergaminho: <><path d="M14 7 H50 V47 C50 53 46 57 40 57 H12 C16 55 18 52 18 46 V14 C18 10 16 8 14 7 Z" /><path className="d" d="M24 17 H44 M24 25 H44 M24 33 H44 M24 41 H38" /></>,
  garras: <><path className="l" d="M14 6 L28 58 M30 4 L42 60 M46 6 L56 56" /></>,
  fogueira: <><g transform="translate(14 -1) scale(.64)">{ICONE_CHAMA}</g><path d="M6 52 L50 40 L53 47 L9 59 Z" /><path d="M58 52 L14 40 L11 47 L55 59 Z" /></>,
  masmorra: <><path d="M8 59 V28 C8 14 18 5 32 5 C46 5 56 14 56 28 V59 Z" /><path className="d" d="M19 59 V32 C19 25 25 19 32 19 C39 19 45 25 45 32 V59 Z" /><path d="M27 59 V30 M37 59 V30" stroke="#fbefc6" strokeWidth="3" fill="none" /></>,
  mascara: <><path d="M7 13 C20 7 44 7 57 13 C58 36 47 55 32 55 C17 55 6 36 7 13 Z" /><path className="d" d="M14 24 C19 21 25 23 28 29 C23 31 17 30 14 24 Z M50 24 C45 21 39 23 36 29 C41 31 47 30 50 24 Z M22 42 C28 47 36 47 42 42" strokeWidth="3" /></>,
  grade: <><path className="l" d="M10 8 H54 V56 H10 Z M21 8 V56 M32 8 V56 M43 8 V56" /></>,
  orbe: <><circle cx="32" cy="29" r="22" /><path d="M16 57 H48 L42 47 H22 Z" /><path className="d" d="M20 22 C22 15 28 11 34 11" strokeWidth="4" /><circle cx="23" cy="20" r="3" fill="#fff" stroke="none" /></>,
  cajado: <><path className="l" d="M17 60 L44 18" /><circle cx="46" cy="15" r="10" /><path className="d" d="M41 13 C43 9 47 9 50 12" strokeWidth="3" /></>,
  medalha: <><path d="M16 3 L30 28 H38 L48 3 H40 L34 14 L28 3 Z" /><circle cx="32" cy="42" r="17" /><path className="d" d="M32 31 L35 38 L43 39 L37 44 L39 52 L32 48 L25 52 L27 44 L21 39 L29 38 Z" /></>,
  pessoas: <><circle cx="21" cy="17" r="8" /><path d="M6 58 C6 40 12 31 21 31 C30 31 36 40 36 58 Z" /><circle cx="44" cy="19" r="7" /><path d="M32 58 C32 42 37 33 44 33 C51 33 58 42 58 58 Z" /></>,
  osso: <g transform="rotate(-38 32 32)"><path d="M14 27 H50 V37 H14 Z" /><circle cx="13" cy="26" r="7" /><circle cx="13" cy="38" r="7" /><circle cx="51" cy="26" r="7" /><circle cx="51" cy="38" r="7" /></g>,
  dados: <><rect x="8" y="8" width="48" height="48" rx="9" /><circle className="d" cx="20" cy="20" r="4.5" /><circle className="d" cx="44" cy="20" r="4.5" /><circle className="d" cx="32" cy="32" r="4.5" /><circle className="d" cx="20" cy="44" r="4.5" /><circle className="d" cx="44" cy="44" r="4.5" /></>,
  machado: <><path d="M30 5 H36 V61 H30 Z" /><path d="M31 10 C14 6 5 17 5 31 C14 28 23 28 31 31 Z" /><path className="d" d="M10 24 C14 20 20 18 27 18" strokeWidth="2.5" /></>,
  tocha: <><g transform="translate(11 -4) scale(.68)">{ICONE_CHAMA}</g><path d="M26 34 H38 L42 61 H22 Z" /><path className="d" d="M25 43 H39 M24 51 H40" strokeWidth="2.5" /></>,
  arco: <><path className="l" d="M18 5 C58 14 58 50 18 59" /><path d="M18 5 V59" stroke="#fbefc6" strokeWidth="2" fill="none" /><path className="l" d="M8 32 H54" strokeWidth="3.5" /><path d="M58 32 L48 26 V38 Z" /></>,
  cura: <><path d="M24 6 H40 V24 H58 V40 H40 V58 H24 V40 H6 V24 H24 Z" /></>,
  casa: <><path d="M4 32 L32 7 L60 32 H53 V58 H11 V32 Z" /><path className="d" d="M26 58 V40 H38 V58 Z" /></>,
  asas: <><path d="M30 34 C22 10 6 6 3 7 C3 29 12 44 30 40 Z" /><path d="M34 34 C42 10 58 6 61 7 C61 29 52 44 34 40 Z" /><path d="M30 42 C24 52 16 58 8 57 C14 50 22 44 30 42 Z" /><path d="M34 42 C40 52 48 58 56 57 C50 50 42 44 34 42 Z" /></>,
};

/* ficha:linha → símbolo */
const MAPA: Record<string, string> = {
  "juventude:1": "trigo", "juventude:2": "cidade", "juventude:3": "coroa", "juventude:4": "lua", "juventude:5": "bigorna", "juventude:6": "arvore", "juventude:7": "espadas", "juventude:8": "estrada",
  "primeira_aventura:1": "casa", "primeira_aventura:2": "estandarte", "primeira_aventura:3": "espada", "primeira_aventura:4": "escudo", "primeira_aventura:5": "adaga", "primeira_aventura:6": "livro", "primeira_aventura:7": "cajado", "primeira_aventura:8": "asas",
  "doce_recompensa:1": "medalha", "doce_recompensa:2": "raio", "doce_recompensa:3": "pergaminho", "doce_recompensa:4": "garras", "doce_recompensa:5": "fogueira", "doce_recompensa:6": "olho",
  "escapamos:1": "espiral", "escapamos:2": "masmorra", "escapamos:3": "mascara", "escapamos:4": "dados", "escapamos:5": "grade", "escapamos:6": "orbe",
  "recompensa_amarga:1": "caveira", "recompensa_amarga:2": "gema", "recompensa_amarga:3": "olho", "recompensa_amarga:4": "moeda", "recompensa_amarga:5": "pergaminho", "recompensa_amarga:6": "coracao", "recompensa_amarga:7": "espada", "recompensa_amarga:8": "osso",
  "rivalidade:1": "cidade", "rivalidade:2": "caveira", "rivalidade:3": "estrela", "rivalidade:4": "dados", "rivalidade:5": "espadas", "rivalidade:6": "mascara",
  "equipamento:1": "machado", "equipamento:2": "tocha", "equipamento:3": "arco", "equipamento:4": "livro", "equipamento:5": "estandarte", "equipamento:6": "espada",
  "magos:1": "chama", "magos:2": "raio", "magos:3": "cura", "magos:4": "lua",
};

export function Arte({ ficha, roll }: { ficha: string; roll: number }) {
  return <span className="arte" aria-hidden="true"><svg viewBox="0 0 64 64">{ICONES[MAPA[`${ficha}:${roll}`]] ?? ICONES.estrela}</svg></span>;
}
