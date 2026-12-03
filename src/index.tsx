// GameFix · panel del plugin de Decky. Un bloque por juego con receta: estado y la acción que toca (Aplicar, Adoptar,
// Deshacer). Antes de cambiar nada se pide una prueba al backend y se enseña qué va a pasar en un diálogo de confirmación.
import { callable, definePlugin, toaster } from "@decky/api";
import { ButtonItem, ConfirmModal, Field, PanelSection, PanelSectionRow, showModal, staticClasses } from "@decky/ui";
import { useCallback, useEffect, useState } from "react";
import { FaWrench } from "react-icons/fa";

import { STATE_TEXT, summary, type Fix, type Lista, type Res, type State } from "./logic";

const lista = callable<[], Lista>("lista");
const aplicar = callable<[string, boolean], Res>("aplicar");
const deshacer = callable<[string, boolean], Res>("deshacer");

const STATE_COLOR: Record<State, string> = {
  no_instalado: "#8b929a", sin_aplicar: "#f5c542", ya_puesto: "#7cc4ff", aplicado: "#5ad17a", modificado: "#ff9b54",
};

function confirmar(title: string, lines: string[], ok: string, onOK: () => void) {
  showModal(
    <ConfirmModal strTitle={title} strOKButtonText={ok} strCancelButtonText="Cancelar" onOK={onOK}>
      {lines.map((l, i) => <div key={i} style={{ marginBottom: 6 }}>{l}</div>)}
    </ConfirmModal>,
  );
}

const FixBlock = ({ f, busy, run }: { f: Fix; busy: boolean; run: (f: Fix, undo: boolean) => void }) => {
  const actions: Array<[string, boolean]> = [];
  if (f.state === "sin_aplicar") actions.push(["Aplicar", false]);
  if (f.state === "ya_puesto") actions.push(["Adoptar (registrar sin copiar)", false]);
  if (f.state === "modificado") actions.push(["Volver a aplicar", false]);
  if (f.state === "aplicado" || f.state === "modificado") actions.push(["Deshacer", true]);
  return (
    <PanelSection title={f.game}>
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
      {f.notes ? <PanelSectionRow><div style={{ fontSize: 12, opacity: 0.8 }}>{f.notes}</div></PanelSectionRow> : null}
      {actions.map(([label, undo]) => (
        <PanelSectionRow key={label}>
          <ButtonItem layout="below" disabled={busy} onClick={() => run(f, undo)}>{busy ? "Trabajando…" : label}</ButtonItem>
        </PanelSectionRow>
      ))}
    </PanelSection>
  );
};

const Content = () => {
  const [data, setData] = useState<Lista | null>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState("");

  const load = useCallback(() => {
    lista().then((d) => { setData(d); setErr(""); }, (e) => setErr(String(e)));
  }, []);
  useEffect(load, [load]);

  const run = useCallback((f: Fix, undo: boolean) => {
    const fn = undo ? deshacer : aplicar;
    setBusy(f.id);
    fn(f.id, true).then((pre) => {
      setBusy("");
      if (!pre.ok) { toaster.toast({ title: f.game, body: pre.error || "No se pudo" }); return; }
      const title = undo ? `Deshacer en ${f.game}` : `${f.name} en ${f.game}`;
      confirmar(title, summary(pre.report), undo ? "Deshacer" : (f.state === "ya_puesto" ? "Adoptar" : "Aplicar"), () => {
        setBusy(f.id);
        fn(f.id, false).then((r) => {
          setBusy("");
          toaster.toast({ title: f.game, body: r.ok ? (undo ? "Vuelve a su estado original" : (f.state === "ya_puesto" ? "Parche registrado: ya puedes deshacerlo desde aquí" : "Parche aplicado")) : (r.error || "No se pudo") });
          load();
        }, (e) => { setBusy(""); toaster.toast({ title: f.game, body: String(e) }); });
      });
    }, (e) => { setBusy(""); toaster.toast({ title: f.game, body: String(e) }); });
  }, [load]);

  if (err) return <PanelSection><PanelSectionRow><div>Error: {err}</div></PanelSectionRow></PanelSection>;
  if (!data) return <PanelSection><PanelSectionRow><div>Buscando tus juegos…</div></PanelSectionRow></PanelSection>;
  const mine = data.fixes.filter((f) => f.installed);
  const others = data.fixes.filter((f) => !f.installed);
  return (
    <>
      {mine.length ? mine.map((f) => <FixBlock key={f.id} f={f} busy={busy === f.id} run={run} />) : (
        <PanelSection><PanelSectionRow><div>Ninguno de tus juegos instalados tiene un arreglo todavía.</div></PanelSectionRow></PanelSection>
      )}
      {others.length ? (
        <PanelSection title="Otros arreglos (juego no instalado)">
          {others.map((f) => (
            <PanelSectionRow key={f.id}>
              <Field label={f.game} description={f.name} focusable bottomSeparator="none" />
            </PanelSectionRow>
          ))}
        </PanelSection>
      ) : null}
      <PanelSection>
        <PanelSectionRow><ButtonItem layout="below" onClick={load}>Volver a comprobar</ButtonItem></PanelSectionRow>
        <PanelSectionRow>
          <div style={{ fontSize: 11, opacity: 0.6 }}>GameFix {data.version} · parches locales en: {data.mods_dirs.join(", ")}</div>
        </PanelSectionRow>
      </PanelSection>
    </>
  );
};

export default definePlugin(() => ({
  name: "GameFix",
  titleView: <div className={staticClasses.Title}>GameFix</div>,
  content: <Content />,
  icon: <FaWrench />,
  onDismount() {},
}));
