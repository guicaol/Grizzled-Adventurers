export type Efeito = { type: string; id?: string; [k: string]: any };
export type Variante = { id: string; rotulo?: string | null; effects: Efeito[] };
export type Linha = { roll: number; title: string; text: string; variants: Variante[]; cross_effects: Efeito[] };
export type Ficha = { id: string; nome: string; dado: "d6" | "d8" | "nenhum"; compartilhada_com: string | null; exclusiva: boolean; apenas_magos: boolean; pergunta_mestre: string | null; subtitulo: string; ordem: number; linhas: Linha[] };
export type Conteudo = {
  fichas: Ficha[]; classes: Record<string, { nome: string; armadura_max: number }>;
  armaduras: Record<string, { nome: string; ca: number; rank: number }>; escudos: Record<string, { nome: string; ca: number }>;
  armas: Record<string, { nome: string; dado: string; tipo: "corpo" | "distancia" }>; taticas: Record<string, { descricao: string; especializacao_extra?: boolean }>;
  atributos: { id: string; nome: string }[];
};
export type Dado = { id: number; tipo: "d6" | "d8"; valor: number; origem: string; gasto_em: number | null };
export type JogadorSnap = { id: number; nome: string; assento: number; conectado: boolean; personagem: string; classe: string | null; dados: Dado[]; fila: string[]; na_mao: string | null; slots_equipamento: number; personagem_nomeado: boolean };
export type Escolha = { id: number; jogador_id: number; ficha_id: string; linha_roll: number; variante_id: string; slot: number; dado_id: number | null; alvo_jogador_id: number | null; subescolhas: Record<string, any>; confirmada: boolean; reaberta: boolean };
export type Personagem = {
  jogador_id: number; jogador: string; assento: number; nome_personagem: string; personagem_nomeado: boolean; classe: string | null; classe_nome: string | null; nivel: number | null; xp: number;
  atributos: Record<string, { valor: number; mod: number }>; pv?: number; ca?: number; iniciativa?: number; sorte?: number; bba?: number;
  salv_veneno?: number; salv_sopro?: number; salv_polimorfia?: number; salv_magia?: number; salv_item_magico?: number; salv_controle_mente?: number;
  idiomas?: number; max_aliados?: number; ataque_corpo?: number; ataque_distancia?: number;
  armas: { id: string; nome: string; tipo: string; acertar: number; dano: string; especializada: boolean }[];
  pericias: string[]; habilidades_classe: string[]; taticas: { nome: string; descricao: string }[]; equipamento: string[]; itens: string[]; itens_magicos: string[];
  magias: { guia: string; truques: string[]; feiticos: string[]; rituais: string[] } | null; aliados: { nome: string; quantidade: number; stats: string }[];
  notas: string[]; permissoes: string[]; avisos: string[]; correcoes: Record<string, any>;
  historia: { ficha_id: string; ficha: string; titulo: string; texto: string; com: string | null; perguntas: { pergunta: string; resposta: string | null }[] }[];
  pendencias_classe: { taticas: number; armas_extra: number; pericias: number };
};
export type Snapshot = {
  mesa: { codigo: string; estado: "lobby" | "esteira" | "exclusivas" | "finalizada" };
  voce: { papel: "mestre" | "jogador"; jogador_id?: number };
  jogadores: JogadorSnap[]; posse: Record<string, { jogador_id: number | null; situacao: string }>; escolhas: Escolha[];
  perguntas: { id: number; ficha_id: string; texto: string; do_livro: boolean }[]; respostas: { id: number; pergunta_id: number; jogador_id: number; texto: string }[];
  eventos: { id: number; momento: string; tipo: string; jogador_id: number | null; texto: string }[];
  personagens: Record<string, Personagem>; bloqueios: { ficha_id: string; roll: number; variante_id: string; motivo: string }[];
  ocupadas: Record<string, Record<string, number>>; liberacoes: { jogador_id: number; ficha_id: string; usada: boolean }[];
  avisos?: string[]; pode_finalizar?: boolean; pendencias_finalizar?: string[];
};
export type Erro = { tipo: "erro"; codigo: string; mensagem: string; detalhes?: { mensagem: string }[] | null; acao?: string };
