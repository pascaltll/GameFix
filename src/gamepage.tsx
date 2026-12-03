// GameFix · sección en la página del juego de Steam (bajo la cabecera con el botón Jugar), solo en juegos con receta.
// Se engancha a la ruta /library/app/:appid como hacen otros plugins (ProtonDB Badges): se envuelve el componente de la
// página y se inserta un bloque en su contenedor interior. Todo va en try/catch: si Steam cambia su árbol, la sección
// simplemente no aparece (y se anota en el registro), nunca se rompe la página.
import type { RoutePatch } from "@decky/api";
import {
  afterPatch, appDetailsClasses, DialogButton, findInReactTree, Focusable, ModalRoot, showModal, wrapReactType,
} from "@decky/ui";
import { useCallback, useEffect, useState } from "react";
import { FaWrench } from "react-icons/fa";

import { blog, FixBlock, lista, runFix, STATE_COLOR } from "./fixui";
import { STATE_TEXT, type Fix } from "./logic";

const ROUTE = "/library/app/:appid";
const cache = new WeakMap<object, any>();
let logged = false;
const once = (msg: string) => { if (!logged) { logged = true; void blog(`página del juego: ${msg}`); } };

/** Arreglos de un juego (pide la lista al backend; la sección y el diálogo la vuelven a pedir tras cada cambio). */
function useFixes(appid: string) {
  const [fixes, setFixes] = useState<Fix[] | null>(null);
  const load = useCallback(() => {
    lista().then((d) => setFixes(d.fixes.filter((f) => f.appid === appid)), () => setFixes([]));
  }, [appid]);
  useEffect(load, [load]);
  return { fixes, load };
}

const FixesModal = ({ appid, closeModal, onChange }: { appid: string; closeModal?: () => void; onChange: () => void }) => {
  const { fixes, load } = useFixes(appid);
  const [busy, setBusy] = useState("");
  const reload = useCallback(() => { load(); onChange(); }, [load, onChange]);
  const run = useCallback((f: Fix, undo: boolean) => runFix(f, undo, setBusy, reload), [reload]);
  return (
    <ModalRoot onCancel={closeModal} onEscKeypress={closeModal}>
      <div style={{ fontSize: 20, fontWeight: 700, marginBottom: 4 }}>GameFix · {fixes?.[0]?.game ?? ""}</div>
      <div style={{ fontSize: 12, opacity: 0.6, marginBottom: 6 }}>B para cerrar</div>
      {fixes === null ? <div>Comprobando…</div> : fixes.map((f) => <FixBlock key={f.id} f={f} busy={busy === f.id} run={run} compact />)}
    </ModalRoot>
  );
};

function verdict(fixes: Fix[]): { text: string; color: string } {
  const pending = fixes.filter((f) => f.state === "sin_aplicar" || f.state === "ya_puesto").length;
  const changed = fixes.filter((f) => f.state === "modificado").length;
  if (changed) return { text: `${changed} arreglo(s) cambiado(s) (¿actualización de Steam?)`, color: STATE_COLOR.modificado };
  if (pending) return { text: `${pending} de ${fixes.length} arreglo(s) sin aplicar`, color: STATE_COLOR.sin_aplicar };
  return { text: fixes.length === 1 ? STATE_TEXT.aplicado : `${fixes.length} arreglos aplicados`, color: STATE_COLOR.aplicado };
}

const GameFixSection = ({ appid }: { appid: string }) => {
  const { fixes, load } = useFixes(appid);
  if (!fixes || !fixes.length) return null;
  const v = verdict(fixes);
  const ordered = [...fixes].sort((a, b) => (a.requires?.length ?? 0) - (b.requires?.length ?? 0));
  const open = () => showModal(<FixesModal appid={appid} onChange={load} />);
  return (
    <Focusable
      style={{ position: "relative", display: "flex", alignItems: "center", gap: 14, margin: "12px 2.8vw 0",
               padding: "10px 16px 10px 20px", borderRadius: 6, background: "rgba(14,20,27,0.82)" }}
      flow-children="horizontal"
    >
      {/* 0.3.2: acento izquierdo = un segmento por parche (en orden de aplicación) con el color y el brillo de su estado */}
      <div style={{ position: "absolute", left: 0, top: 8, bottom: 8, width: 3, display: "flex", flexDirection: "column",
                    gap: 4, pointerEvents: "none" }}>
        {ordered.map((f) => (
          <div key={f.id} style={{ flex: 1, borderRadius: 3, background: STATE_COLOR[f.state],
                                   boxShadow: `0 0 10px 1px ${STATE_COLOR[f.state]}99` }} />
        ))}
      </div>
      <FaWrench style={{ fontSize: 20, opacity: 0.85 }} />
      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={{ fontWeight: 700, fontSize: 15 }}>GameFix</div>
        <div style={{ fontSize: 13, color: v.color }}>{v.text}</div>
        <div style={{ fontSize: 12, opacity: 0.65, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
          {ordered.map((f) => f.name).join(" · ")}
        </div>
      </div>
      <DialogButton style={{ width: "auto", minWidth: 160 }} onClick={open}>Ver arreglos</DialogButton>
    </Focusable>
  );
};

type Node = { props?: Record<string, unknown> & { children?: unknown; className?: string }; type?: unknown };

/** Engancha la sección; devuelve la función que la quita (onDismount del plugin). */
export function installGamePage(router: { addPatch(p: string, f: RoutePatch): RoutePatch; removePatch(p: string, f: RoutePatch): void }) {
  const patch: RoutePatch = (props: any) => {
    try {
      afterPatch(props.children.props, "renderFunc", (_a: unknown[], ret: any) => {
        try {
          const appid = String(ret?.props?.children?.props?.overview?.appid ?? "");
          if (!appid) return ret;
          // El tipo envuelto se guarda: uno nuevo en cada render haría que React remontara la página entera.
          const orig = ret.props.children.type;
          let wrapped = cache.get(orig);
          if (!wrapped) {
            wrapped = wrapReactType(ret.props.children);
            cache.set(orig, wrapped);
            afterPatch(wrapped, "type", (_b: unknown[], ret2: any) => {
              try {
                const id = String(_b?.[0] && (_b[0] as any)?.overview?.appid || "");
                const inner = findInReactTree(ret2, (x: Node) => Array.isArray(x?.props?.children)
                  && String(x?.props?.className ?? "").includes(appDetailsClasses.InnerContainer)) as Node | null;
                const kids = inner?.props?.children as unknown[] | undefined;
                if (!kids) { once("no encuentro el contenedor (¿cambió Steam?)"); return ret2; }
                if (id && !kids.some((k) => (k as { key?: string })?.key === "gamefix-section")) {
                  kids.splice(1, 0, <GameFixSection key="gamefix-section" appid={id} />);
                }
              } catch (e) { once(`error al insertar: ${String(e)}`); }
              return ret2;
            });
          } else {
            ret.props.children.type = wrapped;
          }
        } catch (e) { once(`error al envolver: ${String(e)}`); }
        return ret;
      });
    } catch (e) { once(`error en la ruta: ${String(e)}`); }
    return props;
  };
  router.addPatch(ROUTE, patch);
  return () => { try { router.removePatch(ROUTE, patch); } catch { /* ya */ } };
}
