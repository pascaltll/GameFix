// GameFix · panel del plugin de Decky. Un bloque por juego con receta: estado y la acción que toca (Aplicar, Adoptar,
// Deshacer). Antes de cambiar nada se pide una prueba al backend y se enseña qué va a pasar en un diálogo de confirmación.
// 0.3.0: además, una sección en la página de cada juego de Steam con receta (gamepage.tsx).
import { definePlugin, routerHook, toaster } from "@decky/api";
import { DownloadCard } from "./dlcard";
import { ButtonItem, PanelSection, PanelSectionRow, staticClasses } from "@decky/ui";
import { useCallback, useEffect, useState } from "react";
import { FaWrench } from "react-icons/fa";

import { blog, lista, STATE_COLOR } from "./fixui";
import { partidasCopia } from "./saves";
import { installGamePage } from "./gamepage";
import { gameVerdict, groupByGame, type Lista } from "./logic";
import { GameFixPage, openGameFix, PAGE_ROUTE, Segments } from "./page";

// 0.4.0: el panel es un resumen por juego; todo el detalle (dependencias, compatibilidad, acciones) está en la página.
const Content = () => {
  const [data, setData] = useState<Lista | null>(null);
  const [err, setErr] = useState("");
  const load = useCallback(() => {
    lista().then((d) => { setData(d); setErr(""); }, (e) => setErr(String(e)));
  }, []);
  useEffect(load, [load]);

  if (err) return <PanelSection><PanelSectionRow><div>Error: {err}</div></PanelSectionRow></PanelSection>;
  if (!data) return <PanelSection><PanelSectionRow><div>Buscando tus juegos…</div></PanelSectionRow></PanelSection>;
  const games = groupByGame(data.fixes);
  const TONE = { ok: STATE_COLOR.aplicado, pend: STATE_COLOR.sin_aplicar, warn: STATE_COLOR.modificado, off: STATE_COLOR.no_instalado };
  return (
    <>
      <PanelSection>
        <PanelSectionRow><ButtonItem layout="below" onClick={() => openGameFix()}>Abrir GameFix (pantalla completa)</ButtonItem></PanelSectionRow>
        <PanelSectionRow><ButtonItem layout="below" onClick={() => openGameFix("", "partidas")}>Partidas guardadas</ButtonItem></PanelSectionRow>
      </PanelSection>
      <PanelSection title="Tus juegos">
        {games.map((g) => {
          const v = gameVerdict(g.fixes);
          return (
            <PanelSectionRow key={g.appid}>
              <ButtonItem layout="below" onClick={() => openGameFix(g.appid)}>
                <div style={{ display: "flex", alignItems: "stretch", gap: 10, textAlign: "left" }}>
                  <Segments fixes={g.fixes} height="auto" />
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontSize: 14, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{g.game}</div>
                    <div style={{ fontSize: 11, color: TONE[v.tone] }}>{v.text}</div>
                  </div>
                </div>
              </ButtonItem>
            </PanelSectionRow>
          );
        })}
      </PanelSection>
      <PanelSection>
        <PanelSectionRow><ButtonItem layout="below" onClick={load}>Volver a comprobar</ButtonItem></PanelSectionRow>
        <PanelSectionRow>
          <div style={{ fontSize: 11, opacity: 0.6 }}>GameFix {data.version} · parches locales en: {data.mods_dirs.join(", ")}</div>
        </PanelSectionRow>
      </PanelSection>
    </>
  );
};

/** 0.5.0: al cerrar un juego, copia de sus partidas (si se sabe dónde están y han cambiado). Es lo que habría salvado las
 *  partidas de GTA III, que se borraron con el prefijo de Proton al desinstalarlo. */
function watchGameExits(): () => void {
  try {
    const gs = (window as unknown as { SteamClient: { GameSessions: { RegisterForAppLifetimeNotifications(cb: (n: { unAppID: number; bRunning: boolean }) => void): { unregister(): void } } } }).SteamClient.GameSessions;
    const h = gs.RegisterForAppLifetimeNotifications((n) => {
      if (n.bRunning || !n.unAppID) return;
      const appid = String(n.unAppID);
      window.setTimeout(() => {  // deja que el juego termine de escribir
        partidasCopia(appid, "al-salir").then((r) => {
          if (r.ok && !r.same) toaster.toast({ title: "GameFix", body: `Partida guardada (${r.msg ?? "copia hecha"})` });
        }, () => null);
      }, 4000);
    });
    return () => { try { h.unregister(); } catch { /* ya */ } };
  } catch (e) {
    void blog(`partidas: no pude vigilar el cierre de juegos: ${String(e)}`);
    return () => undefined;
  }
}

export default definePlugin(() => {
  const uninstall = installGamePage(routerHook);
  const stopSaves = watchGameExits();
  routerHook.addRoute(PAGE_ROUTE, GameFixPage, { exact: true });
  routerHook.addGlobalComponent("gamefix-descargas", DownloadCard);
  return {
  name: "GameFix",
  titleView: <div className={staticClasses.Title}>GameFix</div>,
  content: <Content />,
  icon: <FaWrench />,
  onDismount() { uninstall(); stopSaves(); routerHook.removeRoute(PAGE_ROUTE); routerHook.removeGlobalComponent("gamefix-descargas"); },
  };
});
