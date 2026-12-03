import { useState } from "react";
import type { JogadorSnap } from "./types";

// posições (em % da sala) dos 6 lugares dos jogadores, em sentido horário, e da cabeceira do mestre
const LUGARES = [{ x: 25, y: 13 }, { x: 50, y: 13 }, { x: 75, y: 13 }, { x: 93, y: 50 }, { x: 75, y: 87 }, { x: 25, y: 87 }];
const MESTRE = { x: 50, y: 87 };

type Props = { jogadores: JogadorSnap[]; euId?: number; souMestre: boolean; sentar: (assento: number, jogadorId?: number) => void };

/** A mesa vista de cima: cada jogador escolhe seu lugar; o mestre fica na cabeceira. */
export function Assentos({ jogadores, euId, souMestre, sentar }: Props) {
  const [sel, setSel] = useState<number | null>(null);  // só o mestre: jogador escolhido para mover
  const no = (i: number) => jogadores.find(j => j.assento === i);
  const clicar = (i: number) => {
    const j = no(i);
    if (souMestre) {
      if (sel === null) { if (j) setSel(j.id); return; }
      if (j?.id !== sel) sentar(i, sel);
      setSel(null);
    } else if (!j) sentar(i);
  };
  return (
    <div>
      <div className="sala" role="group" aria-label="Lugares à mesa">
        <div className="tampo" />
        {LUGARES.map((p, i) => {
          const j = no(i), meu = j?.id === euId, topo = p.y < 50;
          const livre = !j, podeClicar = souMestre ? (sel !== null || !!j) : livre;
          return (
            <div key={i} className={"lugar" + (topo ? " topo" : "")} style={{ left: `${p.x}%`, top: `${p.y}%` }}>
              <button className={"cadeira" + (livre ? " livre" : "") + (meu ? " meu" : "") + (sel !== null && j?.id === sel ? " sel" : "")} disabled={!podeClicar} onClick={() => clicar(i)}
                aria-label={j ? `Lugar ${i + 1}: ${j.nome}` : `Sentar no lugar ${i + 1}`} title={livre ? "Lugar livre" : j!.nome}>
                {j ? j.nome.slice(0, 1).toUpperCase() : "+"}
              </button>
              <span className="nome">{j ? <>{j.nome}{meu ? " (você)" : ""}</> : <em>livre</em>}{j && <i className={"on" + (j.conectado ? " sim" : "")} />}</span>
            </div>);
        })}
        <div className="lugar" style={{ left: `${MESTRE.x}%`, top: `${MESTRE.y}%` }}>
          <span className="cadeira mestre" aria-label="Lugar do mestre">M</span><span className="nome">Mestre{souMestre ? " (você)" : ""}</span>
        </div>
      </div>
      <p className="mini centro-txt">{souMestre ? (sel === null ? "Clique em um jogador e depois no lugar para onde movê-lo (se estiver ocupado, os dois trocam)." : "Agora clique no lugar de destino.") : "Clique em um lugar livre para sentar. As fichas circulam em sentido horário, a partir do lugar 1."}</p>
    </div>
  );
}
