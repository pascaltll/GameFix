// GameFix · tipos y lógica pura del panel (sin React), probada aparte.
export type State = "no_instalado" | "sin_aplicar" | "ya_puesto" | "aplicado" | "modificado";
export interface Fix {
  id: string; name: string; game: string; appid: string; state: State; installed: boolean; in_steam: boolean;
  description: string; notes: string; why?: string; changed?: string[]; version?: string; source: string;
  launch_options?: string; ini?: number; launch?: { set?: string; previous?: string }; requires_missing?: string[]; requires?: string[];
}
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

