import { invoke } from '@tauri-apps/api/core'

/** Values as the Configure page shows them (selects hold text) and as settings.toml stores them (typed). */
type UiValue = string | number | boolean
type Toml = Record<string, unknown>

// select rows whose options are numbers in settings.toml
const NUMERIC_SELECTS = new Set(['render_percent', 'fps_cap', 'anisotropic_filtering', 'detail_distance', 'audio_output', 'monitor', 'texture_dump_format'])

/** settings.toml → the Configure page's values. Missing keys are left out, so the page's defaults apply. */
export function tomlToUi(t: Toml): Record<string, UiValue> {
  const out: Record<string, UiValue> = {}
  for (const [k, v] of Object.entries(t)) {
    if (k === 'keys' || k === 'width' || k === 'height' || k === 'custom_textures') continue
    if (NUMERIC_SELECTS.has(k) && typeof v === 'number') out[k] = String(v)
    else if (typeof v === 'string' || typeof v === 'number' || typeof v === 'boolean') out[k] = v
  }
  if (typeof t.width === 'number' && typeof t.height === 'number') out.resolution = t.width === 0 ? '0x0' : `${t.width}x${t.height}`
  if (t.custom_textures === false) out.texture_pack = 'off'
  return out
}

/** One Configure value → the settings.toml keys it becomes. */
export function uiToToml(key: string, v: UiValue): [string, string | number | boolean][] {
  if (key === 'resolution') {
    const [w, h] = String(v).split('x').map((n) => parseInt(n, 10) || 0)
    return [['width', w], ['height', h]]
  }
  if (key === 'texture_pack') return v === 'off' ? [['custom_textures', false]] : [['custom_textures', true], ['texture_pack', String(v)]]
  if (NUMERIC_SELECTS.has(key)) return [[key, parseInt(String(v), 10) || 0]]
  return [[key, v]]
}

export type BootProfile = { id: string; name: string; created: number; lastPlayed: number | null; minutes: number; settings: Record<string, UiValue>; keys: Record<string, string[]> }

export const api = {
  async boot(): Promise<{ active: string; profiles: BootProfile[] }> {
    const list = await invoke<{ active: string; profiles: { id: string; name: string; created: number; lastPlayed?: number; minutes: number }[] }>('profiles_list')
    const profiles = await Promise.all(list.profiles.map(async (p) => {
      const t = await invoke<Toml>('game_settings_get', { id: p.id })
      return { id: p.id, name: p.name, created: p.created, lastPlayed: p.lastPlayed ?? null, minutes: p.minutes, settings: tomlToUi(t), keys: (t.keys as Record<string, string[]>) ?? {} }
    }))
    return { active: list.active, profiles }
  },
  create: (name: string) => invoke<{ id: string }>('profile_create', { name }),
  duplicate: (id: string, name: string) => invoke<{ id: string }>('profile_duplicate', { id, name }),
  rename: (id: string, name: string) => invoke('profile_rename', { id, name }),
  remove: (id: string) => invoke('profile_remove', { id }),
  setActive: (id: string) => invoke('profile_set_active', { id }),
  async setSetting(id: string, key: string, value: UiValue) {
    for (const [k, v] of uiToToml(key, value)) await invoke('game_settings_set', { id, key: k, value: v })
  },
  reset: (id: string, uiKeys: string[]) => invoke('game_settings_reset', { id, keys: uiKeys.flatMap((k) => (k === 'resolution' ? ['width', 'height'] : k === 'texture_pack' ? ['texture_pack', 'custom_textures'] : [k])) }),
  setKeys: (id: string, target: string, keys: string[]) => invoke('game_keys_set', { id, target, keys }),
}

export const inTauri = () => '__TAURI_INTERNALS__' in window

import { listen } from '@tauri-apps/api/event'
import { getCurrentWebview } from '@tauri-apps/api/webview'
import { open, save } from '@tauri-apps/plugin-dialog'

export type CheckResult = { kind: string; message: string; title?: string; titleId?: string; version?: number; sha256?: string; size: number; layout?: string }
export type Installed = { name: string; size: number; sha256: string; titleId?: string; version?: number; layout?: string; installed: number }

