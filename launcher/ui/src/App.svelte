<script lang="ts">
  import { onMount } from 'svelte'
  import markup from './legacy/markup.html?raw'
  import { initLegacy } from './legacy/app.js'
  import { wireWindow } from './window'
  import { fullApi as api, inTauri } from './backend'
  import { getVersion } from '@tauri-apps/api/app'

  let root: HTMLDivElement

  onMount(async () => {
    root.innerHTML = markup
    // the animated garden is a separate file (about 1 MB), loaded once
    const svg = await (await fetch('/garden/garden.svg')).text()
    const gsvg = root.querySelector('.gsvg')
    if (gsvg) gsvg.innerHTML = svg.replace(/^<svg[^>]*>/, '').replace(/<\/svg>\s*$/, '')
    let boot = null
    if (inTauri()) {
      try {
        boot = await api.boot()
        const [disc, paths, oldSaves, protons, playing] = await Promise.all([api.discStatus(), api.paths(), api.oldSavesFind(), api.protons(), api.running()])
        const fi = await api.folderInfo(paths.dataDir)
        Object.assign(boot, { disc, dataDir: paths.dataDir, freeText: fi.freeText, oldSaves, protons, playing, platform: paths.platform, version: await getVersion() })
      } catch (e) { console.error(e) }
    }
    initLegacy(boot, inTauri() ? api : null)
    if (inTauri()) wireWindow()
  })
</script>

<div bind:this={root} class="root"></div>

<style>
  .root { display: contents; }
</style>
