// GameFix · pestaña «Mods»: lo que sabe la base de datos de GameFix de un juego (probado, por probar, a evitar) y los
// mods de la comunidad de Nexus Mods, GameBanana y ModDB juntos en una lista, con su clase (arreglo, gráficos…).
// No hay que distinguir «parche» de «mod»: todo es una mejora con su clase. La descarga se hace en la página del mod;
// lo que se prueba y funciona pasa a receta curada y se instala solo desde «Parches».
import { callable } from "@decky/api";
import { DialogButton, Focusable, Navigation } from "@decky/ui";
import { useCallback, useEffect, useState, type ReactNode } from "react";
import { FaExternalLinkAlt, FaFlask, FaStar, FaTimesCircle } from "react-icons/fa";

import { ago } from "./saves";

export interface ModItem {
  source: string; id: string; name: string; summary: string; url: string; author: string; version: string;
  downloads: number; likes: number; views?: number; updated: number; category: string; image: string; kind: string;
  also: Array<{ source: string; url: string }>; curated?: boolean;
}
interface Curated { nombre: string; clase: string; receta?: string; estado?: string; nota?: string; motivo?: string; enlaces?: string[] }
interface DbEntry { nombre?: string; estado_base?: { resumen?: string; probado?: string }; curados?: Curated[]; por_probar?: Curated[]; evitar?: Curated[] }
interface SearchRes {
  ok?: boolean; msg?: string; items: ModItem[]; at: number; db: DbEntry;
  sources: Record<string, { ok: boolean; count: number; msg?: string; url?: string }>;
}
export interface ModGame { appid: string; name: string; db: boolean; recipes: number }

const buscar = callable<[string, string, boolean], SearchRes>("mods_buscar");
export const modsJuegos = callable<[], { games: ModGame[] }>("mods_juegos");

export const SOURCE: Record<string, { name: string; color: string }> = {
  libertycity: { name: "LibertyCity", color: "#5fb878" },
  nexus: { name: "Nexus", color: "#d98f40" }, gamebanana: { name: "GameBanana", color: "#f5c542" }, moddb: { name: "ModDB", color: "#e04b4b" },
};
export const KIND_TEXT: Record<string, string> = {
  arreglo: "Arreglo", graficos: "Gráficos", controles: "Controles", interfaz: "Interfaz", audio: "Audio", idioma: "Idioma",
  contenido: "Contenido", rendimiento: "Rendimiento", motor: "Motor", estabilidad: "Estabilidad", otro: "Otro",
};
const OK = "#5ad17a", WARN = "#f5c542", BAD = "#ff6b6b";
const num = (n: number) => (n >= 1000 ? `${(n / 1000).toFixed(n >= 10000 ? 0 : 1)} mil` : String(n));
const open = (url: string) => Navigation.NavigateToExternalWeb(url);

const Pill = ({ on, label, color, onClick }: { on: boolean; label: string; color?: string; onClick: () => void }) => (
  <DialogButton onClick={onClick} style={{ width: "auto", minWidth: 0, padding: "2px 12px", fontSize: 12, borderRadius: 12,
    background: on ? (color ?? "rgba(255,255,255,.85)") : "rgba(255,255,255,.05)", color: on ? "#0e141b" : (color ?? "#fff"), fontWeight: on ? 700 : 400 }}>
    {label}
  </DialogButton>
);

const DbBlock = ({ title, icon, color, list, showState }: { title: string; icon: ReactNode; color: string; list?: Curated[]; showState?: boolean }) =>
  list?.length ? (
    <div style={{ marginBottom: 12 }}>
      <div style={{ fontSize: 12, fontWeight: 700, color, marginBottom: 4, display: "flex", gap: 6, alignItems: "center" }}>{icon} {title}</div>
      {list.map((c) => (
        <Focusable key={c.nombre} flow-children="horizontal" style={{ display: "flex", alignItems: "center", gap: 10, padding: "5px 10px", marginBottom: 4, borderRadius: 6, background: "rgba(255,255,255,.04)" }}>
          <div style={{ flex: 1, minWidth: 0 }}>
            <div style={{ fontSize: 13 }}>
              {c.nombre} <span style={{ fontSize: 11, opacity: 0.6 }}>· {KIND_TEXT[c.clase] ?? c.clase ?? ""}{showState && c.receta ? " · receta en Parches" : ""}</span>
            </div>
            {c.nota || c.motivo ? <div style={{ fontSize: 11, opacity: 0.65 }}>{c.nota || c.motivo}</div> : null}
          </div>
          {c.enlaces?.[0] ? <DialogButton style={{ width: "auto", minWidth: 0, padding: "0 12px", fontSize: 12 }} onClick={() => open(c.enlaces![0])}><FaExternalLinkAlt /></DialogButton> : null}
        </Focusable>
      ))}
    </div>
  ) : null;

