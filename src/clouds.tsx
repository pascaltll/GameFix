// GameFix · nubes para las copias de partidas (rclone): Google Drive, Dropbox, OneDrive con inicio de sesión en el navegador
// de Steam; WebDAV/Nextcloud, SFTP y SMB con formulario. Cada copia nueva se sube sola a las nubes activadas.
import { callable, toaster } from "@decky/api";
import { ConfirmModal, DialogButton, Focusable, Navigation, showModal, TextField } from "@decky/ui";
import { useCallback, useEffect, useRef, useState } from "react";
import { FaCloud, FaCloudDownloadAlt, FaCloudUploadAlt } from "react-icons/fa";

import { ago } from "./saves";

interface Provider { id: string; name: string; oauth: boolean; fields: Array<[string, string, string?]> }
interface Remote { name: string; type: string; provider: string; enabled: boolean; where: string; last: { ok?: boolean; msg?: string; at?: number }; own_client?: boolean }
interface Info { ok?: boolean; msg?: string; rclone: boolean; version: string; remotes: Remote[]; providers: Provider[] }
type R = { ok: boolean; msg?: string };

const nubes = callable<[], Info>("nubes");
const crear = callable<[string, string, Record<string, string>], R>("nube_crear");
const probar = callable<[string], R>("nube_probar");
const quitar = callable<[string], R>("nube_quitar");
const activar = callable<[string, boolean], R>("nube_activar");
const oauth = callable<[string, string, Record<string, string>, boolean], { ok?: boolean; msg?: string; job?: string; url?: string }>("nube_oauth");
const oauthPendiente = callable<[], { job?: string; url?: string; name?: string; kind?: string }>("nube_oauth_pendiente");
const oauthEstado = callable<[string], { state: string; msg?: string }>("nube_oauth_estado");
const oauthCancelar = callable<[string], R>("nube_oauth_cancelar");
const subirTodo = callable<[string], R>("nube_subir_todo");
const traer = callable<[string], R>("nube_traer");

const OK = "#5ad17a", BAD = "#ff6b6b", OFF = "#8b929a";
const btn = { width: "auto", minWidth: 0, padding: "0 14px" } as const;

// 0.7.1: el inicio de sesión vive fuera de los componentes. Al abrir el navegador, Steam sale de la página de GameFix y el
// formulario se desmonta; antes eso cancelaba rclone y Microsoft/Google volvían a un puerto cerrado (error -102).
type Pending = { job: string; name: string; prov: string };
let pending: Pending | null = null;
const listeners = new Set<() => void>();
const notify = () => listeners.forEach((f) => f());

function watchLogin(p: Pending) {
  pending = p;
  notify();
  const tick = () => oauthEstado(p.job).then((s) => {
    if (s.state === "esperando") { window.setTimeout(tick, 1500); return; }
    if (pending?.job === p.job) pending = null;
    notify();
    if (s.state === "cancelado") return;
    toaster.toast({ title: `GameFix · ${p.prov}`, body: s.state === "listo" ? `«${p.name}» conectada: las copias nuevas se subirán ahí` : (s.msg || "No se completó el inicio de sesión") });
  }, () => window.setTimeout(tick, 3000));
  window.setTimeout(tick, 1500);
}

function usePending(onEnd?: () => void): Pending | null {
  const [, force] = useState(0);
  const was = useRef(pending);
  useEffect(() => {
    const f = () => { force((n) => n + 1); if (was.current && !pending) onEnd?.(); was.current = pending; };
    listeners.add(f);
    if (!pending) {  // ¿quedó uno esperando de antes (p. ej. la página se recargó)?
      oauthPendiente().then((r) => { if (r.job && !pending) watchLogin({ job: r.job, name: r.name ?? "", prov: r.kind ?? "" }); }, () => null);
    }
    return () => { listeners.delete(f); };
  }, [onEnd]);
  return pending;
}

const startLogin = (p: Provider, name: string, client: Record<string, string>, replace: boolean, setBusy: (s: string) => void) => {
  setBusy("Abriendo el inicio de sesión…");
  oauth(p.id, name, client, replace).then((r) => {
    setBusy("");
    if (!r.job || !r.url) { toaster.toast({ title: p.name, body: r.msg || "No se pudo" }); return; }
    watchLogin({ job: r.job, name, prov: p.name });
    Navigation.NavigateToExternalWeb(r.url);
  }, (e) => { setBusy(""); toaster.toast({ title: p.name, body: String(e) }); });
};

const DRIVE_HELP = "Opcional. El acceso compartido de rclone a Google Drive deja de funcionar en 2026. Crea uno propio gratis en console.cloud.google.com (API de Google Drive, credencial «App de escritorio») y pega aquí su ID y su secreto.";

const ClientFields = ({ v, set }: { v: Record<string, string>; set: (v: Record<string, string>) => void }) => (
  <>
    <div style={{ fontSize: 12, opacity: 0.7, margin: "8px 0 2px" }}>{DRIVE_HELP}</div>
    <TextField label="Client ID propio (…apps.googleusercontent.com)" value={v.client_id ?? ""} onChange={(e) => set({ ...v, client_id: e.target.value })} />
    <TextField label="Client secret" bIsPassword value={v.client_secret ?? ""} onChange={(e) => set({ ...v, client_secret: e.target.value })} />
  </>
);

