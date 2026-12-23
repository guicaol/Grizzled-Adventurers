import type { Snapshot } from "./types";
import { baixar } from "./util";
import { useState } from "react";
import { Logo } from "./Tema";

export function Final({ e, token, codigo }: { e: Snapshot; token: string; codigo: string }) {
  const [erro, setErro] = useState("");
  const eu = e.voce.jogador_id;
  return (
    <main className="final">
      <div className="cabeca"><Logo /><h1>Mesa finalizada</h1></div>
      <p>Os personagens estão prontos. Cada PDF tem uma página A4 por personagem; o JSON importa o personagem no Foundry VTT (Beyond the Wall).</p>
      {erro && <p className="erro">{erro}</p>}
      <p><button className="primario" onClick={() => baixar(`/api/mesas/${codigo}/pdf`, token, `mesa-${codigo}.pdf`, setErro)}>Baixar PDF da mesa inteira</button>{" "}
        <button onClick={() => baixar(`/api/mesas/${codigo}/foundry`, token, `foundry-mesa-${codigo}.zip`, setErro)}>Baixar JSONs do Foundry (zip)</button></p>
      <ul className="lista-pdf">{e.jogadores.map(j => (
        <li key={j.id}>{j.personagem} <small>({j.nome}{j.id === eu ? ", você" : ""})</small>{" "}
          <button onClick={() => baixar(`/api/mesas/${codigo}/pdf/${j.id}`, token, `${j.personagem}.pdf`, setErro)}>Baixar PDF</button>{" "}
          <button onClick={() => baixar(`/api/mesas/${codigo}/foundry/${j.id}`, token, `fvtt-Actor-${j.personagem}.json`, setErro)}>Baixar JSON Foundry</button></li>))}</ul>
      <p className="mini">A mesa será apagada 6 horas após a última atividade. Baixe seus PDFs antes disso.</p>
    </main>
  );
}
