import { useCallback, useEffect, useRef, useState } from "react";
import type { Erro, Snapshot } from "./types";
import { base } from "./util";

export function useMesa(codigo: string, token: string) {
  const [estado, setEstado] = useState<Snapshot | null>(null);
  const [erro, setErro] = useState<Erro | null>(null);
  const [online, setOnline] = useState(false);
  const [invalida, setInvalida] = useState<string | null>(null);
  const ws = useRef<WebSocket | null>(null);

  useEffect(() => {
    let vivo = true, tentativa = 0, timer: number | undefined;
    const conectar = () => {
      const proto = location.protocol === "https:" ? "wss" : "ws";
      const s = new WebSocket(`${proto}://${location.host}${base}/ws/${codigo}?token=${encodeURIComponent(token)}`);
      ws.current = s;
      s.onopen = () => { tentativa = 0; setOnline(true); };
      s.onmessage = ev => {
        const m = JSON.parse(ev.data);
        if (m.tipo === "estado") { setEstado(m.estado); setErro(null); } else if (m.tipo === "erro") setErro(m);
      };
      s.onclose = ev => {
        setOnline(false);
        if (ev.code === 4401) { setInvalida("Este link não é válido para esta mesa."); return; }
        if (ev.code === 4404) { setInvalida("A mesa expirou e foi apagada."); return; }
        if (vivo) timer = window.setTimeout(conectar, Math.min(8000, 700 * 2 ** tentativa++));
      };
    };
    conectar();
    return () => { vivo = false; window.clearTimeout(timer); ws.current?.close(); };
  }, [codigo, token]);

  const enviar = useCallback((msg: Record<string, unknown>) => {
    if (ws.current?.readyState === WebSocket.OPEN) { setErro(null); ws.current.send(JSON.stringify(msg)); }
    else setErro({ tipo: "erro", codigo: "offline", mensagem: "Sem conexão. Tentando reconectar…" });
  }, []);
  return { estado, erro, online, invalida, enviar, limparErro: () => setErro(null) };
}
