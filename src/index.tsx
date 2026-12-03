// GameFix · panel del plugin de Decky. Un bloque por juego con receta: estado y la acción que toca (Aplicar, Adoptar,
// Deshacer). Antes de cambiar nada se pide una prueba al backend y se enseña qué va a pasar en un diálogo de confirmación.
// 0.3.0: además, una sección en la página de cada juego de Steam con receta (gamepage.tsx).
import { definePlugin, routerHook } from "@decky/api";
import { ButtonItem, Field, PanelSection, PanelSectionRow, staticClasses } from "@decky/ui";
import { useCallback, useEffect, useState } from "react";
import { FaWrench } from "react-icons/fa";

import { FixBlock, lista, runFix } from "./fixui";
import { installGamePage } from "./gamepage";
import type { Fix, Lista } from "./logic";

const Content = () => {
  const [data, setData] = useState<Lista | null>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState("");

  const load = useCallback(() => {
    lista().then((d) => { setData(d); setErr(""); }, (e) => setErr(String(e)));
  }, []);
  useEffect(load, [load]);

  const run = useCallback((f: Fix, undo: boolean) => runFix(f, undo, setBusy, load), [load]);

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

export default definePlugin(() => {
  const uninstall = installGamePage(routerHook);
  return {
  name: "GameFix",
  titleView: <div className={staticClasses.Title}>GameFix</div>,
  content: <Content />,
  icon: <FaWrench />,
  onDismount() { uninstall(); },
  };
});
