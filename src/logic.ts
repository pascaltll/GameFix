// GameFix · tipos y lógica pura del panel (sin React), probada aparte.
export type State = "no_instalado" | "sin_aplicar" | "ya_puesto" | "aplicado" | "modificado";
export interface Fix {
  id: string; name: string; game: string; appid: string; state: State; installed: boolean; in_steam: boolean;
  description: string; notes: string; why?: string; changed?: string[]; version?: string; source: string;
  launch_options?: string; ini?: number; launch?: { set?: string; previous?: string }; requires_missing?: string[]; requires?: string[];
  category?: string; order?: number; source_detail?: string; links?: string[];
  compat?: { status: CompatStatus; tested?: string; device?: string; game_version?: string; notes?: string };
  report?: { result?: "funciona" | "problemas"; note?: string; at?: number };
  relations?: { requires: Rel[]; required_by: Rel[]; conflicts: Rel[]; shared_files: string[] };
  changes?: { install: number; ini: number; launch: boolean };
}
export type CompatStatus = "funciona" | "parcial" | "sin_probar" | "no_funciona";
export interface Rel { id: string; name: string; ok?: boolean; applied?: boolean }
export interface Lista { version: string; fixes: Fix[]; mods_dirs: string[] }
export interface Report {
  dry_run?: boolean; copied?: string[]; same?: string[]; backed_up?: string[];
  restored?: string[]; removed?: string[]; kept_changed?: string[]; missing_backup?: string[];
  ini_changes?: Array<{ file: string; section: string; key: string; old: string | null; new: string }>; ini_same?: string[];
  ini_reverted?: string[]; launch_options?: string; launch_set?: string; launch_restore?: string;
}
export interface Res { ok: boolean; error?: string; report?: Report; status?: Fix }

export const STATE_TEXT: Record<State, string> = {
  no_instalado: "Juego no instalado",
  sin_aplicar: "Sin aplicar",
  ya_puesto: "Ya puesto a mano (sin registrar)",
  aplicado: "Aplicado",
  modificado: "Aplicado, pero con archivos cambiados",
};
/** Resumen legible de un informe del motor (pura; probada). */
export function summary(r: Report | undefined): string[] {
  if (!r) return [];
  const n = (a?: string[]) => (a ? a.length : 0);
  const out: string[] = [];
  // 0.1.2: parche ya puesto a mano (todo igual, nada que copiar): decirlo claro en vez de «N ya estaban iguales».
  const iniN = r.ini_changes ? r.ini_changes.length : 0;
  if (!n(r.copied) && n(r.same) && !n(r.restored) && !n(r.removed) && !iniN && !r.launch_options) {
    return [`El parche ya está puesto: sus ${n(r.same)} archivos (${r.same!.slice(0, 4).join(", ")}) son idénticos a los del zip.`,
            "No se copia nada. Al confirmar, GameFix lo registra como suyo para que puedas deshacerlo desde aquí."];
  }
  if (n(r.copied)) out.push(`${n(r.copied)} archivo(s) del parche se copiarán: ${r.copied!.slice(0, 4).join(", ")}${n(r.copied) > 4 ? "…" : ""}`);
  if (n(r.backed_up)) out.push(`${n(r.backed_up)} original(es) se guardarán antes: ${r.backed_up!.slice(0, 4).join(", ")}`);
  if (n(r.same)) out.push(`${n(r.same)} ya estaban iguales (no se tocan)`);
  if (n(r.restored)) out.push(`${n(r.restored)} original(es) volverán a su sitio`);
  if (n(r.removed)) out.push(`${n(r.removed)} archivo(s) del parche se quitarán`);
  if (n(r.kept_changed)) out.push(`${n(r.kept_changed)} cambiado(s) por ti: se dejan como están`);
  if (n(r.missing_backup)) out.push(`ATENCIÓN: falta la copia de ${n(r.missing_backup)} original(es)`);
  // 0.2.0: ajustes de .ini y opciones de lanzamiento
  for (const c of (r.ini_changes ?? []).slice(0, 5)) out.push(`Ajuste ${c.file} › ${c.key}: ${c.old ?? "(sin valor)"} → ${c.new}`);
  if (iniN > 5) out.push(`…y ${iniN - 5} ajuste(s) más`);
  if (n(r.ini_reverted)) out.push(`${r.ini_reverted!.join(", ")}: lo cambiaste después; solo vuelven los ajustes de GameFix`);
  if (r.launch_options) out.push(`Opciones de lanzamiento en Steam: ${r.launch_options}`);
  if (r.launch_set) out.push(`Opciones de lanzamiento: vuelven a ${r.launch_restore ? `«${r.launch_restore}»` : "vacías"}`);
  return out.length ? out : ["Nada que cambiar."];
}


// 0.4.0 · página completa de GameFix
export const CATEGORY_TEXT: Record<string, string> = {
  graficos: "Gráficos", controles: "Controles", estabilidad: "Estabilidad", motor: "Motor nuevo",
  rendimiento: "Rendimiento", audio: "Audio", contenido: "Contenido",
};
export const COMPAT_TEXT: Record<CompatStatus, string> = {
  funciona: "Funciona", parcial: "Funciona con pegas", sin_probar: "Sin probar", no_funciona: "No funciona",
};
export const COMPAT_COLOR: Record<CompatStatus, string> = {
  funciona: "#5ad17a", parcial: "#f5c542", sin_probar: "#8b929a", no_funciona: "#ff6b6b",
};

export interface GameGroup { appid: string; game: string; installed: boolean; fixes: Fix[] }

/** Agrupa por juego conservando el orden del backend (juegos que piden atención primero; parches en orden de carga). */
export function groupByGame(fixes: Fix[]): GameGroup[] {
  const out: GameGroup[] = [];
  const idx = new Map<string, GameGroup>();
  for (const f of fixes) {
    let g = idx.get(f.appid);
    if (!g) { g = { appid: f.appid, game: f.game, installed: false, fixes: [] }; idx.set(f.appid, g); out.push(g); }
    g.fixes.push(f);
    g.installed = g.installed || f.installed;
  }
  return out;
}

/** Lo que falta por hacer en un juego (pura; probada). */
export function pending(fixes: Fix[]): Fix[] {
  return fixes.filter((f) => (f.state === "sin_aplicar" || f.state === "ya_puesto") && f.compat?.status !== "no_funciona"
    && !(f.relations?.conflicts ?? []).some((c) => c.applied));
}

export function gameVerdict(fixes: Fix[]): { text: string; tone: "ok" | "pend" | "warn" | "off" } {
  if (!fixes.some((f) => f.installed)) return { text: "Juego no instalado", tone: "off" };
  const changed = fixes.filter((f) => f.state === "modificado").length;
  if (changed) return { text: `${changed} parche(s) cambiado(s)`, tone: "warn" };
  const applied = fixes.filter((f) => f.state === "aplicado").length;
  if (applied === fixes.length) return { text: applied === 1 ? "Parche aplicado" : `${applied} parches aplicados`, tone: "ok" };
  return { text: `${applied} de ${fixes.length} aplicados`, tone: "pend" };
}
