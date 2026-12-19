// GameFix · partidas: estado de las partidas de un juego, sus copias y restaurar. Se usa en la página completa (pestaña
// «Partidas») y en la franja de la página del juego. Las copias automáticas al cerrar un juego las pide index.tsx.
import { callable, FileSelectionType, openFilePicker, toaster } from "@decky/api";
import { ConfirmModal, DialogButton, Focusable, showModal } from "@decky/ui";
import { useCallback, useEffect, useState } from "react";
import { FaHistory, FaSave } from "react-icons/fa";

export interface SaveFile { name: string; size: number; mtime: number }
export interface Backup { id: string; at: number; reason: string; reason_text: string; files: SaveFile[]; size: number; game?: string }
export interface SaveStatus {
  ok?: boolean; msg?: string; appid: string; known: boolean; source: string; proton: boolean; files: SaveFile[];
  backups: Backup[]; up_to_date: boolean; manifest: boolean;
  shortcut?: boolean; cloud_steam?: boolean; custom?: string[]; game_dir?: string; forge?: boolean; declared?: number;
}
export interface SaveGame { appid: string; name: string; installed: boolean; backups: number; last: number; kind?: "steam" | "otro" | "forge"; cloud?: boolean; known?: boolean | null }
export interface SaveGames { games: SaveGame[]; manifest: boolean; auto: boolean; mirror: string; clouds?: string[]; ok?: boolean; msg?: string }

export const partidas = callable<[string], SaveStatus>("partidas");
export const partidasJuegos = callable<[], SaveGames>("partidas_juegos");
export const partidasCopia = callable<[string, string], { ok: boolean; same?: boolean; empty?: boolean; msg?: string; id?: string }>("partidas_copia");
const partidasRestaurar = callable<[string, string], { ok: boolean; msg?: string; restored?: number }>("partidas_restaurar");
const partidasCarpeta = callable<[string, string], { ok: boolean; msg?: string; custom?: string[] }>("partidas_carpeta");
export const partidasAuto = callable<[boolean], { ok: boolean; auto?: boolean }>("partidas_auto");

const OK = "#5ad17a", PEND = "#f5c542", OFF = "#8b929a";
const SOURCE: Record<string, string> = { elegida: "carpeta que elegiste", receta: "receta de GameFix", forgeinator: "datos de Forgeinator", ludusavi: "base de datos de Ludusavi" };

export function ago(at: number): string {
  if (!at) return "nunca";
  const s = Math.max(0, Date.now() / 1000 - at);
  if (s < 60) return "hace un momento";
  if (s < 3600) return `hace ${Math.round(s / 60)} min`;
  if (s < 86400) return `hace ${Math.round(s / 3600)} h`;
  if (s < 86400 * 30) return `hace ${Math.round(s / 86400)} día(s)`;
  return new Date(at * 1000).toLocaleDateString();
}

