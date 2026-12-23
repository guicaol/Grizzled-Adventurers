import { base } from "./util";
import { useEffect, useState } from "react";

type Tema = "claro" | "escuro";
const atual = (): Tema => (document.documentElement.dataset.tema === "escuro" ? "escuro" : "claro");

/** Botão flutuante que alterna entre o tema claro e o escuro e lembra a escolha. */
export function BotaoTema() {
  const [tema, setTema] = useState<Tema>(atual);
  useEffect(() => {
    document.documentElement.dataset.tema = tema;
    try { localStorage.setItem("grizzled-tema", tema); } catch { /* sem storage */ }
  }, [tema]);
  const proximo = tema === "claro" ? "escuro" : "claro";
  return (
    <button className="tema-btn" onClick={() => setTema(proximo)} aria-label={`Mudar para o tema ${proximo}`} title={`Tema ${proximo}`}>
      {tema === "claro" ? "☾" : "☀"}
    </button>
  );
}

/** Logo do jogo: duas versões (claro/escuro) trocadas por CSS conforme o tema. */
export function Logo({ grande }: { grande?: boolean }) {
  const cls = grande ? "grande" : "pequena";
  return <>
    <img className={`logo claro ${cls}`} src={`${base}/logo-claro.png`} alt="Grizzled Adventurers" />
    <img className={`logo escuro ${cls}`} src={`${base}/logo-escuro.png`} alt="" aria-hidden="true" />
  </>;
}
