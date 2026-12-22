// GameFix · ficha «Controles»: el mando de Xbox con la acción de cada botón (el dibujo lo genera el backend, gamefix/mando.py).
import { DialogButton, Focusable, ModalRoot, showModal } from "@decky/ui";
import { useEffect, useState } from "react";
import { FaGamepad } from "react-icons/fa";

import { controles } from "./fixui";

/** ¿Hay dibujo de controles para este juego? (una sola consulta por juego) */
const known = new Map<string, boolean>();
export function useControles(appid: string): boolean {
  const [has, setHas] = useState<boolean>(known.get(appid) ?? false);
  useEffect(() => {
    if (known.has(appid)) { setHas(known.get(appid)!); return; }
    controles(appid, "es").then((r) => { known.set(appid, !!r?.ok); setHas(!!r?.ok); }, () => undefined);
  }, [appid]);
  return has;
}

const Ficha = ({ svg, closeModal }: { svg: string; closeModal?: () => void }) => (
  <ModalRoot onCancel={closeModal} onEscKeypress={closeModal}>
    <Focusable style={{ width: "100%" }} onCancelButton={closeModal}>
      <div style={{ width: "100%", lineHeight: 0 }} dangerouslySetInnerHTML={{ __html: svg.replace("<svg ", '<svg style="width:100%;height:auto;display:block;border-radius:6px" ') }} />
      <div style={{ marginTop: 10, display: "flex", justifyContent: "flex-end" }}>
        <DialogButton style={{ width: "auto", minWidth: 140 }} onClick={closeModal}>Cerrar</DialogButton>
      </div>
    </Focusable>
  </ModalRoot>
);

export async function abrirControles(appid: string) {
  const r = await controles(appid, "es");
  if (r?.ok && r.svg) showModal(<Ficha svg={r.svg} />);
}

export const BotonControles = ({ appid, compact = false }: { appid: string; compact?: boolean }) => (
  <DialogButton style={{ width: "auto", minWidth: compact ? 0 : 150, padding: compact ? "0 14px" : undefined }}
    onClick={() => abrirControles(appid)}>{compact ? <FaGamepad /> : "Controles"}</DialogButton>
);