/** «<winDocuments>/GTA3 User Files/GTA3sf3.b» → «GTA3 User Files/GTA3sf3.b» (lo legible). */
export const shortName = (n: string) => n.replace(/^<[A-Za-z]+>\//, "").split("/").slice(-2).join("/");
const kb = (b: number) => (b < 1024 * 1024 ? `${Math.max(1, Math.round(b / 1024))} KB` : `${(b / 1048576).toFixed(1)} MB`);

/** Una línea de resumen para la franja de la página del juego y para la cabecera de parches. */
export function saveSummary(s: SaveStatus | null): { text: string; color: string } | null {
  if (!s || !s.known) return null;
  if (s.cloud_steam && !s.custom?.length && !s.backups.length) return null;  // 0.7.0: Steam ya guarda sus partidas
  const last = s.backups[0];
  if (!s.files.length && !last) return { text: "Partidas: todavía no hay ninguna", color: OFF };
  if (!last) return { text: "Partidas: sin copia", color: PEND };
  return { text: `Partidas: copia ${ago(last.at)}${s.up_to_date ? " ✔" : " · hay cambios sin copiar"}`, color: s.up_to_date ? OK : PEND };
}

export function useSaves(appid: string) {
  const [st, setSt] = useState<SaveStatus | null>(null);
  const load = useCallback(() => { partidas(appid).then(setSt, () => setSt(null)); }, [appid]);
  useEffect(load, [load]);
  return { st, load };
}

export const SavesView = ({ appid, name, installed, onChange, dest }: { appid: string; name: string; installed: boolean; onChange?: () => void; dest?: string }) => {
  const { st, load } = useSaves(appid);
  const [busy, setBusy] = useState(false);
  const reload = () => { load(); onChange?.(); };
  const copy = () => {
    setBusy(true);
    partidasCopia(appid, "manual").then((r) => { setBusy(false); toaster.toast({ title: name, body: r.msg || (r.ok ? "Copia hecha" : "No se pudo") }); reload(); },
      (e) => { setBusy(false); toaster.toast({ title: name, body: String(e) }); });
  };
  const restore = (b: Backup) => showModal(
    <ConfirmModal strTitle={`Restaurar partida de ${name}`} strOKButtonText="Restaurar" strCancelButtonText="Cancelar"
      onOK={() => {
        setBusy(true);
        partidasRestaurar(appid, b.id).then((r) => {
          setBusy(false);
          toaster.toast({ title: name, body: r.ok ? `Partida restaurada (${r.restored} archivo(s)); la anterior quedó guardada como copia` : (r.msg || "No se pudo") });
          reload();
        }, (e) => { setBusy(false); toaster.toast({ title: name, body: String(e) }); });
      }}>
      <div style={{ marginBottom: 6 }}>Se pondrá la partida del {new Date(b.at * 1000).toLocaleString()} ({b.reason_text.toLowerCase()}).</div>
      <div style={{ marginBottom: 6 }}>{b.files.map((f) => shortName(f.name)).join(", ")}</div>
      <div>Lo que tienes ahora no se pierde: antes se guarda como otra copia.</div>
    </ConfirmModal>,
  );

  const pick = () => {
    const start = st?.custom?.[0] || st?.game_dir || "/home/bazzite";
    openFilePicker(FileSelectionType.FOLDER, start, false, true).then((r) => {
      partidasCarpeta(appid, r.realpath || r.path).then((x) => {
        toaster.toast({ title: name, body: x.ok ? `Carpeta de partidas: ${x.custom?.[0] ?? ""}` : (x.msg || "No se pudo") });
        reload();
      });
    }, () => null);
  };
  const unpick = () => partidasCarpeta(appid, "").then(() => { toaster.toast({ title: name, body: "Carpeta quitada: vuelve a la detección automática" }); reload(); });

  if (!st) return <div style={{ opacity: 0.7 }}>Buscando partidas…</div>;
  if (st.ok === false) return <div>Error: {st.msg}</div>;
  const sum = saveSummary(st);
  return (
    <div>
      <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 12 }}>
        <FaSave style={{ fontSize: 22, color: sum?.color ?? OFF }} />
        <div style={{ flex: 1, minWidth: 0 }}>
          <div style={{ fontSize: 15, fontWeight: 700, color: sum?.color ?? OFF }}>{sum?.text ?? "No sé dónde guarda este juego sus partidas"}</div>
          <div style={{ fontSize: 12, opacity: 0.6 }}>
            {st.forge && st.source === "forgeinator" && !st.custom?.length ? `Forgeinator declara ${st.declared ?? 0} sitio(s) de partidas y las conserva al actualizar; GameFix las copia. Claves, cachés y registros nunca se copian.` :
              st.forge && !st.known ? "Forgeinator todavía no dice dónde guarda este juego (se sabrá con su próxima versión): puedes elegir su carpeta de partidas" :
              st.known ? `Ubicación: ${SOURCE[st.source] ?? st.source}${st.proton ? " · dentro del prefijo de Proton (se borra al desinstalar)" : ""}` :
              "No sé dónde guarda este juego: elige su carpeta de partidas"}
          </div>
        </div>
        {st.known && installed ? <DialogButton style={{ width: "auto", minWidth: 170 }} disabled={busy || !st.files.length} onClick={copy}>{busy ? "Trabajando…" : "Hacer copia ahora"}</DialogButton> : null}
      </div>
      {st.cloud_steam && !st.custom?.length ? (
        <div style={{ fontSize: 13, color: OK, margin: "-4px 0 12px 34px" }}>☁ Este juego guarda sus partidas en Steam Cloud: GameFix no hace copias al cerrarlo.</div>
      ) : null}
      {installed ? (
        <Focusable style={{ display: "flex", gap: 8, alignItems: "center", margin: "-4px 0 12px 34px", flexWrap: "wrap" }} flow-children="horizontal">
          {st.custom?.length ? <span style={{ fontSize: 12, opacity: 0.75 }}>Carpeta elegida: {st.custom[0]}</span> : null}
          <DialogButton style={{ width: "auto", minWidth: 0, padding: "0 14px", fontSize: 13 }} onClick={pick}>
            {st.custom?.length ? "Cambiar carpeta" : st.known ? "Usar otra carpeta" : "Elegir carpeta de partidas"}
          </DialogButton>
          {st.custom?.length ? <DialogButton style={{ width: "auto", minWidth: 0, padding: "0 14px", fontSize: 13 }} onClick={unpick}>Quitar</DialogButton> : null}
        </Focusable>
      ) : null}

      {dest ? <div style={{ fontSize: 12, color: OK, margin: "-4px 0 12px 34px" }}>☁ Las copias también van a: {dest}</div> : null}
      {st.files.length ? (
        <div style={{ padding: "8px 12px", borderRadius: 6, background: "rgba(255,255,255,.045)", marginBottom: 14 }}>
          <div style={{ fontSize: 12, fontWeight: 700, opacity: 0.7, marginBottom: 4 }}>AHORA EN EL JUEGO</div>
          {st.files.map((f) => (
            <div key={f.name} style={{ display: "flex", fontSize: 12, gap: 10, opacity: 0.85 }}>
              <span style={{ flex: 1, minWidth: 0, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{shortName(f.name)}</span>
              <span style={{ opacity: 0.6 }}>{kb(f.size)}</span><span style={{ opacity: 0.6, width: 110, textAlign: "right" }}>{ago(f.mtime)}</span>
            </div>
          ))}
        </div>
      ) : null}

      <div style={{ fontSize: 12, fontWeight: 700, opacity: 0.7, marginBottom: 6 }}>COPIAS ({st.backups.length})</div>
      {!st.backups.length ? <div style={{ fontSize: 13, opacity: 0.6 }}>Aún no hay copias. Se hace una sola al cerrar el juego y antes de cada parche.</div> : null}
      {st.backups.map((b, i) => (
        <Focusable key={b.id} flow-children="horizontal"
          style={{ display: "flex", alignItems: "center", gap: 12, padding: "8px 12px", marginBottom: 6, borderRadius: 6,
                   background: i === 0 ? "rgba(90,209,122,.08)" : "rgba(255,255,255,.035)" }}>
          <FaHistory style={{ opacity: 0.6 }} />
          <div style={{ flex: 1, minWidth: 0 }}>
            <div style={{ fontSize: 14 }}>{new Date(b.at * 1000).toLocaleString()} <span style={{ opacity: 0.55, fontSize: 12 }}>· {ago(b.at)}</span></div>
            <div style={{ fontSize: 12, opacity: 0.65, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
              {b.reason_text} · {b.files.length} archivo(s) · {kb(b.size)} · {b.files.map((f) => shortName(f.name).split("/").pop()).join(", ")}
            </div>
          </div>
          {installed ? <DialogButton style={{ width: "auto", minWidth: 120 }} disabled={busy} onClick={() => restore(b)}>Restaurar</DialogButton> : null}
        </Focusable>
      ))}
      {!installed && st.backups.length ? <div style={{ fontSize: 12, opacity: 0.65, marginTop: 6 }}>Instala el juego y arráncalo una vez para poder restaurar sus partidas.</div> : null}
    </div>
  );
};