const ModCard = ({ m }: { m: ModItem }) => (
  <Focusable flow-children="horizontal" style={{ display: "flex", gap: 12, padding: "8px 12px", marginBottom: 6, borderRadius: 6,
    background: m.curated ? "rgba(90,209,122,.08)" : "rgba(255,255,255,.04)" }}>
    {m.image ? <img src={m.image} style={{ width: 96, height: 54, objectFit: "cover", borderRadius: 4, flexShrink: 0, opacity: 0.9 }} /> : <div style={{ width: 96, flexShrink: 0 }} />}
    <div style={{ flex: 1, minWidth: 0 }}>
      <div style={{ display: "flex", gap: 8, alignItems: "baseline", flexWrap: "wrap" }}>
        <span style={{ fontSize: 14, fontWeight: 700 }}>{m.name}</span>
        <span style={{ fontSize: 11, color: SOURCE[m.source]?.color }}>{SOURCE[m.source]?.name}</span>
        {m.also.map((a) => <span key={a.source} style={{ fontSize: 11, color: SOURCE[a.source]?.color }}>+ {SOURCE[a.source]?.name}</span>)}
        <span style={{ fontSize: 11, opacity: 0.6 }}>{KIND_TEXT[m.kind] ?? m.kind}{m.category ? ` (${m.category})` : ""}</span>
        {m.curated ? <span style={{ fontSize: 11, color: OK }}>✔ en GameFix</span> : null}
      </div>
      {m.summary ? <div style={{ fontSize: 12, opacity: 0.75, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{m.summary}</div> : null}
      <div style={{ fontSize: 11, opacity: 0.55 }}>
        {[m.author && `de ${m.author}`, m.version && `v${m.version.replace(/^v/i, "")}`, m.downloads ? `${num(m.downloads)} descargas` : "",
          m.likes ? `${num(m.likes)} ♥` : "", m.updated ? `actualizado ${ago(m.updated)}` : ""].filter(Boolean).join(" · ")}
      </div>
    </div>
    <DialogButton style={{ width: "auto", minWidth: 0, padding: "0 14px", alignSelf: "center" }} onClick={() => open(m.url)}>Ver <FaExternalLinkAlt /></DialogButton>
  </Focusable>
);

export const ModsView = ({ appid, name }: { appid: string; name: string }) => {
  const [res, setRes] = useState<SearchRes | null>(null);
  const [busy, setBusy] = useState(false);
  const [kind, setKind] = useState("");
  const [src, setSrc] = useState("");
  const load = useCallback((refresh: boolean) => {
    setBusy(true);
    buscar(appid, name, refresh).then((r) => { setRes(r); setBusy(false); }, (e) => { setRes({ ok: false, msg: String(e) } as SearchRes); setBusy(false); });
  }, [appid, name]);
  useEffect(() => { setRes(null); setKind(""); setSrc(""); load(false); }, [load]);

  if (!res) return <div style={{ opacity: 0.7 }}>Buscando mods de {name} en Nexus, GameBanana y ModDB…</div>;
  if (res.ok === false) return <div>Error: {res.msg}</div>;
  const kinds = Array.from(new Set(res.items.map((m) => m.kind)));
  const shown = res.items.filter((m) => (!kind || m.kind === kind) && (!src || m.source === src || m.also.some((a) => a.source === src)));
  const db = res.db ?? {};
  return (
    <div>
      {db.estado_base?.resumen ? <div style={{ fontSize: 13, opacity: 0.8, marginBottom: 10 }}>Sin tocar: {db.estado_base.resumen}</div> : null}
      <DbBlock title="Probado y en GameFix" icon={<FaStar />} color={OK} list={db.curados} showState />
      <DbBlock title="Por probar" icon={<FaFlask />} color={WARN} list={db.por_probar} />
      <DbBlock title="Mejor evitar" icon={<FaTimesCircle />} color={BAD} list={db.evitar} />
      {!db.curados?.length && !db.por_probar?.length ? <div style={{ fontSize: 12, opacity: 0.6, marginBottom: 10 }}>Este juego aún no tiene ficha en la base de datos de GameFix.</div> : null}

      <div style={{ display: "flex", alignItems: "center", gap: 10, margin: "14px 0 6px" }}>
        <div style={{ flex: 1, fontSize: 12, fontWeight: 700, opacity: 0.75 }}>
          DE LA COMUNIDAD ({shown.length}) <span style={{ fontWeight: 400, opacity: 0.8 }}>· {ago(res.at)}</span>
        </div>
        <DialogButton style={{ width: "auto", minWidth: 0, padding: "0 14px", fontSize: 12 }} disabled={busy} onClick={() => load(true)}>{busy ? "Buscando…" : "Actualizar"}</DialogButton>
      </div>
      <div style={{ fontSize: 11, opacity: 0.65, marginBottom: 8 }}>
        {Object.entries(res.sources).map(([k, s]) => `${SOURCE[k]?.name ?? k}: ${s.ok ? s.count : "—"}`).join(" · ")}
        {Object.values(res.sources).some((s) => !s.ok) ? ` · ${Object.entries(res.sources).filter(([, s]) => !s.ok).map(([k, s]) => `${SOURCE[k]?.name}: ${s.msg}`).join("; ")}` : ""}
      </div>
      <Focusable style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 6 }} flow-children="horizontal">
        <Pill on={!src} label="Todas las webs" onClick={() => setSrc("")} />
        {Object.keys(res.sources).filter((k) => res.sources[k].ok).map((k) => <Pill key={k} on={src === k} label={SOURCE[k]?.name ?? k} color={SOURCE[k]?.color} onClick={() => setSrc(src === k ? "" : k)} />)}
      </Focusable>
      <Focusable style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 10 }} flow-children="horizontal">
        <Pill on={!kind} label="Todo" onClick={() => setKind("")} />
        {kinds.map((k) => <Pill key={k} on={kind === k} label={KIND_TEXT[k] ?? k} onClick={() => setKind(kind === k ? "" : k)} />)}
      </Focusable>
      <div style={{ fontSize: 11, opacity: 0.55, marginBottom: 8 }}>«Ver» abre la página del mod para descargarlo. Si lo pruebas y funciona, lo convertimos en receta y se instalará solo.</div>
      {shown.slice(0, 60).map((m) => <ModCard key={m.source + m.id} m={m} />)}
      {shown.length > 60 ? <div style={{ fontSize: 12, opacity: 0.6 }}>…y {shown.length - 60} más: filtra por clase o por web.</div> : null}
    </div>
  );
};