const AddForm = ({ p, onDone, onCancel }: { p: Provider; onDone: () => void; onCancel: () => void }) => {
  const [name, setName] = useState(p.id === "drive" ? "gdrive" : p.id);
  const [vals, setVals] = useState<Record<string, string>>({});
  const [client, setClient] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState("");

  const doForm = () => {
    setBusy("Conectando…");
    crear(p.id, name.trim(), vals).then((r) => {
      setBusy("");
      toaster.toast({ title: p.name, body: r.ok ? `«${name}» conectada: las copias nuevas se subirán ahí` : (r.msg || "No se pudo") });
      if (r.ok) onDone();
    }, (e) => { setBusy(""); toaster.toast({ title: p.name, body: String(e) }); });
  };

  return (
    <div style={{ padding: "10px 14px", borderRadius: 6, background: "rgba(255,255,255,.05)", marginBottom: 14 }}>
      <div style={{ fontSize: 15, fontWeight: 700, marginBottom: 6 }}>Añadir {p.name}</div>
      <TextField label="Nombre (para reconocerla)" value={name} onChange={(e) => setName(e.target.value)} />
      {p.fields.map(([k, label, kind]) => (
        <TextField key={k} label={label} bIsPassword={kind === "secret"} value={vals[k] ?? ""}
          onChange={(e) => setVals({ ...vals, [k]: e.target.value })} />
      ))}
      {p.id === "drive" ? <ClientFields v={client} set={setClient} /> : null}
      {p.oauth ? <div style={{ fontSize: 12, opacity: 0.7, margin: "6px 0" }}>Se abrirá la página de {p.name} para que inicies sesión. Cuando aceptes, vuelve con B: la nube aparecerá sola. GameFix no ve tu contraseña{p.id === "drive" ? "; el permiso se limita a los archivos que cree GameFix" : ""}.</div> : null}
      {busy ? <div style={{ fontSize: 13, color: "#f5c542", margin: "8px 0" }}>{busy}</div> : null}
      <Focusable style={{ display: "flex", gap: 8, marginTop: 8 }} flow-children="horizontal">
        <DialogButton style={{ ...btn, minWidth: 160 }} disabled={!!busy}
          onClick={p.oauth ? () => { startLogin(p, name.trim(), client, false, setBusy); onCancel(); } : doForm}>
          {p.oauth ? "Iniciar sesión" : "Conectar"}
        </DialogButton>
        <DialogButton style={btn} onClick={onCancel}>Cancelar</DialogButton>
      </Focusable>
    </div>
  );
};

const PendingBox = ({ p }: { p: Pending }) => (
  <div style={{ padding: "10px 14px", borderRadius: 6, background: "rgba(245,197,66,.08)", marginBottom: 14 }}>
    <div style={{ fontSize: 14, color: "#f5c542", marginBottom: 8 }}>Esperando el inicio de sesión de {p.prov} («{p.name}»)… termina en la página que se abrió y acepta. Espera hasta 10 minutos.</div>
    <DialogButton style={btn} onClick={() => { void oauthCancelar(p.job); }}>Cancelar inicio de sesión</DialogButton>
  </div>
);

const ReconnectDrive = ({ r, onDone }: { r: Remote; onDone: () => void }) => {
  const [client, setClient] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState("");
  const drive = { id: "drive", name: "Google Drive", oauth: true, fields: [] } as Provider;
  return (
    <div style={{ marginTop: 10 }}>
      <ClientFields v={client} set={setClient} />
      {busy ? <div style={{ fontSize: 13, color: "#f5c542", margin: "6px 0" }}>{busy}</div> : null}
      <Focusable style={{ display: "flex", gap: 8, marginTop: 8 }} flow-children="horizontal">
        <DialogButton style={btn} disabled={!!busy || !client.client_id || !client.client_secret}
          onClick={() => { startLogin(drive, r.name, client, true, setBusy); onDone(); }}>Volver a iniciar sesión con este ID</DialogButton>
        <DialogButton style={btn} onClick={onDone}>Cancelar</DialogButton>
      </Focusable>
    </div>
  );
};

