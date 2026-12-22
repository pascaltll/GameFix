// GameFix · piezas compartidas entre el panel del QAM y la sección de la página del juego (gamepage.tsx).
import { callable, toaster } from "@decky/api";
import { ButtonItem, ConfirmModal, Field, PanelSection, PanelSectionRow, showModal } from "@decky/ui";

import { STATE_TEXT, summary, type Fix, type Lista, type Res, type State } from "./logic";

export const lista = callable<[], Lista>("lista");
const aplicar = callable<[string, boolean], Res>("aplicar");
const deshacer = callable<[string, boolean], Res>("deshacer");
const lanzamiento = callable<[string, string], { ok: boolean; value?: string; appid?: number; error?: string }>("lanzamiento");
export const blog = callable<[string], void>("log");
export const controles = callable<[string, string], { ok: boolean; svg?: string; juego?: string; error?: string }>("controles");

// Opciones de lanzamiento de un juego de Steam (las lee Steam; el backend no puede).
interface AppsApi { RegisterForAppDetails(id: number, cb: (d: { strLaunchOptions?: string }) => void): { unregister(): void }; SetAppLaunchOptions(id: number, s: string): void }
const apps = (): AppsApi => (window as unknown as { SteamClient: { Apps: AppsApi } }).SteamClient.Apps;
function getLaunch(appid: number): Promise<string> {
  return new Promise((resolve) => {
    let done = false;
    const h = apps().RegisterForAppDetails(appid, (d) => {
      if (done) return;
      done = true;
      window.setTimeout(() => { try { h.unregister(); } catch { /* ya */ } }, 0);
      resolve(String(d?.strLaunchOptions ?? ""));
    });
    window.setTimeout(() => { if (!done) { done = true; try { h.unregister(); } catch { /* ya */ } resolve(""); } }, 3000);
  });
}

export const STATE_COLOR: Record<State, string> = {
  no_instalado: "#8b929a", sin_aplicar: "#f5c542", ya_puesto: "#7cc4ff", aplicado: "#5ad17a", modificado: "#ff9b54",
};

function confirmar(title: string, lines: string[], ok: string, onOK: () => void) {
  showModal(
    <ConfirmModal strTitle={title} strOKButtonText={ok} strCancelButtonText="Cancelar" onOK={onOK}>
      {lines.map((l, i) => <div key={i} style={{ marginBottom: 6 }}>{l}</div>)}
    </ConfirmModal>,
  );
}

export const FixBlock = ({ f, busy, run, compact }: { f: Fix; busy: boolean; run: (f: Fix, undo: boolean) => void; compact?: boolean }) => {
  const actions: Array<[string, boolean]> = [];
  const blocked = !!f.requires_missing?.length;
  if (f.state === "sin_aplicar" && !blocked) actions.push(["Aplicar", false]);
  if (f.state === "ya_puesto") actions.push(["Adoptar (registrar sin copiar)", false]);
  if (f.state === "modificado") actions.push(["Volver a aplicar", false]);
  if (f.state === "aplicado" || f.state === "modificado") actions.push(["Deshacer", true]);
  return (
    <PanelSection title={compact ? undefined : f.game}>
      {/* 0.1.1: estado en su propia línea y descripción a todo lo ancho (antes el estado a la derecha la apretaba en una columna) */}
      <PanelSectionRow>
        <Field label={f.name} bottomSeparator="none" focusable={!actions.length} childrenLayout="below">
          <div style={{ display: "inline-block", padding: "2px 10px", borderRadius: 12, fontSize: 13, fontWeight: 600,
                        color: STATE_COLOR[f.state], border: `1px solid ${STATE_COLOR[f.state]}` }}>{STATE_TEXT[f.state]}</div>
        </Field>
      </PanelSectionRow>
      {f.description ? <PanelSectionRow><div style={{ fontSize: 12, lineHeight: 1.35, opacity: 0.75 }}>{f.description}</div></PanelSectionRow> : null}
      {f.state === "modificado" && f.changed?.length ? (
        <PanelSectionRow><div style={{ fontSize: 12, color: "#ff9b54" }}>Cambiados: {f.changed.slice(0, 4).join(", ")} (¿una actualización de Steam?)</div></PanelSectionRow>
      ) : null}
      {f.launch_options || f.ini || f.patch ? (
        <PanelSectionRow><div style={{ fontSize: 12, opacity: 0.8 }}>
          {f.ini ? <div>Ajustes de .ini: {f.ini}</div> : null}
          {f.patch ? <div>Parches binarios: {f.patch}</div> : null}
          {f.launch_options ? <div>Opciones de lanzamiento: <code>{f.launch?.set || f.launch_options}</code></div> : null}
        </div></PanelSectionRow>
      ) : null}
      {blocked ? <PanelSectionRow><div style={{ fontSize: 12, color: "#f5c542" }}>Aplica antes el otro arreglo de este juego (lo necesita).</div></PanelSectionRow> : null}
      {f.notes && !compact ? <PanelSectionRow><div style={{ fontSize: 12, opacity: 0.8 }}>{f.notes}</div></PanelSectionRow> : null}
      {actions.map(([label, undo]) => (
        <PanelSectionRow key={label}>
          <ButtonItem layout="below" disabled={busy} onClick={() => run(f, undo)}>{busy ? "Trabajando…" : label}</ButtonItem>
        </PanelSectionRow>
      ))}
    </PanelSection>
  );
};

