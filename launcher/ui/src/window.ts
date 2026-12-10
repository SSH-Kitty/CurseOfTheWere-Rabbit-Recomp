import { getCurrentWindow } from '@tauri-apps/api/window'

type Legacy = { isRunning: () => boolean; toast: (m: string, k?: string) => void }

/** Our own title bar and window edges: the window has no system decorations. */
export function wireWindow() {
  const win = getCurrentWindow()
  const legacy = (window as unknown as { __cotwr: Legacy }).__cotwr

  document.querySelector('.drag')?.setAttribute('data-tauri-drag-region', '')
  document.querySelector('.page-title')?.setAttribute('data-tauri-drag-region', '')

  document.querySelectorAll<HTMLButtonElement>('.winctl button').forEach((b) => {
    b.onclick = async () => {
      const what = b.dataset.win
      if (what === 'min') await win.minimize()
      else if (what === 'max') await win.toggleMaximize()
      else if (legacy?.isRunning()) legacy.toast('The game is still running. Close the game first; the launcher stays open to catch crashes.', 'bad')
      else await win.close()
    }
  })

  // resize handles on every edge and corner (frameless windows have none on Linux)
  const dirs = ['North', 'South', 'East', 'West', 'NorthEast', 'NorthWest', 'SouthEast', 'SouthWest'] as const
  for (const d of dirs) {
    const h = document.createElement('div')
    h.className = 'rz rz-' + d.toLowerCase()
    h.addEventListener('mousedown', (e) => { if (e.button === 0) { e.preventDefault(); win.startResizeDragging(d) } })
    document.body.append(h)
  }
  const syncMax = async () => document.body.classList.toggle('win-max', await win.isMaximized())
  win.onResized(syncMax); syncMax()
}