export const CloudsView = ({ mirror, onChange }: { mirror: string; onChange?: () => void }) => {
  const [info, setInfo] = useState<Info | null>(null);
  const [adding, setAdding] = useState<Provider | null>(null);
  const [busy, setBusy] = useState("");
  const [own, setOwn] = useState("");
  const load = useCallback(() => { nubes().then(setInfo, () => setInfo(null)); onChange?.(); }, [onChange]);
  const pend = usePending(load);
  useEffect(() => { nubes().then(setInfo, () => setInfo(null)); }, []);

  const act = (label: string, name: string, fn: () => Promise<R>) => {
    setBusy(name + label);
    fn().then((r) => { setBusy(""); toaster.toast({ title: name, body: r.msg || (r.ok ? "Hecho" : "No se pudo") }); load(); },
      (e) => { setBusy(""); toaster.toast({ title: name, body: String(e) }); });
  };
  const remove = (r: Remote) => showModal(
    <ConfirmModal strTitle={`Quitar «${r.name}»`} strOKButtonText="Quitar" strCancelButtonText="Cancelar" onOK={() => act("quitar", r.name, () => quitar(r.name))}>
      GameFix dejará de subir ahí. Lo que ya está en la nube no se borra.
    </ConfirmModal>,
  );

  if (!info) return <div style={{ opacity: 0.7 }}>Buscando rclone…</div>;
  if (info.ok === false) return <div>Error: {info.msg}</div>;
  return (
    <div>
      <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 6 }}>
        <FaCloud style={{ fontSize: 22 }} />
        <div style={{ flex: 1 }}>
          <div style={{ fontSize: 22, fontWeight: 700 }}>Nubes</div>
          <div style={{ fontSize: 12, opacity: 0.6 }}>Cada copia nueva se sube sola a las nubes activadas. Subir nunca borra nada en la nube. {info.version}</div>
        </div>
      </div>
      {mirror ? <div style={{ fontSize: 13, margin: "8px 0 14px", color: OK }}>✔ Carpeta espejo: {mirror} <span style={{ opacity: 0.6, color: "#fff" }}>(cada copia también se guarda ahí)</span></div> : null}
      {!info.rclone ? <div style={{ color: BAD, marginBottom: 12 }}>Falta rclone. En el escritorio: «brew install rclone».</div> : null}

      {info.remotes.map((r) => (
        <div key={r.name} style={{ padding: "10px 14px", borderRadius: 6, marginBottom: 10,
                                   background: r.enabled ? "rgba(90,209,122,.07)" : "rgba(255,255,255,.04)" }}>
          <div style={{ display: "flex", alignItems: "baseline", gap: 10 }}>
            <span style={{ fontSize: 16, fontWeight: 700 }}>{r.name}</span>
            <span style={{ fontSize: 12, opacity: 0.65 }}>{r.provider}{r.where ? ` · ${r.where}` : ""}{r.type === "drive" ? (r.own_client ? " · client_id propio ✔" : " · acceso compartido de rclone") : ""}</span>
          </div>
          <div style={{ fontSize: 12, margin: "3px 0 8px", color: r.last.ok === false ? BAD : r.last.ok ? OK : OFF }}>
            {r.last.msg ? `${r.last.msg} · ${ago(r.last.at ?? 0)}` : "Sin uso todavía"}
          </div>
          <Focusable style={{ display: "flex", gap: 8, flexWrap: "wrap" }} flow-children="horizontal">
            <DialogButton style={btn} onClick={() => act("activar", r.name, () => activar(r.name, !r.enabled).then((x) => ({ ...x, msg: !r.enabled ? "Las copias nuevas se subirán aquí" : "Ya no se sube aquí" })))}>
              {r.enabled ? "✔ Subir copias aquí" : "✖ No se sube aquí"}
            </DialogButton>
            <DialogButton style={btn} disabled={!!busy} onClick={() => act("subir", r.name, () => subirTodo(r.name))}><FaCloudUploadAlt /> Subir todas</DialogButton>
            <DialogButton style={btn} disabled={!!busy} onClick={() => act("traer", r.name, () => traer(r.name))}><FaCloudDownloadAlt /> Traer copias</DialogButton>
            <DialogButton style={btn} disabled={!!busy} onClick={() => act("probar", r.name, () => probar(r.name))}>Probar</DialogButton>
            {r.type === "drive" ? <DialogButton style={btn} onClick={() => setOwn(own === r.name ? "" : r.name)}>{r.own_client ? "Cambiar client_id" : "Usar client_id propio"}</DialogButton> : null}
            <DialogButton style={btn} onClick={() => remove(r)}>Quitar</DialogButton>
          </Focusable>
          {own === r.name ? <ReconnectDrive r={r} onDone={() => setOwn("")} /> : null}
          {busy.startsWith(r.name) ? <div style={{ fontSize: 12, color: "#f5c542", marginTop: 6 }}>Trabajando…</div> : null}
        </div>
      ))}

      {pend ? <PendingBox p={pend} /> : null}
      {adding ? <AddForm key={adding.id} p={adding} onDone={() => { setAdding(null); load(); }} onCancel={() => setAdding(null)} /> : null}
      {info.rclone && !adding && !pend ? (
        <>
          <div style={{ fontSize: 12, fontWeight: 700, opacity: 0.7, margin: "14px 0 6px" }}>AÑADIR UNA NUBE</div>
          <Focusable style={{ display: "flex", gap: 8, flexWrap: "wrap" }} flow-children="horizontal">
            {info.providers.map((p) => <DialogButton key={p.id} style={{ ...btn, minWidth: 150 }} onClick={() => setAdding(p)}>{p.name}</DialogButton>)}
          </Focusable>
        </>
      ) : null}
    </div>
  );
};