async function applyLaunch(f: Fix): Promise<string> {
  if (!f.launch_options) return "";
  const appid = Number(f.appid);
  const cur = await getLaunch(appid);
  const r = await lanzamiento(f.id, cur);
  if (!r.ok || r.value === undefined) return ` · opciones de lanzamiento: ${r.error ?? "?"}`;
  if (r.value !== cur) apps().SetAppLaunchOptions(appid, r.value);
  void blog(`lanzamiento ${f.id}: «${cur}» → «${r.value}»`);
  return " · opciones de lanzamiento puestas";
}

async function undoLaunch(f: Fix, r: Res): Promise<string> {
  const rep = r.report;
  if (!rep?.launch_set) return "";
  const appid = Number(f.appid);
  const cur = await getLaunch(appid);
  if (cur.trim() !== rep.launch_set.trim()) {
    void blog(`deshacer lanzamiento ${f.id}: cambiadas a mano («${cur}»), no se tocan`);
    return " · las opciones de lanzamiento las cambiaste tú: no se tocan";
  }
  apps().SetAppLaunchOptions(appid, rep.launch_restore ?? "");
  void blog(`deshacer lanzamiento ${f.id}: «${cur}» → «${rep.launch_restore ?? ""}»`);
  return " · opciones de lanzamiento devueltas";
}


/** Prueba → diálogo con lo que va a pasar → aplicar/deshacer (+ opciones de lanzamiento). */
export function runFix(f: Fix, undo: boolean, setBusy: (id: string) => void, load: () => void) {
    const fn = undo ? deshacer : aplicar;
    setBusy(f.id);
    fn(f.id, true).then((pre) => {
      setBusy("");
      if (!pre.ok) { toaster.toast({ title: f.game, body: pre.error || "No se pudo" }); return; }
      const title = undo ? `Deshacer en ${f.game}` : `${f.name} en ${f.game}`;
      confirmar(title, summary(pre.report), undo ? "Deshacer" : (f.state === "ya_puesto" ? "Adoptar" : "Aplicar"), () => {
        setBusy(f.id);
        fn(f.id, false).then(async (r) => {
          let extra = "";
          if (r.ok) {
            try { extra = undo ? await undoLaunch(f, r) : await applyLaunch(f); } catch (e) { extra = ` · opciones de lanzamiento: ${String(e)}`; }
          }
          setBusy("");
          toaster.toast({ title: f.game, body: (r.ok ? (undo ? "Vuelve a su estado original" : (f.state === "ya_puesto" ? "Parche registrado: ya puedes deshacerlo desde aquí" : "Parche aplicado")) : (r.error || "No se pudo")) + extra });
          load();
        }, (e) => { setBusy(""); toaster.toast({ title: f.game, body: String(e) }); });
      });
    }, (e) => { setBusy(""); toaster.toast({ title: f.game, body: String(e) }); });
}

export const opinar = callable<[string, string, string], { result?: string }>("opinar");

/** Aplica varios parches seguidos en orden de carga (las pruebas de los que dependen de otros fallarían antes de
 *  aplicar el primero, por eso aquí se confirma la lista y se para en el primer error). */
export function applyMany(fixes: Fix[], setBusy: (id: string) => void, load: () => void) {
  if (!fixes.length) return;
  const game = fixes[0].game;
  const lines = fixes.map((f, i) => `${i + 1}. ${f.name}${f.state === "ya_puesto" ? " (ya puesto: solo se registra)" : ""}`);
  lines.push("Se aplican en este orden; si uno falla, se para ahí. Cada uno se puede deshacer luego.");
  confirmar(`Aplicar ${fixes.length} parche(s) en ${game}`, lines, "Aplicar todos", async () => {
    const done: string[] = [];
    for (const f of fixes) {
      setBusy(f.id);
      try {
        const r = await aplicar(f.id, false);
        if (!r.ok) { toaster.toast({ title: game, body: `${f.name}: ${r.error || "no se pudo"} (aplicados: ${done.length})` }); break; }
        try { await applyLaunch(f); } catch { /* lo dice el registro */ }
        done.push(f.name);
      } catch (e) { toaster.toast({ title: game, body: `${f.name}: ${String(e)}` }); break; }
    }
    setBusy("");
    if (done.length === fixes.length) toaster.toast({ title: game, body: `Aplicados: ${done.join(", ")}` });
    load();
  });
}