export const sys = {
  paths: () => invoke<{ dataDir: string; defaultDataDir: string; platform: string }>('paths_info'),
  folderInfo: (path: string) => invoke<{ path: string; free: number; freeText: string; hasData: boolean }>('folder_info', { path }),
  setDataDir: (path: string, moveExisting: boolean) => invoke<string>('data_dir_set', { path, moveExisting }),
  pickFolder: async () => (await open({ directory: true, multiple: false, title: 'Pick a folder for the game files' })) as string | null,
  pickZip: async () => (await open({ multiple: false, title: 'Pick a save backup', filters: [{ name: 'Save backup', extensions: ['zip', 'ZIP'] }] })) as string | null,
  // some file pickers don't add the extension of the filter; the backend only writes .zip files
  pickSaveZip: async (name: string) => {
    const p = (await save({ title: 'Save the backup as', defaultPath: name, filters: [{ name: 'Save backup', extensions: ['zip'] }] })) as string | null
    return p && !/\.zip$/i.test(p) ? p + '.zip' : p
  },
  pickIso: async () => (await open({ multiple: false, title: 'Pick your Xbox disc image', // archives are listed too: an empty folder says nothing, picking one says to unpack it
    filters: [{ name: 'Disc images and archives', extensions: ['iso', 'ISO', 'zip', 'ZIP', '7z', 'rar'] }, { name: 'All files', extensions: ['*'] }] })) as string | null,
  discCheck: (path: string) => invoke<CheckResult>('disc_check', { path }),
  async discInstall(path: string, onProgress: (done: number, total: number) => void) {
    const un = await listen<{ done: number; total: number }>('disc-copy', (e) => onProgress(e.payload.done, e.payload.total))
    try { return await invoke<Installed>('disc_install', { path }) } finally { un() }
  },
  discCancel: () => invoke('disc_cancel'),
  discStatus: () => invoke<Installed | null>('disc_status'),
  discRemove: () => invoke('disc_remove'),
  addPlayTime: (id: string, minutes: number) => invoke('profile_add_play_time', { id, minutes }),
  oldSavesFind: () => invoke<{ path: string; saves: number } | null>('legacy_saves_find'),
  oldSavesImport: (id: string) => invoke<number>('legacy_saves_import', { id }),
  bringIn: (path: string, id: string) => invoke<{ settings: boolean; packs: string[]; movie: boolean }>('legacy_bring_in', { path, id }),
  /** Files dropped on the window (the webview doesn't see dropped file paths itself). */
  onFileDrop(cb: (kind: 'over' | 'leave' | 'drop', paths: string[]) => void) {
    return getCurrentWebview().onDragDropEvent((e) => {
      const p = e.payload
      if (p.type === 'enter' || p.type === 'over') cb('over', [])
      else if (p.type === 'leave') cb('leave', [])
      else if (p.type === 'drop') cb('drop', p.paths)
    })
  },
}
export type GameExit = { ok: boolean; minutes: number; code: string; title: string; what: string; fix: string; log: string[] }
export type PrepareProgress = { stage: string; permille: number; filesDone: number; filesTotal: number; minutesLeft: number }
export const game = {
  // `runner`: null for this system's own build, else the id of a Proton
  protons: () => invoke<{ id: string; name: string }[]>('protons'),
  runtimeStatus: (runner: string | null) => invoke<{ built: boolean; problem?: string }>('runtime_status', { runner }),
  async prepare(id: string, runner: string | null, onProgress: (p: PrepareProgress) => void) {
    const un = await listen<PrepareProgress>('game-prepare', (e) => onProgress(e.payload))
    try { return await invoke('game_prepare', { id, runner }) } finally { un() }
  },
  prepareCancel: () => invoke('game_prepare_cancel'),
  codeReset: (runner: string | null) => invoke('game_code_reset', { runner }),
  start: (id: string, runner: string | null, extraArgs: string[], env: [string, string][]) => invoke('game_start', { id, runner, extraArgs, env }),
  running: () => invoke<string | null>('game_running'),
  onExit: (cb: (e: GameExit) => void) => listen<GameExit>('game-exit', (e) => cb(e.payload)),
  backups: (id: string) => invoke<{ name: string; when: number; size: number; saves: number; note: string | null }[]>('backups_list', { id }),
  backupRestore: (id: string, name: string) => invoke('backup_restore', { id, name }),
  backupExport: (id: string, name: string | null, dest: string) => invoke('backup_export', { id, name, dest }),
  backupImport: (id: string, path: string) => invoke<number>('backup_import', { id, path }),
  openUrl: (url: string) => invoke('open_url', { url }),
  openFolder: (which: string, runner: string | null, id?: string) => invoke('open_folder', { which, id, runner }),
}
export const fullApi = { ...api, ...sys, ...game }
