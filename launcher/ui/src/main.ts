import { mount } from 'svelte'
import '@fontsource/fredoka/400.css'
import '@fontsource/fredoka/500.css'
import '@fontsource/fredoka/600.css'
import '@fontsource/fredoka/700.css'
import '@fontsource/nunito/400.css'
import '@fontsource/nunito/600.css'
import '@fontsource/nunito/700.css'
import '@fontsource/nunito/800.css'
import '@fontsource/jetbrains-mono/400.css'
import '@fontsource/jetbrains-mono/600.css'
import './app.css'
import App from './App.svelte'

// nothing in the launcher is meant to be dragged as a ghost image (files dropped from the file manager still work)
document.addEventListener('dragstart', (e) => {
  if (!(e.target instanceof HTMLElement && e.target.closest('.drop'))) e.preventDefault()
})

export default mount(App, { target: document.getElementById('root')! })
