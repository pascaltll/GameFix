// GameFix · tarjeta de descarga: un aviso discreto sobre la interfaz de Steam con lo que se está bajando (porcentaje,
// velocidad y tiempo restante). Idea tomada del servicio local de catálogo (componente global de Decky). Solo se
// dibuja si hay algo que mostrar; sin descargas no pinta nada y la consulta es mínima.
import { callable } from "@decky/api";
import { useEffect, useState } from "react";

interface Dl { id: string; title: string; source: string; state: "running" | "completed" | "failed"; done: number; total: number;
  progress: number | null; bps: number; eta: number | null; error: string }
const descargas = callable<[], Dl[]>("descargas");

const bytes = (b: number) => (b >= 1e9 ? `${(b / 1e9).toFixed(2)} GB` : b >= 1e6 ? `${(b / 1e6).toFixed(1)} MB` : b >= 1e3 ? `${Math.round(b / 1e3)} KB` : `${b} B`);
const tiempo = (s: number) => (s >= 3600 ? `${Math.floor(s / 3600)} h ${String(Math.floor((s % 3600) / 60)).padStart(2, "0")} min`
  : s >= 60 ? `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, "0")} s` : `${s} s`);
const COL = { running: "#4fc3f7", completed: "#5ad17a", failed: "#ff6b6b" } as const;

function linea(d: Dl): string {
  if (d.state === "completed") return "Descarga completa";
  if (d.state === "failed") return `Falló${d.error ? `: ${d.error.slice(0, 50)}` : ""}`;
  const a: string[] = [d.progress != null ? `${Math.round(d.progress * 100)}%` : bytes(d.done)];
  if (d.bps > 0) a.push(`${bytes(d.bps)}/s`);
  if (d.eta != null) a.push(`quedan ${tiempo(d.eta)}`);
  if (d.source) a.push(d.source);
  return a.join(" · ");
}

export function DownloadCard() {
  const [list, setList] = useState<Dl[]>([]);
  useEffect(() => {
    let vivo = true, t = 0;
    const tick = async () => {
      let next = 2500;                                   // sin descargas, se pregunta poco
      try {
        const r = await descargas();
        if (!vivo) return;
        setList((old) => (JSON.stringify(old) === JSON.stringify(r) ? old : r));
        if (r.length) next = 1000;
      } catch { /* el backend aún no está listo */ }
      if (vivo) t = window.setTimeout(tick, next);
    };
    tick();
    return () => { vivo = false; window.clearTimeout(t); };
  }, []);
  if (!list.length) return null;
  return (
    <div style={{ position: "fixed", right: 14, bottom: 64, width: 300, zIndex: 7000, pointerEvents: "none", padding: "10px 12px",
      borderRadius: 10, background: "rgba(14,20,27,.94)", boxShadow: "0 6px 20px rgba(0,0,0,.45)", color: "#fff", fontFamily: "inherit" }}>
      {list.map((d) => {
        const p = d.state === "completed" ? 1 : d.progress ?? 0, c = COL[d.state];
        return (
          <div key={d.id} style={{ marginBottom: 8 }}>
            <div style={{ fontSize: 13, fontWeight: 600, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{d.title}</div>
            <div style={{ fontSize: 11, opacity: 0.85, margin: "2px 0 5px", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{linea(d)}</div>
            <div style={{ height: 4, borderRadius: 2, background: "rgba(255,255,255,.15)", overflow: "hidden" }}>
              <div style={{ height: "100%", width: `${Math.round(p * 100)}%`, background: c, transition: "width .6s linear" }} />
            </div>
          </div>
        );
      })}
    </div>
  );
}
