// GameFix · página completa dentro de Steam (/gamefix). Juegos a la izquierda; a la derecha, la pila de parches del juego
// elegido en orden de carga: qué hace cada uno, qué toca, de qué depende, con qué choca, si funciona (ficha de la receta
// y tu propia opinión) y sus acciones. Se llega desde el panel del QAM y desde «Ver arreglos» en la página del juego.
import { toaster } from "@decky/api";
import { DialogButton, Focusable, Navigation } from "@decky/ui";
import { useCallback, useEffect, useState, type ReactNode } from "react";
import { FaCheck, FaExclamationTriangle, FaLink, FaSave, FaWrench } from "react-icons/fa";

import { applyMany, lista, opinar, runFix, STATE_COLOR } from "./fixui";
import { CloudsView } from "./clouds";
import { modsJuegos, ModsView, type ModGame } from "./mods";
import { ago, partidasAuto, partidasJuegos, saveSummary, SavesView, useSaves, type SaveGame, type SaveGames } from "./saves";
import {
  CATEGORY_TEXT, COMPAT_COLOR, COMPAT_TEXT, gameVerdict, groupByGame, pending, STATE_TEXT, type Fix, type GameGroup, type Lista,
} from "./logic";

export const PAGE_ROUTE = "/gamefix";
let wanted = "";
let wantedMode: Mode = "parches";
type Mode = "parches" | "partidas" | "mods";

/** Abre la página (opcionalmente en un juego y en una pestaña) y cierra el QAM si estaba abierto. */
export function openGameFix(appid = "", mode: Mode = "parches") {
  wanted = appid;
  wantedMode = mode;
  try { Navigation.CloseSideMenus(); } catch { /* ya */ }
  Navigation.Navigate(PAGE_ROUTE);
}

const TONE = { ok: STATE_COLOR.aplicado, pend: STATE_COLOR.sin_aplicar, warn: STATE_COLOR.modificado, off: STATE_COLOR.no_instalado };

/** Acento por segmentos: uno por parche, con el color y brillo de su estado (el diseño elegido para la página del juego). */
export const Segments = ({ fixes, height = "100%" }: { fixes: Fix[]; height?: number | string }) => (
  <div style={{ width: 3, height, display: "flex", flexDirection: "column", gap: 3, flexShrink: 0 }}>
    {fixes.map((f) => (
      <div key={f.id} style={{ flex: 1, borderRadius: 3, background: STATE_COLOR[f.state], boxShadow: `0 0 8px 1px ${STATE_COLOR[f.state]}99` }} />
    ))}
  </div>
);

const Chip = ({ text, color = "rgba(255,255,255,.55)", fill = false }: { text: string; color?: string; fill?: boolean }) => (
  <span style={{ display: "inline-block", padding: "1px 9px", borderRadius: 10, fontSize: 11, fontWeight: 600, whiteSpace: "nowrap",
                 color: fill ? "#0e141b" : color, background: fill ? color : "transparent", border: `1px solid ${color}` }}>{text}</span>
);

const Line = ({ icon, children, color }: { icon?: ReactNode; children: ReactNode; color?: string }) => (
  <div style={{ display: "flex", gap: 8, alignItems: "baseline", fontSize: 12, lineHeight: 1.4, color: color ?? "rgba(255,255,255,.72)" }}>
    <span style={{ width: 14, flexShrink: 0, opacity: 0.8 }}>{icon}</span><span style={{ minWidth: 0 }}>{children}</span>
  </div>
);

function primaryAction(f: Fix): [string, boolean] | null {
  if (f.requires_missing?.length) return null;
  if ((f.relations?.conflicts ?? []).some((c) => c.applied)) return null;
  if (f.state === "sin_aplicar") return ["Aplicar", false];
  if (f.state === "ya_puesto") return ["Adoptar", false];
  if (f.state === "modificado") return ["Volver a aplicar", false];
  return null;
}

const FixCard = ({ f, last, busy, run, reload }: { f: Fix; last: boolean; busy: boolean; run: (f: Fix, undo: boolean) => void; reload: () => void }) => {
  const c = f.compat ?? { status: "sin_probar" as const };
  const rel = f.relations ?? { requires: [], required_by: [], conflicts: [], shared_files: [] };
  const act = primaryAction(f);
  const canUndo = (f.state === "aplicado" || f.state === "modificado") && !rel.required_by.some((r) => r.applied);
  const ch = f.changes ?? { install: 0, ini: 0, launch: false };
  const what = [ch.install ? "archivos" : "", ch.ini ? `${ch.ini} ajuste(s) .ini` : "", ch.patch ? `${ch.patch} parche(s) binario(s)` : "", ch.launch ? "opción de lanzamiento" : ""].filter(Boolean).join(" · ");
  const vote = (r: "funciona" | "problemas") => {
    const next = f.report?.result === r ? "" : r;
    opinar(f.id, next, "").then(() => { toaster.toast({ title: f.name, body: next ? (next === "funciona" ? "Anotado: te funciona" : "Anotado: da problemas") : "Opinión borrada" }); reload(); });
  };
  return (
    <div style={{ display: "flex", gap: 14 }}>
      {/* número de orden y línea de la pila */}
      <div style={{ display: "flex", flexDirection: "column", alignItems: "center", width: 26, flexShrink: 0 }}>
        <div style={{ width: 26, height: 26, borderRadius: "50%", display: "flex", alignItems: "center", justifyContent: "center",
                      fontSize: 13, fontWeight: 700, color: "#0e141b", background: STATE_COLOR[f.state], boxShadow: `0 0 10px ${STATE_COLOR[f.state]}88` }}>
          {f.order ?? ""}
        </div>
        {!last ? <div style={{ flex: 1, width: 2, margin: "4px 0", background: "rgba(255,255,255,.14)" }} /> : null}
      </div>
      <div style={{ flex: 1, minWidth: 0, marginBottom: 14, padding: "10px 14px", borderRadius: 6, background: "rgba(255,255,255,.045)" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
          <span style={{ fontSize: 16, fontWeight: 700 }}>{f.name}</span>
          {f.category ? <Chip text={CATEGORY_TEXT[f.category] ?? f.category} /> : null}
          <span style={{ flex: 1 }} />
          <Chip text={STATE_TEXT[f.state]} color={STATE_COLOR[f.state]} />
        </div>
        {f.description ? <div style={{ fontSize: 12, lineHeight: 1.4, opacity: 0.8, margin: "6px 0" }}>{f.description}</div> : null}
        <Line icon={<FaCheck />} color={COMPAT_COLOR[c.status]}>
          <b>{COMPAT_TEXT[c.status]}</b>
          {[c.device, c.game_version, c.tested].filter(Boolean).length ? <span style={{ opacity: 0.75 }}> · {[c.device, c.game_version, c.tested].filter(Boolean).join(" · ")}</span> : null}
          {c.notes ? <div style={{ opacity: 0.7, color: "rgba(255,255,255,.7)" }}>{c.notes}</div> : null}
        </Line>
        {f.report?.result ? (
          <Line icon={<FaCheck />} color={f.report.result === "funciona" ? COMPAT_COLOR.funciona : COMPAT_COLOR.parcial}>
            Tú: {f.report.result === "funciona" ? "te funciona" : "te da problemas"}{f.report.at ? ` (${new Date(f.report.at * 1000).toLocaleDateString()})` : ""}
          </Line>
        ) : null}
        {what ? <Line icon={<FaWrench />}>Cambia: {what}{f.source_detail ? <span style={{ opacity: 0.6 }}> · {f.source_detail}</span> : null}</Line> : null}
        {rel.requires.length ? (
          <Line icon={<FaLink />} color={rel.requires.every((r) => r.ok) ? undefined : STATE_COLOR.sin_aplicar}>
            Necesita: {rel.requires.map((r) => `${r.name} ${r.ok ? "✔" : "(sin aplicar)"}`).join(", ")}
          </Line>
        ) : null}
        {rel.required_by.length ? <Line icon={<FaLink />}>Lo usan: {rel.required_by.map((r) => r.name + (r.applied ? " ✔" : "")).join(", ")}</Line> : null}
        {rel.conflicts.length ? (
          <Line icon={<FaExclamationTriangle />} color="#ff6b6b">No compatible con: {rel.conflicts.map((r) => r.name + (r.applied ? " (aplicado)" : "")).join(", ")}</Line>
        ) : null}
        {rel.shared_files.length ? <Line icon={<FaLink />}>Comparte con otro parche: {rel.shared_files.join(", ")}</Line> : null}
        {f.state === "modificado" && f.changed?.length ? <Line icon={<FaExclamationTriangle />} color={STATE_COLOR.modificado}>Cambiados: {f.changed.slice(0, 4).join(", ")}</Line> : null}
        {f.notes ? <div style={{ fontSize: 12, opacity: 0.6, marginTop: 4 }}>{f.notes}</div> : null}
        {f.installed ? (
          <Focusable style={{ display: "flex", gap: 8, marginTop: 10, flexWrap: "wrap" }} flow-children="horizontal">
            {act ? <DialogButton style={{ width: "auto", minWidth: 140 }} disabled={busy} onClick={() => run(f, act[1])}>{busy ? "Trabajando…" : act[0]}</DialogButton> : null}
            {canUndo ? <DialogButton style={{ width: "auto", minWidth: 120 }} disabled={busy} onClick={() => run(f, true)}>Deshacer</DialogButton> : null}
            {f.state === "aplicado" || f.state === "modificado" ? (
              <>
                <DialogButton style={{ width: "auto", minWidth: 0, padding: "0 14px", opacity: f.report?.result === "funciona" ? 1 : 0.7 }} onClick={() => vote("funciona")}>
                  {f.report?.result === "funciona" ? "✔ " : ""}Me funciona
                </DialogButton>
                <DialogButton style={{ width: "auto", minWidth: 0, padding: "0 14px", opacity: f.report?.result === "problemas" ? 1 : 0.7 }} onClick={() => vote("problemas")}>
                  {f.report?.result === "problemas" ? "✔ " : ""}Da problemas
                </DialogButton>
              </>
            ) : null}
            {!act && !canUndo && f.requires_missing?.length ? <span style={{ fontSize: 12, color: STATE_COLOR.sin_aplicar, alignSelf: "center" }}>Aplica antes lo que necesita</span> : null}
            {!canUndo && rel.required_by.some((r) => r.applied) && (f.state === "aplicado" || f.state === "modificado") ? (
              <span style={{ fontSize: 12, opacity: 0.6, alignSelf: "center" }}>Para deshacerlo, deshaz antes lo que lo usa</span>
            ) : null}
          </Focusable>
        ) : null}
      </div>
    </div>
  );
};

const GameRow = ({ g, selected, onPick }: { g: GameGroup; selected: boolean; onPick: () => void }) => {
  const v = gameVerdict(g.fixes);
  return (
    <DialogButton onClick={onPick} onGamepadFocus={onPick}
      style={{ display: "flex", alignItems: "stretch", gap: 10, padding: "8px 10px", marginBottom: 6, minWidth: 0, width: "100%",
               textAlign: "left", background: selected ? "rgba(255,255,255,.14)" : "rgba(255,255,255,.04)" }}>
      <Segments fixes={g.fixes} height="auto" />
      <div style={{ minWidth: 0 }}>
        <div style={{ fontSize: 14, fontWeight: 600, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{g.game}</div>
        <div style={{ fontSize: 11, color: TONE[v.tone] }}>{v.text}</div>
      </div>
    </DialogButton>
  );
};

const Tab = ({ on, label, onClick }: { on: boolean; label: string; onClick: () => void }) => (
  <DialogButton onClick={onClick} style={{ flex: 1, minWidth: 0, padding: "4px 0", fontSize: 14,
    background: on ? "rgba(255,255,255,.18)" : "rgba(255,255,255,.04)", fontWeight: on ? 700 : 400 }}>{label}</DialogButton>
);

const SaveRow = ({ g, selected, onPick }: { g: SaveGame; selected: boolean; onPick: () => void }) => (
  <DialogButton onClick={onPick} onGamepadFocus={onPick}
    style={{ display: "flex", alignItems: "center", gap: 10, padding: "6px 10px", marginBottom: 5, minWidth: 0, width: "100%",
             textAlign: "left", background: selected ? "rgba(255,255,255,.14)" : "rgba(255,255,255,.04)" }}>
    <FaSave style={{ flexShrink: 0, color: g.backups ? "#5ad17a" : "#8b929a", opacity: g.installed ? 1 : 0.5 }} />
    <div style={{ minWidth: 0 }}>
      <div style={{ fontSize: 13, fontWeight: 600, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis", opacity: g.installed ? 1 : 0.6 }}>{g.name}</div>
      <div style={{ fontSize: 11, opacity: 0.6 }}>{g.backups ? `${g.backups} copia(s) · ${ago(g.last)}` : g.known === null ? "toca para ver" : "sin copias"}{g.installed ? "" : " · no instalado"}</div>
    </div>
  </DialogButton>
);

/** Línea de partidas bajo la cabecera de parches: estado de un vistazo y salto a la pestaña Partidas. */
const SavesLine = ({ appid, go }: { appid: string; go: () => void }) => {
  const { st } = useSaves(appid);
  const s = saveSummary(st);
  if (!s) return null;
  return (
    <DialogButton onClick={go} style={{ width: "auto", minWidth: 0, padding: "4px 12px", marginBottom: 14, fontSize: 12, color: s.color,
                                        display: "inline-flex", alignItems: "center", gap: 8 }}>
      <FaSave /> {s.text} · ver partidas
    </DialogButton>
  );
};

export const GameFixPage = () => {
  const [data, setData] = useState<Lista | null>(null);
  const [err, setErr] = useState("");
  const [sel, setSel] = useState(wanted);
  const [busy, setBusy] = useState("");
  const [mode, setMode] = useState<Mode>(wantedMode);
  const [sg, setSg] = useState<SaveGames | null>(null);
  const [ssel, setSsel] = useState(wanted);
  const [mg, setMg] = useState<ModGame[] | null>(null);
  const [msel, setMsel] = useState(wanted);
  useEffect(() => { if (mode === "mods" && !mg) modsJuegos().then((r) => setMg(r.games), () => setMg([])); }, [mode, mg]);
  const mcur = mg?.find((g) => g.appid === msel) ?? mg?.[0];
  const loadSaves = useCallback(() => { partidasJuegos().then(setSg, () => setSg(null)); }, []);
  useEffect(() => { if (mode === "partidas" && !sg) loadSaves(); }, [mode, sg, loadSaves]);
  const load = useCallback(() => { lista().then((d) => { setData(d); setErr(""); }, (e) => setErr(String(e))); }, []);
  useEffect(load, [load]);
  const run = useCallback((f: Fix, undo: boolean) => runFix(f, undo, setBusy, load), [load]);

  const games = data ? groupByGame(data.fixes) : [];
  const cur = games.find((g) => g.appid === sel) ?? games.find((g) => g.installed) ?? games[0];
  const todo = cur ? pending(cur.fixes).filter((f) => f.installed) : [];
  const scur = sg?.games.find((g) => g.appid === ssel) ?? sg?.games[0];
  return (
    <div style={{ display: "flex", height: "100%", boxSizing: "border-box", gap: 18, padding: "48px 2.8vw 0" }}>
      <Focusable style={{ width: 250, flexShrink: 0, overflowY: "auto", paddingBottom: 60 }} flow-children="vertical">
        <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 20, fontWeight: 700, marginBottom: 8 }}><FaWrench /> GameFix</div>
        <Focusable style={{ display: "flex", gap: 6, marginBottom: 10 }} flow-children="horizontal">
          <Tab on={mode === "parches"} label="Parches" onClick={() => setMode("parches")} />
          <Tab on={mode === "mods"} label="Mods" onClick={() => setMode("mods")} />
          <Tab on={mode === "partidas"} label="Partidas" onClick={() => setMode("partidas")} />
        </Focusable>
        {mode === "parches" ? (
          <>
            <div style={{ fontSize: 11, opacity: 0.55, marginBottom: 10 }}>{data ? `${data.version} · ${games.length} juego(s) con parches` : ""}</div>
            {games.map((g) => <GameRow key={g.appid} g={g} selected={g.appid === cur?.appid} onPick={() => setSel(g.appid)} />)}
          </>
        ) : mode === "mods" ? (
          <>
            <div style={{ fontSize: 11, opacity: 0.55, marginBottom: 8 }}>{mg ? `${mg.length} juego(s) instalados · los de la base de datos primero` : "Buscando…"}</div>
            {(mg ?? []).map((g) => (
              <DialogButton key={g.appid} onClick={() => setMsel(g.appid)} onGamepadFocus={() => setMsel(g.appid)}
                style={{ display: "block", padding: "6px 10px", marginBottom: 5, minWidth: 0, width: "100%", textAlign: "left",
                         background: g.appid === mcur?.appid ? "rgba(255,255,255,.14)" : "rgba(255,255,255,.04)" }}>
                <div style={{ fontSize: 13, fontWeight: 600, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{g.name}</div>
                <div style={{ fontSize: 11, opacity: 0.6 }}>{g.db ? "★ ficha en GameFix" : g.recipes ? `${g.recipes} receta(s)` : "buscar en la comunidad"}</div>
              </DialogButton>
            ))}
          </>
        ) : (
          <>
            <div style={{ fontSize: 11, opacity: 0.55, marginBottom: 8 }}>{sg ? "Juegos sin nube propia: los de Steam con Steam Cloud no hacen falta" : "Buscando…"}</div>
            {sg ? (
              <DialogButton style={{ width: "100%", minWidth: 0, padding: "4px 10px", marginBottom: 10, fontSize: 12, textAlign: "left" }}
                onClick={() => partidasAuto(!sg.auto).then(loadSaves)}>
                {sg.auto ? "✔ Copia automática al cerrar un juego" : "✖ Copia automática desactivada"}
              </DialogButton>
            ) : null}
            {sg ? (
              <DialogButton onClick={() => setSsel("__nubes")} onGamepadFocus={() => setSsel("__nubes")}
                style={{ width: "100%", minWidth: 0, padding: "6px 10px", marginBottom: 10, textAlign: "left", fontSize: 13,
                         background: ssel === "__nubes" ? "rgba(255,255,255,.14)" : "rgba(255,255,255,.04)" }}>
                ☁ Nubes y copia externa · {(sg.clouds?.length ?? 0) + (sg.mirror ? 1 : 0)} activa(s)
              </DialogButton>
            ) : null}
            {(["steam", "forge", "otro"] as const).map((k) => {
              const list = (sg?.games ?? []).filter((g) => (g.kind ?? "steam") === k);
              if (!list.length) return null;
              return (
                <div key={k}>
                  <div style={{ fontSize: 11, fontWeight: 700, opacity: 0.6, margin: "10px 0 5px" }}>
                    {k === "steam" ? `DE STEAM, SIN STEAM CLOUD (${list.length})` : k === "forge" ? `DE FORGEINATOR (${list.length})` : `QUE NO SON DE STEAM (${list.length})`}
                  </div>
                  {list.map((g) => <SaveRow key={g.appid} g={g} selected={g.appid === scur?.appid} onPick={() => setSsel(g.appid)} />)}
                </div>
              );
            })}
          </>
        )}
      </Focusable>
      <Focusable style={{ flex: 1, minWidth: 0, overflowY: "scroll", paddingBottom: 70 }} flow-children="vertical">
        {mode === "mods" ? (
          !mg ? <div>Buscando tus juegos…</div> : !mcur ? <div>No hay juegos de Steam instalados.</div> : (
            <>
              <div style={{ display: "flex", alignItems: "center", gap: 14, marginBottom: 12 }}>
                <div style={{ flex: 1, fontSize: 22, fontWeight: 700 }}>{mcur.name}</div>
                <DialogButton style={{ width: "auto", minWidth: 0, padding: "0 16px" }} onClick={() => Navigation.Navigate(`/library/app/${mcur.appid}`)}>Ir al juego</DialogButton>
              </div>
              <ModsView key={mcur.appid} appid={mcur.appid} name={mcur.name} />
            </>
          )
        ) : mode === "partidas" ? (
          sg && ssel === "__nubes" ? <CloudsView mirror={sg.mirror} onChange={loadSaves} /> :
          !sg ? <div>Buscando tus juegos…</div> : !scur ? <div>{sg.manifest ? "Ningún juego instalado con partidas conocidas." : "Instala Ludusavi para que GameFix sepa dónde guarda cada juego."}</div> : (
            <>
              <div style={{ display: "flex", alignItems: "center", gap: 14, marginBottom: 14 }}>
                <div style={{ flex: 1, fontSize: 22, fontWeight: 700 }}>{scur.name}</div>
                {scur.installed ? <DialogButton style={{ width: "auto", minWidth: 0, padding: "0 16px" }} onClick={() => Navigation.Navigate(`/library/app/${scur.appid}`)}>Ir al juego</DialogButton> : null}
              </div>
              <SavesView key={scur.appid} appid={scur.appid} name={scur.name} installed={scur.installed} onChange={loadSaves}
                dest={[sg.mirror ? sg.mirror.replace(/^~\//, "") : "", ...(sg.clouds ?? [])].filter(Boolean).join(" · ")} />
            </>
          )
        ) : err ? <div>Error: {err}</div> : !data ? <div>Buscando tus juegos…</div> : !cur ? <div>No hay recetas.</div> : (
          <>
            <div style={{ display: "flex", alignItems: "center", gap: 14, marginBottom: 14 }}>
              <Segments fixes={cur.fixes} height={44} />
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ fontSize: 22, fontWeight: 700 }}>{cur.game}</div>
                <div style={{ fontSize: 13, color: TONE[gameVerdict(cur.fixes).tone] }}>
                  {gameVerdict(cur.fixes).text} · {cur.fixes.length} parche(s) en orden de carga
                </div>
              </div>
              {todo.length > 1 ? <DialogButton style={{ width: "auto", minWidth: 180 }} disabled={!!busy} onClick={() => applyMany(todo, setBusy, load)}>Aplicar {todo.length} pendientes</DialogButton> : null}
              {cur.installed ? <DialogButton style={{ width: "auto", minWidth: 0, padding: "0 16px" }} onClick={() => Navigation.Navigate(`/library/app/${cur.appid}`)}>Ir al juego</DialogButton> : null}
            </div>
            <SavesLine key={"s" + cur.appid} appid={cur.appid} go={() => { setSsel(cur.appid); setMode("partidas"); }} />
            {!cur.installed ? <div style={{ fontSize: 13, opacity: 0.7, marginBottom: 12 }}>Instala el juego en Steam para poder aplicar sus parches.</div> : null}
            {cur.fixes.map((f, i) => <FixCard key={f.id} f={f} last={i === cur.fixes.length - 1} busy={busy === f.id} run={run} reload={load} />)}
          </>
        )}
      </Focusable>
    </div>
  );
};
