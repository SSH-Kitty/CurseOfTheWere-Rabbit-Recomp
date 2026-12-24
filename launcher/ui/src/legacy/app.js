// @ts-nocheck
/* The prototype's script, ported as-is. Pieces move into Svelte components and Tauri commands step by step. */
export function initLegacy(boot, API) {
"use strict";
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
// a profile's letter for its avatar; a hand-edited profile.json may have an empty name
const initial = n => (String(n ?? "")[0] || "?").toUpperCase();
const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const store = {
  get(k, d) { try { const v = localStorage.getItem("cotwr." + k); return v == null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem("cotwr." + k, JSON.stringify(v)); } catch {} }
};

/* ---------------- settings model (keys = settings.toml) ---------------- */
const TABS = [
  { id: "display", name: "Display", rows: [
    { k: "display_mode", t: "sel", l: "Display mode", h: "Borderless covers the screen without changing its resolution", o: [["fullscreen","Fullscreen"],["borderless","Borderless"],["windowed","Windowed"]], d: "borderless" },
    { k: "resolution", t: "sel", l: "Resolution", h: "Desktop uses your screen's own size", o: [["0x0","Desktop (2560 x 1440)"],["1920x1080","1920 x 1080"],["1600x900","1600 x 900"],["1280x720","1280 x 720"],["640x480","640 x 480 (original)"]], d: "0x0" },
    { k: "monitor", t: "sel", l: "Screen", h: "Which monitor the game opens on", o: [["0","Screen 1 (main)"],["1","Screen 2"]], d: "0" },
    { k: "render_percent", t: "sel", l: "Render scale", h: "Above 100% sharpens the picture, below 100% runs faster", o: [["50","50%"],["75","75%"],["100","100%"],["125","125%"],["150","150%"],["200","200%"]], d: "100" },
    { k: "fps_cap", t: "sel", l: "Frame rate cap", o: [["30","30 FPS"],["60","60 FPS"],["1","Monitor refresh rate"],["0","Unlimited"]], d: "60" },
    { k: "vsync", t: "sw", l: "V-Sync", h: "Stops screen tearing", d: true },
    { k: "renderer", t: "sel", l: "Renderer", h: "The native Linux build always uses Vulkan", o: [["vulkan","Vulkan"],["d3d12","Direct3D 12"],["d3d11","Direct3D 11"]], d: "vulkan" },
  ]},
  { id: "graphics", name: "Graphics", rows: [
    { k: "texture_pack", t: "sel", l: "Textures", h: "Packs are folders in textures/packs", o: [["off","Original"],["HD","HD"]], d: "HD" },
    { k: "anisotropic_filtering", t: "sel", l: "Texture filtering", o: [["0","Game default"],["2","2x"],["4","4x"],["8","8x"],["16","16x"]], d: "0" },
    { k: "fxaa", t: "sw", l: "FXAA", h: "Smooths jagged edges (Vulkan)", d: false },
    { k: "sharpen", t: "rng", l: "Sharpening", h: "Vulkan", min: 0, max: 100, step: 20, u: "%", d: 0 },
    { k: "brightness", t: "rng", l: "Brightness", h: "Vulkan", min: 70, max: 150, step: 5, u: "%", d: 100 },
    { k: "field_of_view", t: "rng", l: "Field of view", min: 90, max: 140, step: 5, u: "%", d: 100 },
    { k: "detail_distance", t: "sel", l: "Detail distance", h: "Keeps detailed models further from the camera", o: [["0","Game default"],["1","Far"],["2","Further"],["3","Furthest"]], d: "0" },
    { k: "ultrawide", t: "sw", l: "Ultrawide", h: "Experimental: fills screens wider than 16:9", d: false },
    { k: "depth_of_field", t: "sw", l: "Depth of field", d: true },
    { k: "glow", t: "sw", l: "Glow", d: true },
    { k: "heat_haze", t: "sw", l: "Heat haze", d: true },
    { k: "show_fps", t: "sw", l: "Show FPS counter", d: false },
  ]},
  { id: "audio", name: "Audio", rows: [
    { k: "audio_output", t: "sel", l: "Output", o: [["0","Automatic"],["1","Stereo"],["2","5.1 surround"],["3","Mono"]], d: "0" },
    { k: "master_volume", t: "rng", l: "Master volume", min: 0, max: 100, step: 5, u: "%", d: 100 },
    { k: "mute_in_background", t: "sw", l: "Mute in background", h: "Silences the game when its window isn't focused", d: true },
  ]},
  { id: "controls", name: "Controls", rows: [
    { k: "keyboard_mouse", t: "sw", l: "Keyboard and mouse", h: "Act as controller 1", d: true },
    { k: "mouse_look", t: "sw", l: "Mouse look", h: "Hides the cursor and turns the camera with the mouse", d: true },
    { k: "mouse_sensitivity", t: "rng", l: "Mouse sensitivity", min: 1, max: 20, step: 1, u: "", d: 5 },
    { k: "mouse_invert_x", t: "sw", l: "Invert mouse X", d: false },
    { k: "wheel_invert", t: "sw", l: "Invert mouse wheel", d: false },
    { k: "camera_speed", t: "rng", l: "Camera speed", h: "Right stick", min: 50, max: 200, step: 10, u: "%", d: 100 },
    { k: "stick_deadzone", t: "rng", l: "Stick deadzone", h: "0 uses the game's own", min: 0, max: 30, step: 5, u: "%", d: 0 },
    { k: "rumble", t: "rng", l: "Rumble", min: 0, max: 100, step: 10, u: "%", d: 100 },
  ]},
  { id: "keys", name: "Key binds", rows: [] },
  { id: "game", name: "Game", rows: [
    { k: "skip_intro", t: "sw", l: "Skip intro", h: "Skips the start-up logos", d: true },
    { k: "pause_in_background", t: "sw", l: "Pause in background", d: false },
    { k: "hide_hud", t: "sw", l: "Hide HUD", h: "Also F6 in game", d: false },
    { k: "button_hints", t: "sw", l: "Menu hints", h: "The help bar at the bottom of the menus", d: false },
    { k: "discord_status", t: "sw", l: "Discord status", h: "Takes effect the next time the game starts", d: true },
  ]},
  { id: "advanced", name: "Advanced", rows: [
    { k: "dump_textures", t: "sw", l: "Dump textures", h: "Saves every texture the game draws, for making packs", d: false },
    { k: "texture_dump_format", t: "sel", l: "Dump format", o: [["0","PNG"],["1","DDS"]], d: "0" },
    { k: "join_ip", t: "txt", l: "Co-op host address", h: "Only needed beyond your local network", ph: "192.168.1.20", d: "" },
    { k: "discord_client_id", t: "txt", l: "Discord application ID", h: "Leave empty to use the project's own", ph: "123456789012345678", d: "" },
  ]},
];
const KEY_TARGETS = [
  ["move_up","Move forward",["W"]],["move_down","Move back",["S"]],["move_left","Move left",["A"]],["move_right","Move right",["D"]],
  ["look_up","Look up",["I"]],["look_down","Look down",["K"]],["look_left","Look left",["J"]],["look_right","Look right",["L"]],
  ["a","A (jump, confirm)",["Space","Enter"]],["b","B (back)",["Q","Backspace"]],["x","X",["E"]],["y","Y",["R"]],
  ["white","White",["Z"]],["black","Black",["C"]],["left_trigger","Left trigger",["MouseRight"]],["right_trigger","Right trigger",["MouseLeft"]],
  ["start","Start (pause)",["Escape"]],["back","Back",["Tab"]],["left_stick","Left stick press",["Shift"]],["right_stick","Right stick press",["MouseMiddle"]],
  ["dpad_up","D-pad up",["Up"]],["dpad_down","D-pad down",["Down"]],["dpad_left","D-pad left",["Left"]],["dpad_right","D-pad right",["Right"]],
];
const RESERVED = { F5: "F5 turns the free camera on and off", F6: "F6 hides the HUD", F11: "F11 saves a debug capture for bug reports in the game", F12: "F12 takes a screenshot in the game" };
const defaults = () => { const s = {}; TABS.forEach(t => t.rows.forEach(r => s[r.k] = r.d)); s.keys = {}; KEY_TARGETS.forEach(([k,,d]) => s.keys[k] = d.slice()); return s; };

/* ---------------- state ---------------- */
const newProfile = (name) => ({ id: Math.random().toString(36).slice(2, 9), name, created: Date.now(), last: null, minutes: 0, settings: defaults(),
  backups: [] });
let S = store.get("state", null);
if (!S || !S.profiles || !S.profiles.length) {
  const w = newProfile("Wererabbit"); w.last = Date.now() - 86400000 + 3600000 * 3; w.minutes = 372;
  w.backups = [
    { name: "Before restore", when: Date.now() - 86400000 * 3, size: "212 KB", auto: false },
    ...[0,1,2,3].map(i => ({ name: "Game start", when: Date.now() - 86400000 * (i + 1) - 7200000 * i, size: "208 KB", auto: true })),
  ];
  S = { profiles: [w], active: w.id, installed: false, iso: { name: "", size: "" }, built: false,
    firstRun: true, theme: "system", reduce: false, collapsed: false, page: "dashboard", runMode: "native", channel: "stable", checkAtStart: true };
}
// In the app, profiles and their settings come from the data folder (boot) and changes go back through API.
const fromBoot = (b) => b.profiles.map(bp => ({ id: bp.id, name: bp.name, created: bp.created, last: bp.lastPlayed || null, minutes: bp.minutes || 0,
  settings: Object.assign(defaults(), bp.settings, { keys: Object.assign(defaults().keys, bp.keys || {}) }), backups: [] }));
if (boot) {
  S.profiles = fromBoot(boot); S.active = boot.active;
  S.installed = !!boot.disc; S.iso = boot.disc ? { name: boot.disc.name, size: (boot.disc.size / 1e9).toFixed(1) + " GB" } : { name: "", size: "" };
  S.built = S.built && S.installed; // until refreshRuntime() has looked
  S.dataDir = boot.dataDir; S.freeText = boot.freeText; S.oldSaves = boot.oldSaves || null;
}
/* what the game runs with: null is this system's own build, else the id of a Proton */
const onWindows = !!boot && boot.platform === "windows";
const protons = boot ? boot.protons || [] : [{ id: "GE-Proton11-17", name: "GE-Proton11-17" }, { id: "proton-cachyos", name: "proton-cachyos-11.0" }, { id: "wine", name: "System Wine" }];
const runnerFor = (mode, id) => mode === "proton" && protons.length ? (protons.find(p => p.id === id) || protons[0]).id : null;
const runner = () => runnerFor(S.runMode, S.proton);
const protonName = () => (protons.find(p => p.id === runner()) || {}).name;
const protonOptions = (id) => protons.map((p, i) => `<option value="${esc(p.id)}"${p.id === runnerFor("proton", id) ? " selected" : ""}>${esc(p.name)}${i === 0 ? " (recommended)" : ""}</option>`).join("");
/* copies the game files into place if needed, and finds out whether its code is built */
async function refreshRuntime() {
  if (!API) return;
  try {
    const r = await API.runtimeStatus(runner());
    S.built = r.built && S.installed; save(); renderAll();
    if (r.problem) toast(r.problem, "bad");
  } catch (e) { apiErr(e); }
}
const apiErr = (e) => toast(String(e && e.message || e), "bad");
async function reloadProfiles() { if (!API) return; const b = await API.boot(); S.profiles = fromBoot(b); S.active = b.active; save(); renderAll(); }
const save = () => store.set("state", S);
const prof = () => S.profiles.find(p => p.id === S.active) || S.profiles[0];
let running = false, runStart = 0, runTimer = 0, version = boot && boot.version ? boot.version.replace(/\.0$/, "") : "1.2";

/* ---------------- toasts ---------------- */
function toast(msg, kind = "") {
  const t = document.createElement("div"); t.className = "toast " + kind; t.setAttribute("role", "status");
  t.innerHTML = (kind === "bad" ? '<svg width="20" height="20" style="color:#ffb4a6"><use href="#i-alert"/></svg>' : kind === "ok" ? '<svg width="20" height="20" style="color:#9de39b"><use href="#i-check"/></svg>' : "") + "<span>" + esc(msg) + "</span>";
  $("#toasts").append(t);
  setTimeout(() => { t.classList.add("out"); setTimeout(() => t.remove(), 260); }, 3400);
}

/* ---------------- modal helper ---------------- */
let modalStack = [];
function modal(html, cls = "", onClose) {
  const o = document.createElement("div"); o.className = "overlay";
  o.innerHTML = `<div class="modal ${cls}" role="dialog" aria-modal="true">${html}</div>`;
  const close = () => { o.remove(); modalStack = modalStack.filter(m => m !== close); onClose && onClose(); };
  o.addEventListener("mousedown", e => { if (e.target === o) close(); });
  document.body.append(o); modalStack.push(close);
  setTimeout(() => { const f = o.querySelector("input,[data-focus],.btn"); f && f.focus(); }, 30);
  return { el: o.firstElementChild, close };
}
// body is plain text; html (markup with every value escaped by the caller) only where formatting is needed
function confirmBox({ title, body = "", html, ok = "Confirm", kind = "danger" }) {
  return new Promise(res => {
    const m = modal(`<h2>${esc(title)}</h2><p class="muted">${html ?? esc(body)}</p><div class="acts"><button class="btn ghost" data-x>Cancel</button><button class="btn ${kind}" data-ok data-focus>${esc(ok)}</button></div>`, "", () => res(false));
    m.el.querySelector("[data-x]").onclick = () => m.close();
    m.el.querySelector("[data-ok]").onclick = () => { res(true); m.el.parentElement.remove(); modalStack.pop(); };
  });
}
function askName({ title, value = "", ok = "Save" }) {
  return new Promise(res => {
    const m = modal(`<h2>${esc(title)}</h2><label for="nmIn" class="muted" style="font-size:13px">Profile name (1-32 characters)</label>
      <input type="text" id="nmIn" maxlength="32" value="${esc(value)}"><div id="nmErr" class="faint" style="min-height:18px;font-size:13px;color:#ffb4a6"></div>
      <div class="acts"><button class="btn ghost" data-x>Cancel</button><button class="btn cheese" data-ok>${esc(ok)}</button></div>`, "", () => res(null));
    const inp = m.el.querySelector("#nmIn"), err = m.el.querySelector("#nmErr");
    const go = () => {
      const v = inp.value.trim();
      if (!v) return err.textContent = "Give the profile a name.";
      if (/[\\/:*?"<>|]/.test(v) || v.includes("..")) return err.textContent = "Names can't contain \\ / : * ? \" < > | or two dots in a row.";
      if (S.profiles.some(p => p.name.toLowerCase() === v.toLowerCase() && p.name !== value)) return err.textContent = "There's already a profile with that name.";
      res(v); m.el.parentElement.remove(); modalStack.pop();
    };
    inp.addEventListener("keydown", e => { if (e.key === "Enter") go(); });
    m.el.querySelector("[data-ok]").onclick = go; m.el.querySelector("[data-x]").onclick = () => m.close();
    setTimeout(() => { inp.focus(); inp.select(); }, 40);
  });
}

/* ---------------- theme ---------------- */
const phase = (d = new Date()) => { const h = d.getHours(); return h >= 5 && h < 8 ? "dawn" : h >= 8 && h < 18 ? "day" : h >= 18 && h < 21 ? "dusk" : "night"; };
const themePick = () => ({ system: "auto", light: "day", dark: "night" })[S.theme] || S.theme || "auto";
const curTime = () => themePick() === "auto" ? phase() : themePick();
const seasonOf = (d = new Date()) => { const m = d.getMonth(); return m === 11 || m <= 1 ? "winter" : m <= 4 ? "spring" : m <= 7 ? "summer" : "autumn"; };
const curSeason = () => (S.season && S.season !== "auto") ? S.season : seasonOf();
const isNight = () => ["dusk", "night"].includes(curTime());
/* time of day, season and weather changes crossfade: a frozen copy of the old garden dissolves over the new one */
/* Season and time changes: a still picture of the current scene covers the garden at once, the garden switches
   underneath out of sight, then the picture fades away. The live garden keeps every animation. */
let sceneReady = false, pend = null, xfadeT = 0, xgen = 0;
const SNAPS = {};
["spring", "summer", "autumn", "winter"].forEach(se => ["dawn", "day", "dusk", "night"].forEach(t => {
  const im = new Image(); im.src = `/garden/snaps/${se}-${t}.webp`; im.decode?.().catch(() => {}); SNAPS[se + "-" + t] = im;
}));
const activeScene = () => $(".scene");
function sceneTarget(o) { const first = !pend; pend = Object.assign(pend || {}, o); if (first) queueMicrotask(commitScene); }
function setState(el, data) { el.classList.add("swap"); Object.assign(el.dataset, data); el.getBoundingClientRect(); requestAnimationFrame(() => requestAnimationFrame(() => el.classList.remove("swap"))); }
function finishFade() { clearTimeout(xfadeT); xgen++; const sn = $(".snap"); sn.hidden = true; sn.style.transition = ""; sn.style.opacity = ""; }
function commitScene() {
  const p = pend; pend = null; if (!p) return;
  const sc = $(".scene"), sn = $(".snap");
  if (!Object.keys(p).some(k => sc.dataset[k] !== p[k])) return;
  const seasonOrTime = (p.time && p.time !== sc.dataset.time) || (p.season && p.season !== sc.dataset.season);
  const img = SNAPS[sc.dataset.season + "-" + sc.dataset.time];
  if (!sceneReady || !seasonOrTime || S.reduce || matchMedia("(prefers-reduced-motion: reduce)").matches || sc.classList.contains("paused") || !img || !img.complete) {
    sceneReady = true; finishFade(); setState(sc, p); return;   // weather fades by itself
  }
  const g = ++xgen; clearTimeout(xfadeT);
  if (sn.hidden || sn.src.indexOf(img.src) < 0) { sn.src = img.src; }
  sn.style.transition = "none"; sn.style.opacity = "1"; sn.hidden = false;
  requestAnimationFrame(() => {                    // the picture is on screen: now change the garden behind it
    if (g !== xgen) return;
    setState(sc, p);
    requestAnimationFrame(() => requestAnimationFrame(() => { xfadeT = setTimeout(() => {
      if (g !== xgen) return;
      sn.style.transition = "opacity .7s cubic-bezier(.45,0,.25,1)"; sn.style.opacity = "0";
      xfadeT = setTimeout(() => { if (g === xgen) finishFade(); }, 760);
    }, 180); }));
  });
}
function sceneSet(t, se) { sceneTarget({ time: t, season: se }); }
function applyTheme() {
  const t = curTime(), night = isNight();
  document.documentElement.setAttribute("data-theme", night ? "dark" : "light");
  sceneSet(t, curSeason()); document.documentElement.dataset.tod = t;
  if ($("#seasonSel")) $("#seasonSel").value = S.season || "auto";
  $("#themeIcon").innerHTML = night ? '<use href="#i-moon"/>' : '<use href="#i-sun"/>';
  $("#themeBtn").title = (themePick() === "auto" ? "Following the clock (" + t + "). " : "") + (night ? "Switch to day" : "Switch to night");
  $("#themeSel").value = themePick();
  document.body.classList.toggle("reduce-motion", !!S.reduce); $("#rmSw").checked = !!S.reduce;
  if ($("#animSw")) { $("#animSw").checked = S.anim !== false; $("#sbSel").value = String(S.standbyMin == null ? 2 : S.standbyMin); if (typeof updatePause === "function") try { updatePause(); } catch {} }
}
setInterval(applyTheme, 60000);
$("#themeBtn").onclick = () => { S.theme = isNight() ? "day" : "night"; applyTheme(); save(); toast((isNight() ? "Night" : "Day") + ". Pick \"Follow the clock\" in Launcher settings to go back to automatic."); };
$("#seasonSel").onchange = e => { S.season = e.target.value; applyTheme(); save(); if (typeof renderDvWx === "function" && S.dev) renderDvWx(); };
$("#themeSel").onchange = e => { S.theme = e.target.value; applyTheme(); save(); };
$("#rmSw").onchange = e => { S.reduce = e.target.checked; applyTheme(); save(); };

/* ---------------- navigation ---------------- */
const TITLES = { dashboard: ["Dashboard", ""], install: ["Install", "disc image and game code"], configure: ["Configure", "game settings"], profiles: ["Profiles", "saves and backups"], launcher: ["Launcher settings", ""], dev: ["Developer", "tools for testing"] };
function go(page, push = true) {
  if (!TITLES[page] || (page === "dev" && !S.dev)) page = "dashboard";
  if (typeof dlog === "function") dlog("page: " + page);
  S.page = page; save();
  $$(".page").forEach(p => p.classList.toggle("on", p.id === "p-" + page));
  $$("#nav a").forEach(a => a.classList.toggle("on", a.dataset.page === page));
  const [t, sub] = TITLES[page]; $("#pageTitle").innerHTML = esc(t) + (sub ? `<small>${esc(sub)}</small>` : "");
  $("#cogBtn").style.background = page === "launcher" ? "rgba(244,198,78,.3)" : "";
  $("#main").scrollTop = 0;
  if (page === "dev" && typeof renderDev === "function") renderDev();
  if (push && location.hash !== "#" + page) history.replaceState(null, "", "#" + page);
}
$$("#nav a").forEach(a => a.addEventListener("click", e => { e.preventDefault(); go(a.dataset.page); }));
$("#cogBtn").onclick = () => go("launcher");
$("#brandBtn").onclick = () => { go("launcher"); setTimeout(() => $("#p-launcher .card:last-child")?.scrollIntoView({ behavior: "smooth", block: "start" }), 80); };
addEventListener("hashchange", () => go(location.hash.slice(1), false));
$("#railBtn").onclick = () => { S.collapsed = !S.collapsed; $("#app").classList.toggle("collapsed", S.collapsed); $("#railBtn").setAttribute("aria-label", S.collapsed ? "Expand menu" : "Collapse menu"); save(); };

/* window controls (desktop app only) */
// window buttons are wired to the real window in window.ts; closing is refused while the game runs
window.__cotwr = { isRunning: () => running, toast: (m, k) => toast(m, k) };

/* ---------------- profile switcher ---------------- */
let menuEl = null;
function closeMenu() { menuEl && menuEl.remove(); menuEl = null; }
$("#profileBtn").onclick = e => {
  e.stopPropagation(); if (menuEl) return closeMenu();
  if (running) return toast("Close the game before switching profiles.", "bad");
  const r = $("#profileBtn").getBoundingClientRect();
  menuEl = document.createElement("div"); menuEl.className = "menu"; menuEl.setAttribute("role", "menu");
  menuEl.innerHTML = S.profiles.map(p => `<button class="mi" role="menuitem" data-id="${esc(p.id)}"><span class="avatar">${esc(initial(p.name))}</span><span style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(p.name)}</span>${p.id === S.active ? '<svg width="18" height="18" style="color:var(--cheese)"><use href="#i-check"/></svg>' : ""}</button>`).join("")
    + `<hr><button class="mi" data-manage><svg width="20" height="20"><use href="#i-users"/></svg>Manage profiles</button>`;
  menuEl.style.top = (r.bottom + 8) + "px"; menuEl.style.right = Math.max(12, innerWidth - r.right) + "px";
  document.body.append(menuEl);
  menuEl.onclick = ev => {
    const b = ev.target.closest(".mi"); if (!b) return;
    if (b.dataset.manage != null) go("profiles"); else switchProfile(b.dataset.id);
    closeMenu();
  };
};
document.addEventListener("click", e => { if (menuEl && !menuEl.contains(e.target)) closeMenu(); const up = $("#updatePop"); if (!up.hidden && !up.contains(e.target) && !$("#versionBtn").contains(e.target)) up.hidden = true; });
function switchProfile(id) { if (id === S.active) return; S.active = id; save(); renderAll(); API?.setActive(id).catch(apiErr); toast("Switched to " + prof().name, "ok"); }

/* ---------------- dashboard ---------------- */
function fmtAgo(t) {
  if (!t) return "Never";
  const d = new Date(t), now = new Date(), hm = d.toTimeString().slice(0, 5);
  const days = Math.floor((new Date(now.toDateString()) - new Date(d.toDateString())) / 864e5);
  return days === 0 ? "Today, " + hm : days === 1 ? "Yesterday, " + hm : d.toLocaleDateString(undefined, { day: "numeric", month: "short" }) + ", " + hm;
}
const fmtMin = m => m < 60 ? m + " min" : Math.floor(m / 60) + " h " + (m % 60) + " min";
function renderDash() {
  const p = prof();
  $("#heroProfile").textContent = "Profile: " + p.name;
  $("#stLast").textContent = fmtAgo(p.last); $("#stTime").textContent = fmtMin(p.minutes);
  $("#stMode").textContent = onWindows ? "Windows" : runner() ? protonName() : "Native Linux";
  const chip = $("#heroChip"), btn = $("#playBtn"), title = $("#heroTitle"), sub = $("#heroSub");
  const ready = S.installed && S.built;
  $("#playIc").innerHTML = !S.installed && !running ? '<use href="#i-disc"/>' : !S.built && !running ? '<use href="#i-cpu"/>' : '<use href="#i-play"/>';
  $("#playHint").textContent = running ? "" : ready ? "F5 starts the game" : !S.installed ? "Opens the Install page" : "Takes up to a few minutes, once";
  btn.classList.toggle("running", running);
  if (running) {
    chip.className = "chip ok"; chip.innerHTML = '<span class="led" style="width:8px;height:8px;border-radius:50%;background:var(--ok)"></span>Running';
    title.textContent = "Game running"; sub.textContent = "Game settings are locked until the game closes. If it crashes, the launcher shows what went wrong.";
    $("#playTxt").textContent = "Running"; btn.disabled = false;
  } else if (!S.installed) {
    chip.className = "chip warn"; chip.textContent = "Not installed";
    title.textContent = "Add your disc image"; sub.textContent = "Add your own dump of the original Xbox game on the Install page.";
    $("#playTxt").textContent = "Install"; btn.disabled = false;
  } else if (!S.built) {
    chip.className = "chip warn"; chip.textContent = "Game code not built";
    title.textContent = "Build the game code"; sub.textContent = "The game's code is built from your disc once. It takes up to a few minutes.";
    $("#playTxt").textContent = "Build and play";
  } else {
    chip.className = "chip ok"; chip.innerHTML = '<svg width="14" height="14"><use href="#i-check"/></svg>Ready to play';
    title.textContent = "Ready to play";
    sub.textContent = "Disc image checked and game code built.";
    $("#playTxt").textContent = "Play";
  }
  const rows = [
    { ic: "i-disc", t: "Disc image", s: S.installed ? S.iso.name + " · " + S.iso.size : "No disc image added yet", ok: S.installed, fix: "Add disc image", act: () => go("install") },
    { ic: "i-check", t: "Release check", s: S.installed ? "NTSC-U / PAL version 2 · default.xbe SHA-256 0d301e48…641ea6" : "Waiting for a disc image", ok: S.installed, fix: null },
    { ic: "i-cpu", t: "Game code", s: S.built ? "Built for v" + version + " from your disc" : "Not built yet (up to a few minutes)", ok: S.built && S.installed, fix: "Build now", act: () => buildCode() },
    { ic: "i-folder", t: "Free space", s: (S.freeText || (API ? "…" : "182 GB")) + " free in the data folder", ok: true, fix: null },
  ];
  $("#health").innerHTML = rows.map((r, i) => `<div class="health-row"><div class="ic"><svg><use href="#${r.ic}"/></svg></div><div><b>${esc(r.t)}</b><span class="sub">${esc(r.s)}</span></div>
    <div>${r.ok ? '<span class="chip ok">OK</span>' : (r.fix ? `<button class="btn cheese sm" data-fix="${i}" data-lock>${esc(r.fix)}</button>` : '<span class="chip warn">Waiting</span>')}</div></div>`).join("");
  $$("#health [data-fix]").forEach(b => b.onclick = () => rows[+b.dataset.fix].act());
  lockUI();
}
$("#playBtn").onclick = () => {
  if (running) return toast("The game is already running.");
  if (!S.installed) return go("install");
  if (!S.built) return buildCode(true);
  startGame();
};
$("#recheckBtn").onclick = async () => {
  toast("Checking…");
  if (API) { try { S.installed = !!(await API.discStatus()); } catch (e) { return apiErr(e); } await refreshRuntime(); }
  toast(S.installed ? S.built ? "Everything looks good." : "The game code isn't built yet." : "No disc image yet: add one on the Install page.", S.installed && S.built ? "ok" : "bad");
};

/* ---------------- running + crash ---------------- */
/* the real game: started through the backend, its end reported by a "game-exit" event */
let exitUn = null;
async function startGame() {
  if (API) {
    if (!exitUn) exitUn = API.onExit(onGameExit);
    const args = S.dev && S.devArgs ? S.devArgs.trim().split(/\s+/).filter(Boolean) : [];
    let env = [];
    if (S.dev) {
      env = ENV.filter(([kv]) => S.env && S.env[kv]).map(([kv]) => kv.split("="));
      (S.devVars || "").split("\n").map(l => l.trim()).forEach(l => { const m = /^([A-Za-z_][A-Za-z0-9_]*)=(.*)$/.exec(l); if (m) env.push([m[1], m[2]]); });
    }
    try { await API.start(prof().id, runner(), args, env); } catch (e) { return apiErr(e); }
  }
  dlog("game started: " + (runner() ? protonName() : "native") + ", profile " + prof().name);
  running = true; runStart = Date.now(); renderAll(); updatePause(); leaveStandby();
  $("#runPill").hidden = false;
  toast("Starting the game with the " + prof().name + " profile…", "ok");
  clearInterval(runTimer);
  runTimer = setInterval(() => { const s = Math.floor((Date.now() - runStart) / 1000); $("#runPillTxt").textContent = "Running · " + String(Math.floor(s / 60)).padStart(2, "0") + ":" + String(s % 60).padStart(2, "0"); }, 1000);
  $("#runPillTxt").textContent = "Running · 00:00";
  showExitButton();
}
function showExitButton() {
  let b = $("#pxExit");
  if (!b) { b = document.createElement("button"); b.className = "btn ghost"; b.id = "pxExit"; b.textContent = "Game quits normally"; $("#proto").insertBefore(b, $("#pxCrash")); b.onclick = () => stopGame(); }
  b.hidden = !running;
}
function onGameExit(ex) {
  if (!running) return;
  dlog(ex.ok ? "game closed normally" : "game ended: " + ex.code + " " + ex.title, ex.ok ? "i" : "w");
  const p = prof(); p.last = Date.now(); p.minutes += ex.minutes; save();
  running = false; clearInterval(runTimer); updatePause(); resetIdle(); $("#runPill").hidden = true; showExitButton(); renderAll();
  if (ex.ok) toast("Game closed." + (ex.minutes ? " " + fmtMin(ex.minutes) + " added to " + p.name + "." : ""), "ok");
  else showCrashData({ code: ex.code, title: ex.title, what: ex.what, fix: ex.fix,
    log: ex.log.map(l => /error|signal|exception/i.test(l) ? `<span class="e">${esc(l)}</span>` : esc(l)) });
}
function stopGame(crash) {
  if (running) dlog(crash ? "game ended with an error: " + crash : "game closed normally", crash ? "w" : "i");
  if (!running) return;
  const mins = Math.max(1, Math.round((Date.now() - runStart) / 60000));
  // a simulated end (prototype and Developer buttons): the backend counts a real run's time itself
  const p = prof(); p.last = Date.now(); p.minutes += mins; save();
  running = false; clearInterval(runTimer); updatePause(); resetIdle(); $("#runPill").hidden = true; showExitButton(); renderAll();
  if (!crash) toast("Game closed. " + fmtMin(mins) + " added to " + p.name + ".", "ok");
  else showCrash(crash);
}
const CRASHES = {
  segv: { code: "Signal 11 (SIGSEGV)", title: "The game crashed while running", what: "The game tried to read memory it shouldn't, which usually means a bug in the port rather than anything on your PC.",
    fix: "Start the game again; your last save is safe. If it keeps happening at the same place, report it with the details below so it can be fixed.",
    log: ["[12:41:07] Game: default.xbe in …/assets/game.iso, sha1 f0d1b278…", "[12:41:09] Renderer: Vulkan on an example graphics card", "[12:53:22] Save: GAME.SAV written (slot 1)", '<span class="e">error: signal 11 at 0x7f3a2c41d0e0 (guest 0025D6AD)</span>', '<span class="e">error:   guest stack: 0025D6AD 0025FB50 000C98C0 000C7230</span>'] },
  gpu: { code: "Exit code 1", title: "Vulkan could not be started", what: "Your graphics card or its driver couldn't start the Vulkan renderer the game is set to use.",
    fix: "Update your graphics driver. On Windows you can also pick Direct3D 12 or 11 under Configure > Display > Renderer.",
    log: ["[09:02:11] Game: default.xbe in …/assets/game.iso, sha1 f0d1b278…", '<span class="e">error: Renderer: Vulkan could not be started</span>', '<span class="e">error: d3d: renderer init failed</span>'] },
};
function showCrash(kind) { showCrashData(CRASHES[kind]); }
function showCrashData(c) {
  const details = `Curse of the Were-Rabbit Recompiled v${version} (${onWindows ? "Windows" : "Linux, " + (runner() ? protonName() : "native")})\n${c.code}: ${c.title}\n\n` + c.log.map(l => l.replace(/<[^>]+>/g, "")).join("\n");
  const m = modal(`<div class="crash-head"><div class="crash-icon"><svg><use href="#i-bug"/></svg></div><div><span class="chip bad mono">${esc(c.code)}</span><h2 style="margin-top:6px">${esc(c.title)}</h2></div></div>
    <div><b style="font-family:var(--f-display);font-weight:600">What happened</b><p class="muted" style="margin-top:2px">${esc(c.what)}</p></div>
    <div><b style="font-family:var(--f-display);font-weight:600">What you can do</b><p class="muted" style="margin-top:2px">${esc(c.fix)}</p></div>
    <div class="logbox scroll">${c.log.join("\n")}</div>
    <div class="acts" style="justify-content:space-between">
      <div class="row"><button class="btn ghost sm" data-copy>Copy details</button><button class="btn ghost sm" data-logs><svg><use href="#i-folder"/></svg>Open logs folder</button>
      <a class="btn ghost sm" href="https://github.com/SSH-Kitty/CurseOfTheWere-Rabbit-Recomp/issues/new" target="_blank" rel="noopener">Report on GitHub ↗</a></div>
      <div class="row"><button class="btn ghost" data-x>Close</button><button class="btn carrot" data-restart><svg><use href="#i-play"/></svg>Restart game</button></div>
    </div>`, "crash");
  m.el.querySelector("[data-x]").onclick = () => m.close();
  m.el.querySelector("[data-logs]").onclick = () => API ? API.openFolder("logs", runner()).catch(apiErr) : toast("In the app this opens the logs folder.");
  m.el.querySelector("[data-restart]").onclick = () => { m.close(); startGame(); };
  m.el.querySelector("[data-copy]").onclick = async () => {
    try { await navigator.clipboard.writeText(details); toast("Details copied. Paste them into your report.", "ok"); }
    catch { const lb = m.el.querySelector(".logbox"); const r = document.createRange(); r.selectNodeContents(lb); getSelection().removeAllRanges(); getSelection().addRange(r); toast("Press Ctrl+C to copy the selected details."); }
  };
}
$("#pxCrash").onclick = () => { S.installed = S.built = true; if (!S.iso.name) S.iso = { name: "Wallace & Gromit - The Curse of the Were-Rabbit (USA).iso", size: "7.3 GB" }; if (!running) startGame(); setTimeout(() => stopGame("segv"), 600); };
$("#pxGpu").onclick = () => { if (running) stopGame(); showCrash("gpu"); };
$("#pxNotInst").onclick = () => { if (running) stopGame(); S.installed = false; S.built = false; save(); renderAll(); go("install"); toast("The disc image was removed (prototype)."); };
$("#pxWizard").onclick = () => { if (running) stopGame(); openWizard(); };
function setFramed(on, quiet) {
  S.framed = on; document.body.classList.toggle("framed", on); save();
  $("#pxFrame").textContent = on ? "Full page" : "Resizable window";
  const dv = $("#dvFrame"); if (dv) dv.checked = on;
  if (!quiet) toast(on ? "Window mode: drag the bottom-right corner to resize (smallest 960 x 600, as in the app). The maximise button or Full page goes back." : "Back to full page.");
}
$("#pxFrame").onclick = () => setFramed(!S.framed);
// double-click on the title area maximises (handled by the window's drag region)
setFramed(!!S.framed, true);
const SEASONS = ["auto", "spring", "summer", "autumn", "winter"];
const pxSeasonLbl = () => $("#pxSeason").textContent = "Season: " + ((S.season || "auto") === "auto" ? "calendar (" + seasonOf() + ")" : S.season);
$("#pxSeason").onclick = () => { S.season = SEASONS[(SEASONS.indexOf(S.season || "auto") + 1) % SEASONS.length]; applyTheme(); save(); pxSeasonLbl(); typeof pxWxLbl === "function" && pxWxLbl(); if (S.dev && S.page === "dev") renderDev(); };
pxSeasonLbl();
const TIMES = ["auto", "dawn", "day", "dusk", "night"];
const pxTimeLbl = () => $("#pxTime").textContent = "Time: " + (themePick() === "auto" ? "clock (" + phase() + ")" : themePick());
$("#pxTime").onclick = () => { S.theme = TIMES[(TIMES.indexOf(themePick()) + 1) % TIMES.length]; applyTheme(); save(); pxTimeLbl(); };
if (!API) setInterval(pxTimeLbl, 2000);  // the prototype bar is hidden in the app
pxTimeLbl();
$("#protoToggle").onclick = () => $("#proto").classList.toggle("min");

/* lock what the game uses while it runs */
const LOCK_TIP = "Close the game to change this";
function lockUI() {
  $$("[data-lock], #cfgBody input, #cfgBody select, #cfgBody .chip-key, [data-lockrow] select").forEach(el => {
    el.disabled = running; if (running) el.closest("[data-tip-host]")?.setAttribute("data-tip", LOCK_TIP);
    el.classList.toggle("is-locked", running);
    if (running) el.setAttribute("title", LOCK_TIP); else if ((el.getAttribute("title") || el.dataset.tt) === LOCK_TIP) { el.removeAttribute("title"); delete el.dataset.tt; }
    if (el._dd) { el._dd.disabled = running; if (running) el._dd.title = LOCK_TIP; else if ((el._dd.getAttribute("title") || el._dd.dataset.tt) === LOCK_TIP) { el._dd.removeAttribute("title"); delete el._dd.dataset.tt; } }
  });
  $$("#cfgBody .set, [data-lockrow]").forEach(r => r.classList.toggle("locked", running));
  $("#profileBtn").disabled = running; $("#profileBtn").title = running ? "Close the game to switch profiles" : "Switch profile";
  $$("#nav a[data-lockable]").forEach(a => {
    a.querySelector(".lock")?.remove();
    if (running) { a.insertAdjacentHTML("beforeend", '<svg class="lock"><use href="#i-lock"/></svg>'); a.title = "Settings here are locked while the game runs"; }
    else a.removeAttribute("title");
  });
}

/* ---------------- install page ---------------- */
let inst = { phase: S.installed ? "done" : "idle", file: null, checks: [], err: null, pct: 0 };
function renderInstall() {
  const box = $("#installState");
  if (inst.phase === "idle" || inst.phase === "error") {
    box.innerHTML = `${inst.err ? `<div class="alert" style="margin-bottom:14px"><svg><use href="#i-alert"/></svg><div><b>${esc(inst.err.t)}</b><span class="muted">${esc(inst.err.m)}</span></div></div>` : ""}
      <label class="drop" id="drop" tabindex="0" data-lock><div class="disc"></div><h3>Drop your .iso here</h3><p class="muted">or click to browse your files. If yours is a .zip or .7z, unpack it first.</p><span class="btn cheese sm" style="pointer-events:none">Browse…</span>
      <input type="file" id="isoIn" hidden></label>`;
    wireDrop($("#drop"), $("#isoIn"), f => verifyIso(f));
  } else if (inst.phase === "check" || inst.phase === "copy") {
    box.innerHTML = `<div class="row" style="justify-content:space-between;margin-bottom:10px"><div style="min-width:0"><b style="font-family:var(--f-display);font-size:17px;font-weight:600;word-break:break-all">${esc(inst.file.name)}</b><div class="faint" style="font-size:13px">${esc(inst.file.size)}</div></div>
      ${inst.phase === "copy" ? '<button class="btn ghost sm" id="cancelCopy">Cancel</button>' : ""}</div>
      <div class="checks">${inst.checks.map(c => `<div class="check ${c.s}"><span class="st">${c.s === "ok" ? "✓" : c.s === "bad" ? "✕" : ""}</span>${esc(c.t)}</div>`).join("")}</div>
      ${inst.phase === "copy" ? `<div style="margin-top:16px"><div class="row" style="justify-content:space-between;margin-bottom:6px;font-weight:700"><span>Copying into the data folder</span><span class="mono" id="cpPct">${inst.pct}%</span></div><div class="bar"><i id="cpBar" style="width:${inst.pct}%"></i></div></div>` : ""}`;
    const c = $("#cancelCopy"); if (c) c.onclick = () => { if (API) { API.discCancel(); return; } clearInterval(inst.timer); inst = { phase: "idle", err: { t: "Copy cancelled", m: "Nothing was changed. Drop the file again when you're ready." } }; renderInstall(); };
  } else {
    box.innerHTML = `<div class="alert ok"><svg><use href="#i-check"/></svg><div><b>Disc image installed</b><span class="muted" style="word-break:break-all">${esc(S.iso.name)} · ${esc(S.iso.size)}<br>NTSC-U / PAL version 2 (KN-052) · default.xbe SHA-256 0d301e48…641ea6</span></div></div>
      <div class="row" style="margin-top:14px"><button class="btn ghost sm" id="replaceIso" data-lock>Replace disc image</button><button class="btn ghost sm" id="reverify2" data-lock>Check again</button><button class="btn danger sm" id="removeIso" data-lock>Remove</button></div>`;
    $("#replaceIso").onclick = () => { inst = { phase: "idle" }; renderInstall(); };
    $("#reverify2").onclick = () => $("#reverifyBtn").click();
    $("#removeIso").onclick = async () => {
      if (await confirmBox({ title: "Remove the disc image?", body: "The copy in the data folder is deleted. Your saves and settings stay. You'll need to add the image again to play.", ok: "Remove" })) {
        if (API) { try { await API.discRemove(); } catch (e) { return apiErr(e); } }
        S.installed = false; S.built = false; save(); inst = { phase: "idle" }; renderAll(); toast("Disc image removed.", "ok");
      }
    };
  }
  $("#codeChip").className = "chip " + (S.built ? "ok" : "warn"); $("#codeChip").textContent = S.built ? "Built for v" + version : "Not built";
  lockUI();
}
let dropUn = null;
function visibleDrop() { return [...document.querySelectorAll(".drop")].find(d => d.offsetParent !== null && d._cb); }
if (API && !dropUn) dropUn = API.onFileDrop((kind, paths) => {
  const d = visibleDrop(); document.querySelectorAll(".drop.over").forEach(x => x.classList.remove("over"));
  if (!d || running) return;
  if (kind === "over") d.classList.add("over");
  if (kind === "drop") { if (paths.length > 1) d._cb(null, "many"); else if (paths[0]) d._cb({ path: paths[0], name: paths[0].split(/[\\/]/).pop() }); }
});
function wireDrop(drop, input, cb) {
  drop._cb = cb;
  if (API) {
    drop.addEventListener("click", async e => { e.preventDefault(); if (running) return toast("Close the game before changing the disc image.", "bad");
      try { const p = await API.pickIso(); if (p) cb({ path: p, name: p.split(/[\\/]/).pop() }); } catch (e) { apiErr(e); } });
    drop.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); drop.click(); } });
    return;
  }
  input.onchange = () => { const f = input.files[0]; input.value = ""; f && cb(f); };
  input.addEventListener("click", e => { if (running) { e.preventDefault(); toast("Close the game before changing the disc image.", "bad"); } });
  drop.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); input.click(); } });
  ["dragenter", "dragover"].forEach(t => drop.addEventListener(t, e => { e.preventDefault(); if (!running) drop.classList.add("over"); }));
  ["dragleave", "drop"].forEach(t => drop.addEventListener(t, e => { e.preventDefault(); drop.classList.remove("over"); }));
  drop.addEventListener("drop", e => { if (running) return; const f = e.dataTransfer.files; if (f.length > 1) return cb(null, "many"); if (f[0]) cb(f[0]); });
}
const fmtSize = b => b >= 1e9 ? (b / 1e9).toFixed(1) + " GB" : b >= 1e6 ? (b / 1e6).toFixed(0) + " MB" : Math.max(1, Math.round(b / 1e3)) + " KB";
function isoReject(f, many) {
  if (many) return { t: "One file at a time", m: "Drop just the .iso of the game." };
  const n = f.name.toLowerCase(), ext = n.includes(".") ? n.slice(n.lastIndexOf(".")) : "";
  if ([".cso", ".cci"].includes(ext)) return { t: "Compressed images aren't supported", m: `${f.name} is a compressed ${ext} image. Convert it to a plain .iso first (for example with extract-xiso), then drop the .iso here.` };
  if ([".zip", ".7z", ".rar"].includes(ext)) return { t: "Unpack the archive first", m: `${f.name} is an archive. Extract the .iso from it, then drop that file here.` };
  if (ext !== ".iso") return { t: "That's not a disc image", m: `${f.name} isn't an .iso file. Only a dump of the original Xbox disc (.iso) is accepted.` };
  return null;
}
const CHECK_TITLES = { not_iso: "That's not a disc image", not_xbox: "That's not an Xbox disc image", other_release: "This is a different release of the game", missing_files: "The dump is incomplete", read_error: "The file couldn't be read" };
async function realVerify(f, onDone, ctx) {
  const steps = ["Reading the Xbox disc header", "Finding default.xbe", "Checking it's the supported release", "Checking the resource and movies folders"];
  const st = { phase: "check", file: { name: f.name, size: "" }, checks: steps.map(t => ({ t, s: "" })), pct: 0 };
  const render = () => { if (ctx === "page") { inst = st; renderInstall(); } else onDone && onDone(null, st); };
  const fail = (err) => { if (ctx === "page") { inst = { phase: "error", err }; renderInstall(); } else onDone && onDone(err); };
  st.checks[0].s = "run"; render();
  const r = await API.discCheck(f.path);
  st.file.size = r.size ? (r.size / 1e9).toFixed(1) + " GB" : "";
  // how far the check got before it stopped
  const reached = { ok: 4, missing_files: 3, other_release: 2, not_xbox: /game program/.test(r.message) ? 1 : 0, not_iso: 0, read_error: 0 }[r.kind] ?? 0;
  for (let i = 0; i < 4; i++) {
    await new Promise(res => setTimeout(res, 160));
    st.checks[i].s = i < reached ? "ok" : i === reached ? "bad" : "";
    if (i + 1 < 4 && i + 1 <= reached && r.kind !== "ok" || r.kind === "ok" && i + 1 < 4) st.checks[i + 1].s = st.checks[i + 1].s || "run";
    render();
    if (i === reached) break;
  }
  if (r.kind !== "ok") { await new Promise(res => setTimeout(res, 500)); return fail({ t: CHECK_TITLES[r.kind] || "The disc image can't be used", m: r.message }); }
  st.phase = "copy"; render();
  try {
    const info = await API.discInstall(f.path, (done, total) => {
      st.pct = Math.floor(done / total * 100);
      const pb = $(ctx === "page" ? "#cpBar" : "#wzBar"), pp = $(ctx === "page" ? "#cpPct" : "#wzPct");
      if (pb) pb.style.width = st.pct + "%"; if (pp) pp.textContent = st.pct + "%";
    });
    S.installed = true; S.iso = { name: info.name, size: (info.size / 1e9).toFixed(1) + " GB" }; save();
    if (ctx === "page") { inst = { phase: "done" }; renderAll(); toast("Disc image installed.", "ok"); if (!S.built) buildCode(); }
    else onDone && onDone(null, { phase: "done" });
  } catch (e) { fail({ t: "The disc image wasn't copied", m: String(e && e.message || e) }); }
}
function verifyIso(f, many, onDone, ctx = "page") {
  const bad = isoReject(f || {}, many);
  if (bad) { if (ctx === "page") { inst = { phase: "error", err: bad }; renderInstall(); } else onDone && onDone(bad); return; }
  if (API) { realVerify(f, onDone, ctx); return; }
  const wrong = /pal.?v?1|beta|demo|jpn|wrong/i.test(f.name);
  const steps = ["Reading the Xbox disc header", "Finding default.xbe", "Checking it's the supported release", "Checking the resource and movies folders"];
  const st = { phase: "check", file: { name: f.name, size: f.size > 1e8 ? fmtSize(f.size) : "7.3 GB (example)" }, checks: steps.map(t => ({ t, s: "" })), pct: 0 };
  const render = () => { if (ctx === "page") { inst = st; renderInstall(); } else onDone && onDone(null, st); };
  let i = 0; st.checks[0].s = "run"; render();
  const tick = () => {
    if (wrong && i === 2) {
      st.checks[2].s = "bad"; render();
      const err = { t: "This is a different release of the game", m: "The image holds default.xbe from another version (PAL version 1). Only the NTSC-U / PAL version 2 release (KN-052) works with this build. Nothing was copied." };
      setTimeout(() => { if (ctx === "page") { inst = { phase: "error", err }; renderInstall(); } else onDone && onDone(err); }, 700); return;
    }
    st.checks[i].s = "ok"; i++;
    if (i < steps.length) { st.checks[i].s = "run"; render(); setTimeout(tick, 650); }
    else { st.phase = "copy"; render(); st.timer = setInterval(() => { st.pct = Math.min(100, st.pct + 3 + Math.floor(Math.random() * 4)); const pb = $(ctx === "page" ? "#cpBar" : "#wzBar"), pp = $(ctx === "page" ? "#cpPct" : "#wzPct"); if (pb) pb.style.width = st.pct + "%"; if (pp) pp.textContent = st.pct + "%";
      if (st.pct >= 100) { clearInterval(st.timer); S.installed = true; S.iso = { name: f.name, size: st.file.size }; save(); if (ctx === "page") { inst = { phase: "done" }; renderAll(); toast("Disc image installed.", "ok"); if (!S.built) buildCode(); } else onDone && onDone(null, { phase: "done" }); } }, 110); }
  };
  setTimeout(tick, 600);
  if (ctx === "page") inst = st;
}

/* ---------------- build game code ---------------- */
function buildProgressHTML() {
  return `<div class="row" style="gap:14px;align-items:flex-start"><div class="spinner" style="margin-top:3px"></div><div style="flex:1;min-width:0"><b style="font-family:var(--f-display);font-weight:600;font-size:17px" id="bdStage">Translating default.xbe</b>
    <div class="faint" style="font-size:13px" id="bdSub">About 4 minutes left</div></div><span class="mono" id="bdPct">0%</span></div><div class="bar" style="margin-top:12px"><i id="bdBar"></i></div>
    <p class="faint" style="font-size:13px;margin-top:10px">This happens once. You can leave the launcher open and do something else.</p>`;
}
function stopBuild(t) { if (t && t.cancel) t.cancel(); else clearInterval(t); }
function showBuildFail(msg) {
  const m = modal(`<h2>Building the game code failed</h2><div class="logbox scroll" style="white-space:pre-wrap">${esc(msg)}</div><div class="acts"><button class="btn ghost" data-logs><svg><use href="#i-folder"/></svg>Open logs folder</button><button class="btn cheese" data-x>Close</button></div>`);
  m.el.querySelector("[data-x]").onclick = () => m.close();
  m.el.querySelector("[data-logs]").onclick = () => API?.openFolder("logs", runner()).catch(apiErr);
}
function runBuild(onDone, onFail) {
  if (API) {
    API.prepare(prof().id, runner(), p => {
      const bar = $("#bdBar"); if (!bar) return;
      const pct = p.stage === "translate" ? 2 : p.stage === "link" ? 99 : Math.max(3, Math.floor(p.permille / 10));
      bar.style.width = pct + "%"; $("#bdPct").textContent = pct + "%";
      $("#bdStage").textContent = p.stage === "translate" ? "Translating default.xbe" : p.stage === "link" ? "Linking the game code" : `Compiling file ${Math.min(p.filesDone + 1, p.filesTotal)} of ${p.filesTotal}`;
      $("#bdSub").textContent = p.minutesLeft < 0 ? "Working out the time left" : p.minutesLeft < 1 ? "Less than a minute left" : `About ${p.minutesLeft} minute${p.minutesLeft > 1 ? "s" : ""} left`;
    }).then(() => { S.built = true; save(); onDone(); })
      .catch(e => { const msg = String(e && e.message || e); if (onFail) onFail(msg === "cancelled" ? null : msg); else if (msg !== "cancelled") showBuildFail(msg); });
    return { cancel: () => API.prepareCancel() };
  }
  let pct = 0; const total = 1234;
  const t = setInterval(() => {
    pct = Math.min(100, pct + 1.4); const bar = $("#bdBar"); if (!bar) { clearInterval(t); return; }
    bar.style.width = pct + "%"; $("#bdPct").textContent = Math.floor(pct) + "%";
    $("#bdStage").textContent = pct < 12 ? "Translating default.xbe" : pct < 94 ? `Compiling file ${Math.floor((pct - 12) / 82 * total)} of ${total}` : "Linking the game code";
    const left = Math.ceil((100 - pct) / 100 * 4); $("#bdSub").textContent = left <= 1 ? "Less than a minute left" : "About " + left + " minutes left";
    if (pct >= 100) { clearInterval(t); S.built = true; save(); onDone(); }
  }, 70);
  return t;
}
function buildCode(thenPlay) {
  if (!S.installed) return toast("Add your disc image first.", "bad");
  const m = modal(`<h2>Building the game code</h2>${buildProgressHTML()}<div class="acts"><button class="btn ghost" data-x>Stop</button></div>`);
  const t = runBuild(() => { m.close(); renderAll(); toast("Game code built. Ready to play!", "ok"); if (thenPlay) startGame(); },
    (msg) => { m.close(); if (msg) showBuildFail(msg); else toast("Stopped. What's done so far is kept; the next build carries on."); });
  m.el.querySelector("[data-x]").onclick = async () => { stopBuild(t); if (!API) { m.close(); toast("Stopped. What's done so far is kept; the next build carries on."); } };
}
$("#rebuildBtn").onclick = $("#rebuildBtn2").onclick = async () => { if (await confirmBox({ title: "Rebuild the game code?", body: "The game's code is compiled again from your disc image. It takes up to a few minutes. Saves and settings aren't touched.", ok: "Rebuild", kind: "cheese" })) { S.built = false; if (API) { try { await API.codeReset(runner()); } catch (e) { return apiErr(e); } } buildCode(); } };

/* ---------------- configure ---------------- */
let cfgTab = "display", listening = null;
function renderCfg() {
  const p = prof(), s = p.settings;
  $("#cfgProfile").textContent = p.name;
  $("#cfgTabs").innerHTML = TABS.map(t => `<button class="tab ${t.id === cfgTab ? "on" : ""}" role="tab" aria-selected="${t.id === cfgTab}" data-t="${t.id}">${esc(t.name)}</button>`).join("");
  $$("#cfgTabs .tab").forEach(b => b.onclick = () => { cfgTab = b.dataset.t; renderCfg(); });
  const tab = TABS.find(t => t.id === cfgTab);
  if (cfgTab === "keys") {
    const used = {}; KEY_TARGETS.forEach(([k]) => s.keys[k].forEach(x => (used[x] = used[x] || []).push(k)));
    $("#cfgBody").innerHTML = `<p class="muted" style="margin:6px 0 14px">Click a key to change it, then press the new key or mouse button. Esc cancels, Delete clears.</p>
      <div class="keys">${KEY_TARGETS.map(([k, label]) => {
        const conflict = s.keys[k].some(x => used[x].length > 1);
        return `<div class="keyrow"><b>${esc(label)}</b><button class="chip-key ${conflict ? "conflict" : ""} ${listening === k ? "listening" : ""}" data-k="${k}" aria-label="Change ${esc(label)}" ${conflict ? 'title="This key is also used for another action"' : ""}>
          ${listening === k ? '<span class="kbd">Press a key…</span>' : (s.keys[k].length ? s.keys[k].map(x => `<span class="kbd">${esc(x)}</span>`).join("") : '<span class="kbd" style="opacity:.6">Not set</span>')}</button></div>`; }).join("")}</div>
      <div class="fixed-keys"><span>Fixed keys:</span><span><span class="kbd">Alt+Enter</span> windowed / fullscreen</span><span><span class="kbd">F3</span> bug-report screenshot</span><span><span class="kbd">F5</span> free camera</span><span><span class="kbd">F6</span> hide HUD</span></div>`;
    $$("#cfgBody .chip-key").forEach(b => b.onclick = () => { if (running) return; listening = listening === b.dataset.k ? null : b.dataset.k; renderCfg(); });
  } else {
    $("#cfgBody").innerHTML = `<div class="setlist">${tab.rows.map(r => {
      const v = s[r.k]; let ctl = "";
      if (r.t === "sel") ctl = `<select id="c-${r.k}" data-k="${r.k}">${r.o.map(([ov, ol]) => `<option value="${ov}" ${String(v) === ov ? "selected" : ""}>${esc(ol)}</option>`).join("")}</select>`;
      if (r.t === "sw") ctl = `<label class="switch" title="${esc(r.l)}"><input type="checkbox" id="c-${r.k}" data-k="${r.k}" ${v ? "checked" : ""}><i></i></label>`;
      if (r.t === "rng") ctl = `<input type="range" id="c-${r.k}" data-k="${r.k}" min="${r.min}" max="${r.max}" step="${r.step}" value="${v}" aria-label="${esc(r.l)}"><span class="rv" id="v-${r.k}">${v}${r.u}</span>`;
      if (r.t === "txt") ctl = `<input type="text" id="c-${r.k}" data-k="${r.k}" value="${esc(v)}" placeholder="${esc(r.ph || "")}" maxlength="64">`;
      return `<div class="set"><div class="lab"><b>${esc(r.l)}</b>${r.h ? `<span>${esc(r.h)}</span>` : ""}</div><div class="ctl">${ctl}</div></div>`;
    }).join("")}</div>`;
    $$("#cfgBody [data-k]").forEach(el => {
      const r = tab.rows.find(x => x.k === el.dataset.k);
      el.addEventListener(r.t === "rng" || r.t === "txt" ? "input" : "change", () => {
        s[r.k] = r.t === "sw" ? el.checked : r.t === "rng" ? +el.value : el.value;
        API?.setSetting(prof().id, r.k, s[r.k]).catch(apiErr);
        if (r.t === "rng") $("#v-" + r.k).textContent = el.value + r.u;
        save();
      });
      if (r.t !== "txt" && r.t !== "rng") el.addEventListener("change", () => toast(r.l + " saved.", "ok"));
    });
  }
  lockUI();
}
const keyName = e => {
  if (e.type === "mousedown") return ["MouseLeft", "MouseMiddle", "MouseRight", "Mouse4", "Mouse5"][e.button];
  const k = e.key;
  if (/^[a-z0-9]$/i.test(k)) return k.toUpperCase();
  if (k === " ") return "Space";
  const map = { ArrowUp: "Up", ArrowDown: "Down", ArrowLeft: "Left", ArrowRight: "Right", Control: "Ctrl", Shift: "Shift", Alt: "Alt", Enter: "Enter", Tab: "Tab", Backspace: "Backspace" };
  if (map[k]) return map[k];
  if (/^F([1-9]|1[0-2])$/.test(k)) return k;
  return null;
};
function bindKey(e) {
  if (!listening) return false;
  e.preventDefault(); e.stopPropagation();
  const s = prof().settings;
  if (e.type === "keydown" && e.key === "Escape") { listening = null; renderCfg(); return true; }
  if (e.type === "keydown" && e.key === "Delete") { s.keys[listening] = []; API?.setKeys(prof().id, listening, []).catch(apiErr); listening = null; save(); renderCfg(); return true; }
  const n = keyName(e);
  if (!n) { toast("That key can't be used. Try a letter, number, arrow, F-key or mouse button.", "bad"); return true; }
  if (RESERVED[n]) { toast(RESERVED[n] + ", so it can't be bound.", "bad"); return true; }
  const other = KEY_TARGETS.find(([k]) => k !== listening && s.keys[k].includes(n));
  s.keys[listening] = [n]; API?.setKeys(prof().id, listening, [n]).catch(apiErr); const lbl = KEY_TARGETS.find(([k]) => k === listening)[1]; listening = null; save(); renderCfg();
  toast(other ? `${lbl}: ${n}. It's also bound to ${other[1]}.` : `${lbl}: ${n}`, other ? "bad" : "ok");
  return true;
}
document.addEventListener("contextmenu", e => { if (listening) e.preventDefault(); });
document.addEventListener("mousedown", e => { if (listening && e.target.closest(".chip-key")?.dataset.k !== listening && e.target.closest("#cfgBody")) bindKey(e); }, true);
$("#resetTab").onclick = async () => {
  const t = TABS.find(x => x.id === cfgTab);
  if (!await confirmBox({ title: `Reset ${t.name}?`, body: `Every setting on the ${t.name} tab goes back to its default for the ${prof().name} profile.`, ok: "Reset", kind: "cheese" })) return;
  const d = defaults(), s = prof().settings;
  if (cfgTab === "keys") s.keys = d.keys; else t.rows.forEach(r => s[r.k] = d[r.k]);
  API?.reset(prof().id, cfgTab === "keys" ? ["keys"] : t.rows.map(r => r.k)).catch(apiErr);
  save(); renderCfg(); toast(t.name + " reset to defaults.", "ok");
};

/* ---------------- profiles ---------------- */
function renderProfiles() {
  $("#profileGrid").innerHTML = S.profiles.map(x => `<div class="pcard ${x.id === S.active ? "active" : ""}">
    <div class="top"><span class="avatar">${esc(initial(x.name))}</span><div style="min-width:0"><div class="nm" title="${esc(x.name)}">${esc(x.name)}</div><div class="meta">${x.id === S.active ? "In use · " : ""}${fmtMin(x.minutes)} played</div></div></div>
    <div class="meta">Last played: ${esc(fmtAgo(x.last))}</div>
    <div class="acts">${x.id === S.active ? "" : `<button class="btn cheese sm" data-a="use" data-id="${esc(x.id)}" data-lock>Use</button>`}
      <button class="btn ghost sm" data-a="ren" data-id="${esc(x.id)}" data-lock>Rename</button><button class="btn ghost sm" data-a="dup" data-id="${esc(x.id)}" data-lock>Duplicate</button>
      <button class="btn ghost sm" data-a="del" data-id="${esc(x.id)}" data-lock ${S.profiles.length < 2 ? 'disabled title="There must always be at least one profile"' : ""}>Remove</button></div></div>`).join("");
  $$("#profileGrid [data-a]").forEach(b => b.onclick = async () => {
    const x = S.profiles.find(q => q.id === b.dataset.id);
    if (b.dataset.a === "use") switchProfile(x.id);
    if (b.dataset.a === "ren") { const n = await askName({ title: "Rename profile", value: x.name }); if (n && n !== x.name) { const old = x.name;
      if (API) { try { await API.rename(x.id, n); await reloadProfiles(); } catch (e) { return apiErr(e); } } else { x.name = n; save(); renderAll(); }
      toast(`${old} is now ${n}.`, "ok"); } }
    if (b.dataset.a === "dup") { const n = await askName({ title: "Duplicate profile", value: x.name + " copy", ok: "Duplicate" }); if (n) {
      if (API) { try { await API.duplicate(x.id, n); await reloadProfiles(); } catch (e) { return apiErr(e); } }
      else { const c = JSON.parse(JSON.stringify(x)); c.id = Math.random().toString(36).slice(2, 9); c.name = n; c.created = Date.now(); S.profiles.push(c); save(); renderAll(); }
      toast(`${n} created with ${x.name}'s saves and settings.`, "ok"); } }
    if (b.dataset.a === "del") {
      if (S.profiles.length < 2) return;
      if (await confirmBox({ title: `Remove ${x.name}?`, body: `Its saves, settings and backups are deleted for good. Back up its saves first if you might want them again.`, ok: "Remove profile" })) {
        if (API) { try { await API.remove(x.id); await reloadProfiles(); } catch (e) { return apiErr(e); } }
        else { S.profiles = S.profiles.filter(q => q.id !== x.id); if (S.active === x.id) S.active = S.profiles[0].id; save(); renderAll(); }
        toast(x.name + " removed.", "ok");
      }
    }
  });
  renderBackups();
  if (API) loadBackups();
  lockUI();
}
/* the profile's backups: the game makes one at every start (keeping 10), the launcher one before every restore */
async function loadBackups() {
  const p = prof();
  try {
    p.backups = (await API.backups(p.id)).map(b => ({ id: b.name, name: b.note || "Game start", when: b.when, size: fmtSize(b.size) + " · " + b.saves + " save" + (b.saves === 1 ? "" : "s"), auto: !b.note }));
  } catch (e) { return apiErr(e); }
  if (prof() === p) renderBackups();
}
const zipName = (p, when) => `${p.name.replace(/[^\w -]+/g, "").trim() || "saves"} saves ${new Date(when).toLocaleDateString("en-CA")}.zip`;
async function exportSaves(b) {
  const p = prof();
  if (!API) return toast(`Saved ${zipName(p, Date.now())}`, "ok");
  const dest = await API.pickSaveZip(zipName(p, b ? b.when : Date.now())); if (!dest) return;
  try { await API.backupExport(p.id, b ? b.id : null, dest); toast("Saved " + dest.split(/[\\/]/).pop() + ".", "ok"); } catch (e) { apiErr(e); }
}
function renderBackups() {
  const p = prof();
  $("#bkProfile").textContent = p.name;
  $("#backupList").innerHTML = p.backups.length ? p.backups.map((b, i) => `<div class="backup"><div style="min-width:0"><b>${esc(b.name)}</b> <span class="faint" style="font-size:13px">· ${esc(fmtAgo(b.when))} · ${esc(b.size)}</span>${b.auto ? ' <span class="chip" style="font-size:11px;padding:2px 8px">automatic</span>' : ""}</div>
    <button class="btn ghost sm" data-rs="${i}" data-lock>Restore</button><button class="btn ghost sm" data-ex="${i}" data-lock title="Save this backup as a .zip">Export</button></div>`).join("")
    : '<p class="muted">No backups yet.</p>';
  $$("#backupList [data-rs]").forEach(b => b.onclick = () => { const x = p.backups[+b.dataset.rs]; restore(x.name + " (" + fmtAgo(x.when) + ")", () => API.backupRestore(p.id, x.id)); });
  $$("#backupList [data-ex]").forEach(b => b.onclick = () => exportSaves(p.backups[+b.dataset.ex]));
  lockUI();
}
/* saves from the game as it was before the launcher: copied into the active profile, never moved */
async function importOld(after) {
  if (!API || !S.oldSaves) return;
  try { const n = await API.oldSavesImport(prof().id); S.oldSavesDone = true; save(); toast(`${n} save${n > 1 ? "s" : ""} brought into ${prof().name}.`, "ok"); after && after(); }
  catch (e) { apiErr(e); }
}
/* settings, HD texture packs and the HD menu video from the folder the earlier version ran from */
async function bringIn(after) {
  if (!API) return;
  const p = await API.pickFolder(); if (!p) return;
  try {
    const b = await API.bringIn(p, prof().id);
    const parts = [b.settings && "your settings", b.packs.length && `${b.packs.length > 1 ? "texture packs" : "the texture pack"} ${b.packs.join(", ")}`, b.movie && "the HD menu video"].filter(Boolean);
    if (!parts.length) return toast("Nothing new to bring in from that folder.", "bad");
    await reloadProfiles(); toast("Brought in " + parts.join(", ").replace(/, ([^,]*)$/, " and $1") + ".", "ok"); after && after();
  } catch (e) { apiErr(e); }
}
async function restore(what, doIt) {
  const p = prof();
  if (running) return toast("Close the game first: it's using the saves.", "bad");
  if (!await confirmBox({ title: "Restore these saves?", html: `<b>${esc(what)}</b> replaces the current saves of <b>${esc(p.name)}</b>. Your current saves are backed up first, so you can undo this from the list.`, ok: "Restore", kind: "cheese" })) return;
  if (API) {
    try { await doIt(); } catch (e) { return apiErr(e); }
    await loadBackups(); return toast("Saves restored. The previous saves are in the list as \"Before restore\".", "ok");
  }
  p.backups.unshift({ name: "Before restore", when: Date.now(), size: "214 KB", auto: false }); save(); renderProfiles(); toast("Saves restored. The previous saves are in the list as \"Before restore\".", "ok");
}
$("#addProfile").onclick = async () => { const n = await askName({ title: "New profile", ok: "Create" }); if (n) {
  if (API) { try { await API.create(n); await reloadProfiles(); } catch (e) { return apiErr(e); } }
  else { const x = newProfile(n); S.profiles.push(x); save(); renderAll(); }
  toast(n + " created. It starts with no saves and default settings.", "ok"); } };
$("#exportBtn").onclick = () => API ? exportSaves(null) : (() => { const p = prof(); const d = new Date().toISOString().slice(0, 10); p.backups.unshift({ name: "Manual backup", when: Date.now(), size: "214 KB", auto: false }); save(); renderProfiles(); toast(`Saved ${p.name}-${d}.zip`, "ok"); })();
$("#importBtn").onclick = async () => {
  if (!API) return $("#importFile").click();
  const f = await API.pickZip(); if (!f) return;
  restore(f.split(/[\\/]/).pop(), async () => { const n = await API.backupImport(prof().id, f); if (!n) toast("That backup holds no saves.", "bad"); });
};
if (S.oldSaves) {
  const ob = document.createElement("button"); ob.className = "btn ghost"; ob.id = "importOldBtn"; ob.setAttribute("data-lock", "");
  ob.innerHTML = '<svg><use href="#i-download"/></svg>Saves from the earlier version';
  ob.title = `${S.oldSaves.saves} save(s) in ${S.oldSaves.path}`;
  ob.onclick = async () => { if (await confirmBox({ title: "Bring in your earlier saves?", html: `The ${S.oldSaves.saves} save(s) from <span class="mono">${esc(S.oldSaves.path)}</span> are copied into <b>${esc(prof().name)}</b>. If this profile already has saves, they're backed up first. The originals stay where they are.`, ok: "Bring them in", kind: "cheese" })) importOld(); };
  $("#importBtn").after(ob);
}
if (API) {
  const bb = document.createElement("button"); bb.className = "btn ghost"; bb.id = "bringInBtn"; bb.setAttribute("data-lock", "");
  bb.innerHTML = '<svg><use href="#i-folder"/></svg>Settings and HD textures from an earlier version…';
  bb.title = "Pick the folder the earlier version ran from: its settings.toml, texture packs and HD menu video are brought in";
  bb.onclick = () => bringIn();
  ($("#importOldBtn") || $("#importBtn")).after(bb);
}
$("#importFile").onchange = e => {
  const f = e.target.files[0]; e.target.value = ""; if (!f) return;
  if (!/\.zip$/i.test(f.name)) return toast(`${f.name} isn't a save backup. Pick a .zip made by "Back up saves".`, "bad");
  if (f.size > 50e6) return toast(`${f.name} is too big to be a save backup (over 50 MB).`, "bad");
  restore(f.name);
};

/* links to the project's pages open in the browser, not inside the launcher */
document.addEventListener("click", e => {
  const a = e.target.closest && e.target.closest("a[href^='https://']"); if (!a || !API) return;
  e.preventDefault(); API.openUrl(a.href).catch(apiErr);
});

/* ---------------- launcher settings bits ---------------- */
$("#upSw").onchange = e => { S.checkAtStart = e.target.checked; save(); };
$("#chanSel").onchange = e => { S.channel = e.target.value; save(); toast(S.channel === "unstable" ? "You'll get test builds. They may have bugs." : "Back on stable releases.", "ok"); };
$("#runSel").onchange = e => { S.runMode = e.target.value; $("#protonRow").hidden = S.runMode !== "proton"; save(); renderDash(); refreshRuntime(); toast("The game will run " + (runner() ? "through " + protonName() + "." : "natively."), "ok"); };
$("#protonSel").onchange = e => { S.proton = e.target.value; save(); renderDash(); refreshRuntime(); toast("The game will run through " + protonName() + ".", "ok"); };
const OPEN_KIND = { "data folder": "data", "saves folder": "saves", "logs folder": "logs", "texture packs folder": "textures", "shader cache folder": "shaders", "captures folder": "captures" };
$$("[data-open]").forEach(b => b.onclick = () => API && OPEN_KIND[b.dataset.open] ? API.openFolder(OPEN_KIND[b.dataset.open], runner(), prof().id).catch(apiErr) : toast("In the app this opens the " + b.dataset.open + "."));
$("#moveData").onclick = async () => {
  if (!API) return toast("In the app this asks for a new folder and moves everything there.");
  const p = await API.pickFolder(); if (!p) return;
  if (!await confirmBox({ title: "Move the game files?", html: `Profiles, saves, the disc image and the game code move to <b>${esc(p)}</b>. This can take a minute if the folder is on another drive.`, ok: "Move", kind: "cheese" })) return;
  try { S.dataDir = await API.setDataDir(p, true); save(); $("#dataPath").textContent = S.dataDir; await reloadProfiles(); toast("Moved to " + S.dataDir, "ok"); } catch (e) { apiErr(e); }
};
if (S.dataDir) $("#dataPath").textContent = S.dataDir;
$("#clearShaders").onclick = async () => { if (await confirmBox({ title: "Clear the shader cache?", body: "The next start builds shaders again, which may stutter for the first minutes. Nothing else changes.", ok: "Clear", kind: "cheese" })) toast("Shader cache cleared.", "ok"); };
$("#reverifyBtn").onclick = () => { if (!S.installed) return toast("There's no disc image to check yet.", "bad"); toast("Checking the disc image…"); setTimeout(() => toast("Disc image OK: the supported release.", "ok"), 1200); };
$("#shortcutBtn").onclick = () => toast("Desktop shortcut created.", "ok");
$("#wizardBtn").onclick = () => openWizard();
$("#resetLauncher").onclick = async () => { if (await confirmBox({ title: "Reset the launcher?", body: "Theme, update and window settings go back to defaults. Profiles, saves, game settings and the disc image are not touched.", ok: "Reset launcher" })) { S.theme = "system"; S.reduce = false; S.channel = "stable"; S.checkAtStart = true; S.collapsed = false; save(); renderAll(); toast("Launcher settings reset.", "ok"); } };

/* ---------------- updater ---------------- */
/* Looks at the project's GitHub releases (tags v1.2, v1.2.3, optionally with H1). Stable takes full releases only,
   Unstable pre-releases too. A newer one opens its download page; installing it for the player comes later. */
const RELEASES = "https://api.github.com/repos/SSH-Kitty/CurseOfTheWere-Rabbit-Recomp/releases?per_page=30";
let upState = "idle", upInfo = null;
const verKey = v => { const m = /^v?(\d+)\.(\d+)(?:\.(\d+))?(?:H(\d+))?$/i.exec(String(v).trim()); return m ? m.slice(1).map(n => +(n || 0)) : null; };
const newer = (a, b) => { for (let i = 0; i < 4; i++) if (a[i] !== b[i]) return a[i] > b[i]; return false; };
function renderUpdate() {
  const pop = $("#updatePop");
  const head = `<div class="row" style="justify-content:space-between"><h3>Updates</h3><span class="chip ${S.channel === "unstable" ? "warn" : "info"}">${S.channel === "unstable" ? "Unstable" : "Stable"}</span></div>`;
  if (upState === "checking") pop.innerHTML = head + `<div class="row"><div class="spinner"></div><span>Checking GitHub for a new version…</span></div>`;
  else if (upState === "available") {
    const notes = (upInfo.notes || "").split("\n").map(l => l.trim()).filter(l => /^[-*] /.test(l)).slice(0, 8)
      .map(l => `<li>${esc(l.slice(2).replace(/\*\*|`/g, "").replace(/ — .*/, ""))}</li>`).join("");
    pop.innerHTML = head + `<p>Version <b>${esc(upInfo.tag)}</b> is out${upInfo.pre ? " (test build)" : ""}. You have v${version}.</p>
    ${notes ? `<div class="notes scroll"><ul>${notes}</ul></div>` : ""}
    <div class="row" style="justify-content:flex-end"><button class="btn ghost sm" data-later>Later</button><button class="btn cheese sm" data-dl><svg><use href="#i-download"/></svg>Open the download page</button></div>
    <p class="faint" style="font-size:12.5px">Download the new version there and replace this one. Your profiles, saves and settings stay.</p>`;
  }
  else if (upState === "current") pop.innerHTML = head + `<div class="alert ok"><svg><use href="#i-check"/></svg><div><b>You're up to date</b><span class="muted">v${version} is the newest ${esc(S.channel)} version.</span></div></div>`;
  else if (upState === "offline") pop.innerHTML = head + `<div class="alert"><svg><use href="#i-alert"/></svg><div><b>Couldn't reach GitHub</b><span class="muted">Check your internet connection, then try again.</span></div></div><button class="btn ghost sm" data-retry style="align-self:flex-end">Try again</button>`;
  const q = s => pop.querySelector(s);
  q("[data-later]") && (q("[data-later]").onclick = () => pop.hidden = true);
  q("[data-retry]") && (q("[data-retry]").onclick = () => checkUpdate());
  q("[data-dl]") && (q("[data-dl]").onclick = () => { API ? API.openUrl(upInfo.url).catch(apiErr) : toast("In the app this opens " + upInfo.url); pop.hidden = true; });
}
async function checkUpdate(quiet) {
  if (!quiet) { upState = "checking"; renderUpdate(); }
  try {
    // a stalled connection ends as "offline" instead of leaving the check spinning
    const r = await fetch(RELEASES, { headers: { Accept: "application/vnd.github+json" }, signal: AbortSignal.timeout(15000) });
    if (!r.ok) throw new Error("GitHub answered " + r.status);
    const mine = verKey(version);
    let best = null;
    for (const x of await r.json()) {
      const k = verKey(x.tag_name);
      if (!k || x.draft || (x.prerelease && S.channel !== "unstable")) continue;
      if (newer(k, mine) && (!best || newer(k, best.k))) best = { k, tag: x.tag_name, url: x.html_url, notes: x.body || "", pre: x.prerelease };
    }
    upInfo = best; upState = best ? "available" : "current";
  } catch (e) { upState = "offline"; dlog("update check failed: " + e, "w"); }
  $("#upDot").hidden = upState !== "available";
  if (!quiet || !$("#updatePop").hidden) renderUpdate();
}
$("#versionBtn").onclick = e => { e.stopPropagation(); const pop = $("#updatePop"); if (!pop.hidden) { pop.hidden = true; return; } pop.hidden = false; checkUpdate(); };

/* ---------------- wizard ---------------- */
const WZ = ["Welcome", "Legal", "Data folder", "Disc image", "Display", "Controls", "Run mode", "Build", "Done"];
function openWizard() {
  let step = 0, agreed = false, discOk = S.installed, disc = null, built = false, buildT = 0, buildErr = null;
  const w = { display: prof().settings.display_mode, res: prof().settings.resolution, renderer: prof().settings.renderer, input: "kbm", run: S.runMode, proton: S.proton, path: S.dataDir || "~/.local/share/cotwr-recompiled", free: "" };
  if (API) API.folderInfo(w.path).then(fi => { w.free = fi.freeText + " free on this drive"; const el = o.querySelector("#wzFree"); if (el) el.textContent = w.free; }).catch(() => {});
  const o = document.createElement("div"); o.className = "overlay"; o.style.zIndex = 85;
  o.innerHTML = `<div class="wizard" role="dialog" aria-modal="true" aria-label="Setup"><div class="wiz-top"><span class="faint" style="font-weight:800;letter-spacing:1px;text-transform:uppercase;font-size:12px" id="wzLbl"></span><div class="steps" id="wzSteps"></div></div><div class="wiz-body scroll" id="wzBody"></div><div class="wiz-foot"><button class="btn ghost" id="wzBack">Back</button><span class="faint" style="font-size:13px" id="wzHint"></span><span class="row" style="gap:8px"><button class="btn ghost sm" id="wzDevSkip" hidden title="Developer mode: fills in a sample disc image and finishes setup">Skip setup</button><button class="btn cheese" id="wzNext">Next</button></span></div></div>`;
  document.body.append(o);
  // setup is mandatory: no close button, Esc does nothing; only finishing it (or the prototype bar) ends it
  const close = () => { stopBuild(buildT); o.remove(); $("#pxSkip").hidden = true; S.firstRun = false; save(); renderAll(); };
  $("#pxSkip").hidden = false;
  const skip = () => { if (!S.iso.name) S.iso = { name: "Wallace & Gromit - The Curse of the Were-Rabbit (USA).iso", size: "7.3 GB" }; S.installed = S.built = true; typeof dlog === "function" && dlog("setup skipped (developer)", "w"); close(); };
  $("#pxSkip").onclick = skip;
  $("#wzDevSkip", o).hidden = !S.dev; $("#wzDevSkip", o).onclick = skip;
  const canNext = () => step === 1 ? agreed : step === 3 ? discOk : step === 7 ? built : true;
  const draw = () => {
    $("#wzSteps", o).innerHTML = WZ.map((_, i) => `<i class="${i < step ? "done" : i === step ? "cur" : ""}"></i>`).join("");
    $("#wzLbl", o).textContent = `Step ${step + 1} of ${WZ.length} · ${WZ[step]}`;
    const b = $("#wzBody", o); b.style.animation = "none"; b.offsetHeight; b.style.animation = "";
    const ch = (k, v, t, s) => `<button class="choice ${w[k] === v ? "on" : ""}" data-ck="${k}" data-cv="${v}"><b>${t}</b><span>${s}</span></button>`;
    if (step === 0) b.innerHTML = `<div class="row" style="gap:24px;flex-wrap:nowrap"><svg viewBox="0 0 200 206" style="width:130px;flex:none;filter:drop-shadow(0 8px 10px rgba(0,0,0,.35))" aria-hidden="true"><use href="#bunny"/></svg>
      <div><h1>Welcome to Curse of the Were-Rabbit Recompiled</h1><p class="muted" style="margin-top:10px;max-width:56ch">The original Xbox game, rebuilt to run natively on your PC, with modern resolutions, widescreen, keyboard and mouse, and HD texture packs.</p>
      <p class="muted" style="margin-top:8px;max-width:56ch">Setup takes about five minutes. You'll add your own disc image, choose your display and controls, and the game is then built for your PC.</p></div></div>
      <div class="ready"><span class="avatar">${esc(initial(prof().name))}</span><div style="min-width:0"><div class="row" style="gap:10px"><span class="nm">${esc(prof().name)}</span><span class="chip info">Your profile</span></div>
      <p>Your saves and settings are kept here. You can add more profiles at any time from the Profiles page.</p></div></div>`
      + (S.oldSaves ? `<div class="alert ok" id="wzOld"><svg><use href="#i-download"/></svg><div style="flex:1"><b>Saves from the earlier version found</b><span class="muted">${S.oldSaves.saves} save${S.oldSaves.saves > 1 ? "s" : ""} in <span class="mono">${esc(S.oldSaves.path)}</span>. Bring them into ${esc(prof().name)} so you carry on where you left off. The originals stay where they are.</span>
        <div class="row" style="margin-top:10px"><button class="btn cheese sm" id="wzImport">${S.oldSavesDone ? "Imported" : "Bring my saves"}</button><button class="btn ghost sm" id="wzBring" title="Pick the folder the earlier version ran from">Settings and HD textures…</button></div></div></div>` : "");
    const br = b.querySelector("#wzBring"); if (br) br.onclick = () => bringIn();
    const imp = b.querySelector("#wzImport"); if (imp) { imp.disabled = !!S.oldSavesDone; imp.onclick = () => importOld(() => draw()); }
    if (step === 1) b.innerHTML = `<h2>Your copy of the game</h2><p class="muted">This project contains no game code and no game files. To play, you need a dump of the original Xbox disc that you own. The launcher never downloads the game.</p>
      <label class="checkline"><input type="checkbox" id="wzAgree" ${agreed ? "checked" : ""}><span>I own the original Xbox game <i>Wallace &amp; Gromit: The Curse of the Were-Rabbit</i> and will use my own dump of it.</span></label>
      <p class="faint" style="font-size:13px">This is an unofficial fan project, not affiliated with Aardman Animations, DreamWorks Animation, Frontier Developments or Konami. Licensed under the GPL-3.0.</p>`;
    if (step === 2) b.innerHTML = `<h2>Where should the game's files go?</h2><p class="muted">Your disc image, the built game code, shader cache, saves and backups are kept here. It needs about 10 GB.</p>
      <div class="card" style="padding:16px;background:rgba(0,0,0,.18)"><div class="row" style="justify-content:space-between"><div style="min-width:0"><span class="mono" id="wzPath" style="word-break:break-all">${esc(w.path)}</span><div class="faint" style="font-size:13px;margin-top:4px" id="wzFree">${esc(w.free || (API ? "" : "182 GB free on this drive"))}</div></div><button class="btn ghost sm" id="wzChange">Change…</button></div></div>`;
    if (step === 3) {
      if (discOk) b.innerHTML = `<h2>Disc image</h2><div class="alert ok"><svg><use href="#i-check"/></svg><div><b>Disc image added</b><span class="muted" style="word-break:break-all">${esc(S.iso.name)} · NTSC-U / PAL version 2 (KN-052)</span></div></div><button class="btn ghost sm" id="wzReplace" style="align-self:flex-start">Use a different image</button>`;
      else if (disc && disc.phase) b.innerHTML = `<h2>Disc image</h2><b style="word-break:break-all">${esc(disc.file.name)}</b><div class="checks">${disc.checks.map(c => `<div class="check ${c.s}"><span class="st">${c.s === "ok" ? "✓" : c.s === "bad" ? "✕" : ""}</span>${esc(c.t)}</div>`).join("")}</div>
        ${disc.phase === "copy" ? `<div><div class="row" style="justify-content:space-between;margin-bottom:6px;font-weight:700"><span>Copying into the data folder</span><span class="mono" id="wzPct">${disc.pct}%</span></div><div class="bar"><i id="wzBar" style="width:${disc.pct}%"></i></div></div>` : ""}`;
      else b.innerHTML = `<h2>Add your disc image</h2>${disc && disc.err ? `<div class="alert"><svg><use href="#i-alert"/></svg><div><b>${esc(disc.err.t)}</b><span class="muted">${esc(disc.err.m)}</span></div></div>` : ""}
        <label class="drop" id="wzDrop" tabindex="0"><div class="disc"></div><h3>Drop your .iso here</h3><p class="muted">A plain XISO or a full Redump dump of the NTSC-U / PAL version 2 disc. If yours is a .zip or .7z, unpack it first.</p><span class="btn cheese sm" style="pointer-events:none">Browse…</span><input type="file" id="wzIso" hidden></label>`;
    }
    if (step === 4) b.innerHTML = `<h2>Display</h2><p class="muted">You can change all of this later in Configure or in the game's own Options.</p>
      <div class="choice-grid">${ch("display", "borderless", "Borderless", "Fills the screen, quick to switch away")}${ch("display", "fullscreen", "Fullscreen", "Exclusive, can be a little faster")}${ch("display", "windowed", "Windowed", "A movable window")}</div>
      <div class="set" style="border:0;padding:6px 0"><div class="lab"><b>Resolution</b></div><div class="ctl"><select id="wzRes"><option value="0x0">Desktop (2560 x 1440)</option><option value="1920x1080">1920 x 1080</option><option value="1280x720">1280 x 720</option></select></div></div>
      <div class="set" style="border:0;padding:6px 0"><div class="lab"><b>Renderer</b><span>Vulkan is recommended</span></div><div class="ctl"><select id="wzRen"><option value="vulkan">Vulkan</option><option value="d3d12">Direct3D 12 (Windows / Proton)</option><option value="d3d11">Direct3D 11 (Windows / Proton)</option></select></div></div>`;
    if (step === 5) b.innerHTML = `<h2>How will you play?</h2><div class="choice-grid">${ch("input", "kbm", "Keyboard and mouse", "WASD to move, mouse for the camera. Keys can be changed later.")}${ch("input", "pad", "Controller", "Xbox, PlayStation or Switch controllers, plugged in or wireless.")}</div>
      <p class="faint" style="font-size:13px">Both always work; this only sets mouse look and the button hints shown first.</p>`;
    if (step === 6) {
      b.innerHTML = `<h2>Run the game with</h2><p class="muted">You can change this later in Launcher settings.</p><div class="choice-grid">${ch("run", "native", "Native Linux", "Fastest and simplest. Vulkan renderer.")}${ch("run", "proton", "Proton", "Runs the Windows version. Allows Direct3D and HDR with GE-Proton.")}</div>
      ${w.run !== "proton" ? "" : protons.length ? `<div class="set" style="border:0;padding:6px 0"><div class="lab"><b>Proton version</b><span>Found ${protons.length} installed</span></div><div class="ctl"><select id="wzProton">${protonOptions(w.proton)}</select></div></div>`
        : `<div class="alert"><svg><use href="#i-alert"/></svg><div><b>No Proton found</b><span class="muted">Install GE-Proton with Steam or ProtonUp-Qt, then start the launcher again. The game runs natively until then.</span></div></div>`}`;
      const ps = b.querySelector("#wzProton"); if (ps) ps.onchange = () => w.proton = ps.value;
    }
    if (step === 7) {
      b.innerHTML = `<h2>Building the game code</h2><p class="muted">The game's code is compiled from your disc for your PC. This only happens once.</p>` + (built ? `<div class="alert ok"><svg><use href="#i-check"/></svg><div><b>Done</b><span class="muted">The game code is built.</span></div></div>` : buildProgressHTML());
      if (buildErr) {
        b.insertAdjacentHTML("beforeend", `<div class="alert"><svg><use href="#i-alert"/></svg><div style="min-width:0"><b>Building the game code failed</b><span class="muted" style="white-space:pre-wrap;word-break:break-word">${esc(buildErr)}</span>
          <div class="row" style="margin-top:10px"><button class="btn cheese sm" id="wzRetry">Try again</button></div></div></div>`);
        b.querySelector("#wzRetry").onclick = () => { buildErr = null; draw(); };
        const bp = b.querySelector(".row .spinner"); if (bp) bp.closest(".row").parentElement && (b.querySelectorAll(".bar, #bdStage, #bdSub, #bdPct").forEach(x => x.closest(".row, .bar") && (x.closest(".row, .bar").style.display = "none")));
      }
      else if (!built && !buildT) buildT = runBuild(() => { built = true; buildT = 0; draw(); }, (msg) => { buildT = 0; buildErr = msg || "Stopped. Press Try again to carry on; what was done is kept."; draw(); });
    }
    if (step === 8) b.innerHTML = `<div style="text-align:center;display:flex;flex-direction:column;align-items:center;gap:14px;padding-top:10px"><svg viewBox="0 0 200 206" style="width:120px;animation:bob 3s ease-in-out infinite" aria-hidden="true"><use href="#bunny"/></svg><h1>Setup complete</h1><p class="muted" style="max-width:46ch">Everything's ready. Press Play to start, or look around the launcher first.</p></div>`;
    $("#wzBack", o).style.visibility = step === 0 || step === 8 || (step === 7 && buildT) ? "hidden" : "visible";
    $("#wzNext", o).textContent = step === 8 ? "Play" : step === 7 && !built ? "Building…" : "Next";
    $("#wzNext", o).className = "btn " + (step === 8 ? "carrot" : "cheese");
    $("#wzNext", o).disabled = !canNext();
    $("#wzHint", o).textContent = step === 1 && !agreed ? "Tick the box to continue" : step === 3 && !discOk ? "Add a disc image to continue" : "";
    // wiring
    $$("[data-ck]", o).forEach(c => c.onclick = () => { w[c.dataset.ck] = c.dataset.cv; draw(); });
    const ag = $("#wzAgree", o); ag && (ag.onchange = () => { agreed = ag.checked; draw(); });
    const chg = $("#wzChange", o); chg && (chg.onclick = async () => {
      if (!API) return toast("In the app this opens a folder picker.");
      const p = await API.pickFolder(); if (!p) return;
      try { const fi = await API.folderInfo(p);
        if (fi.free < 10e9) return toast(`That drive has only ${fi.freeText} free; the game needs about 10 GB.`, "bad");
        S.dataDir = w.path = await API.setDataDir(p, true); w.free = fi.freeText + " free on this drive"; save(); await reloadProfiles(); draw(); toast("Game files will go in " + w.path, "ok");
      } catch (e) { apiErr(e); } });
    const rp = $("#wzReplace", o); rp && (rp.onclick = () => { discOk = false; disc = null; draw(); });
    const r1 = $("#wzRes", o); r1 && (r1.value = w.res, r1.onchange = () => w.res = r1.value);
    const r2 = $("#wzRen", o); r2 && (r2.value = w.renderer, r2.onchange = () => w.renderer = r2.value);
    const dz = $("#wzDrop", o); dz && wireDrop(dz, $("#wzIso", o), (f, many) => verifyIso(f, many, (err, st) => {
      if (err) { disc = { err }; draw(); return; }
      if (st.phase === "done") { discOk = true; disc = null; draw(); return; }
      disc = st; draw();
    }, "wizard"));
  };
  $("#wzBack", o).onclick = () => { if (step > 0) { step -= onWindows && step === 7 ? 2 : 1; draw(); } };
  $("#wzNext", o).onclick = async () => {
    if (!canNext()) return;
    if (step === 8) { const s = prof().settings; s.display_mode = w.display; s.resolution = w.res; s.renderer = w.renderer; s.mouse_look = w.input === "kbm";
      if (API) ["display_mode", "resolution", "renderer", "mouse_look"].forEach(k => API.setSetting(prof().id, k, s[k]).catch(apiErr)); S.built = true; close(); startGame(); return; }
    if (step === 5 && onWindows) step++; // no choice of what to run with
    if (step === 6) { /* entering build */
      S.runMode = w.run; S.proton = w.proton; buildErr = null; save();
      $("#wzNext", o).disabled = true; await refreshRuntime(); built = S.built;
    }
    step++; draw();
  };
  draw();
}


/* ---------------- themed dropdowns (wraps every <select>) ---------------- */
let ddOpen = null;
const CHEV = '<svg aria-hidden="true"><use href="#i-chev"/></svg>';
function ddLabel(sel) { const o = sel.options[sel.selectedIndex]; return o ? o.textContent : ""; }
function ddSync(sel) { if (!sel._dd) return; sel._dd.querySelector("span").textContent = ddLabel(sel); sel._dd.disabled = sel.disabled; if (sel.title) sel._dd.title = sel.title; }
function ddClose() { if (!ddOpen) return false; ddOpen.menu.remove(); ddOpen.btn.setAttribute("aria-expanded", "false"); ddOpen = null; return true; }
function ddEnhance(sel) {
  if (sel._dd || sel.closest(".dd")) return;
  const wrap = document.createElement("span"); wrap.className = "dd";
  const btn = document.createElement("button"); btn.type = "button"; btn.className = "dd-btn"; btn.setAttribute("aria-haspopup", "listbox"); btn.setAttribute("aria-expanded", "false");
  btn.innerHTML = "<span></span>" + CHEV;
  sel.replaceWith(wrap); wrap.append(sel, btn); sel._dd = btn; ddSync(sel);
  new MutationObserver(() => ddSync(sel)).observe(sel, { attributes: true, attributeFilter: ["disabled", "title"], childList: true });
  btn.addEventListener("click", e => {
    e.stopPropagation();
    if (ddOpen && ddOpen.sel === sel) return ddClose();
    ddClose(); closeMenu(); ctxClose();
    if (sel.disabled) return;
    const r = btn.getBoundingClientRect();
    const m = document.createElement("div"); m.className = "menu dd-menu"; m.setAttribute("role", "listbox");
    m.innerHTML = [...sel.options].map((o, i) => `<button class="mi ${i === sel.selectedIndex ? "sel act" : ""}" role="option" aria-selected="${i === sel.selectedIndex}" data-i="${i}"><span style="flex:1">${esc(o.textContent)}</span>${i === sel.selectedIndex ? '<svg><use href="#i-check"/></svg>' : ""}</button>`).join("");
    m.style.width = r.width + "px"; m.style.left = r.left + "px";
    document.body.append(m);
    const below = innerHeight - r.bottom - 12, h = Math.min(m.scrollHeight, 320);
    m.style.top = (below >= h || below > r.top ? r.bottom + 6 : r.top - h - 6) + "px";
    btn.setAttribute("aria-expanded", "true");
    ddOpen = { sel, btn, menu: m, act: sel.selectedIndex };
    m.querySelector(".act")?.scrollIntoView({ block: "nearest" });
    m.addEventListener("click", ev => { const b = ev.target.closest(".mi"); if (b) ddPick(+b.dataset.i); });
    m.addEventListener("mousemove", ev => { const b = ev.target.closest(".mi"); if (b) ddMove(+b.dataset.i); });
  });
  btn.addEventListener("keydown", e => {
    if (!ddOpen && ["ArrowDown", "ArrowUp"].includes(e.key)) { e.preventDefault(); btn.click(); }
  });
}
function ddMove(i) { const n = ddOpen.sel.options.length; ddOpen.act = (i + n) % n; $$(".mi", ddOpen.menu).forEach((b, j) => b.classList.toggle("act", j === ddOpen.act)); $$(".mi", ddOpen.menu)[ddOpen.act].scrollIntoView({ block: "nearest" }); }
function ddPick(i) { const { sel, btn } = ddOpen; ddClose(); btn.focus(); if (sel.selectedIndex !== i) { sel.selectedIndex = i; ddSync(sel); sel.dispatchEvent(new Event("change", { bubbles: true })); } }
// keep the button label right when code sets .value
const vDesc = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value");
Object.defineProperty(HTMLSelectElement.prototype, "value", { get() { return vDesc.get.call(this); }, set(v) { vDesc.set.call(this, v); ddSync(this); }, configurable: true });
$$("select").forEach(ddEnhance);
new MutationObserver(ms => ms.forEach(m => m.addedNodes.forEach(n => { if (n.nodeType !== 1) return; if (n.matches("select")) ddEnhance(n); n.querySelectorAll?.("select").forEach(ddEnhance); }))).observe(document.body, { childList: true, subtree: true });
addEventListener("resize", ddClose);
document.addEventListener("scroll", () => { ddClose(); ctxClose(); }, true);

/* ---------------- themed right-click menu ---------------- */
let ctxEl = null;
function ctxClose() { if (!ctxEl) return false; ctxEl.remove(); ctxEl = null; return true; }
async function copyText(t) { try { await navigator.clipboard.writeText(t); return true; } catch { try { return document.execCommand("copy"); } catch { return false; } } }
document.addEventListener("contextmenu", e => {
  if (listening) return;
  e.preventDefault(); ddClose(); closeMenu(); ctxClose();
  const field = e.target.closest('input[type="text"], textarea');
  const selText = field ? field.value.slice(field.selectionStart, field.selectionEnd) : String(getSelection());
  const link = e.target.closest('a[href^="http"]');
  const items = [];
  if (field) {
    items.push({ l: "Cut", sc: "Ctrl+X", ic: "i-sliders", off: !selText || field.disabled, f: async () => { if (await copyText(selText)) { field.setRangeText("", field.selectionStart, field.selectionEnd, "end"); field.dispatchEvent(new Event("input", { bubbles: true })); } } });
    items.push({ l: "Copy", sc: "Ctrl+C", off: !selText, f: () => copyText(selText).then(ok => ok && toast("Copied.", "ok")) });
    items.push({ l: "Paste", sc: "Ctrl+V", off: field.disabled, f: async () => {
      try { const t = await navigator.clipboard.readText(); field.focus(); field.setRangeText(t, field.selectionStart, field.selectionEnd, "end"); field.dispatchEvent(new Event("input", { bubbles: true })); }
      catch { field.focus(); toast("Press Ctrl+V to paste. The browser preview blocks this menu item; the app allows it."); } } });
    items.push({ l: "Select all", sc: "Ctrl+A", f: () => { field.focus(); field.select(); } });
  } else {
    items.push({ l: "Copy", sc: "Ctrl+C", off: !selText.trim(), f: () => copyText(selText).then(ok => ok && toast("Copied.", "ok")) });
    if (link) { items.push("-", { l: "Open link", f: () => window.open(link.href, "_blank", "noopener") }, { l: "Copy link address", f: () => copyText(link.href).then(ok => ok && toast("Link copied.", "ok")) }); }
  }
  items.push("-", { l: isNight() ? "Switch to day" : "Switch to night", f: () => $("#themeBtn").click() }, { l: "Launcher settings", f: () => go("launcher") });
  ctxEl = document.createElement("div"); ctxEl.className = "menu ctx"; ctxEl.setAttribute("role", "menu");
  ctxEl.innerHTML = items.map((it, i) => it === "-" ? "<hr>" : `<button class="mi" role="menuitem" data-i="${i}" ${it.off ? "disabled" : ""}><span>${esc(it.l)}</span>${it.sc ? `<span class="sc">${it.sc}</span>` : ""}</button>`).join("");
  document.body.append(ctxEl);
  const w = ctxEl.offsetWidth, h = ctxEl.offsetHeight;
  ctxEl.style.left = Math.min(e.clientX, innerWidth - w - 8) + "px"; ctxEl.style.top = Math.min(e.clientY, innerHeight - h - 8) + "px";
  ctxEl.addEventListener("mousedown", ev => ev.preventDefault()); // keep the text selection
  ctxEl.addEventListener("click", ev => { const b = ev.target.closest(".mi"); if (!b || b.disabled) return; const it = items[+b.dataset.i]; ctxClose(); it.f(); });
});
document.addEventListener("mousedown", e => { if (ctxEl && !ctxEl.contains(e.target)) ctxClose(); if (ddOpen && !ddOpen.menu.contains(e.target) && !ddOpen.btn.contains(e.target)) ddClose(); });
addEventListener("blur", () => { ctxClose(); ddClose(); });

/* ---------------- themed hover tooltips (replace the browser's title popups) ---------------- */
let ttEl = null, ttTimer = 0, ttFor = null;
function ttHide() { clearTimeout(ttTimer); ttEl && ttEl.remove(); ttEl = null; ttFor = null; }
document.addEventListener("mouseover", e => {
  const el = e.target.closest("[title]");
  if (el === ttFor) return;
  ttHide(); if (!el) return;
  if (el.title) { el.dataset.tt = el.title; el.title = ""; }
  const text = el.dataset.tt; if (!text) return;
  ttFor = el;
  ttTimer = setTimeout(() => {
    ttEl = document.createElement("div"); ttEl.className = "tt"; ttEl.textContent = text; document.body.append(ttEl);
    const r = el.getBoundingClientRect(), w = ttEl.offsetWidth, h = ttEl.offsetHeight;
    const top = r.top - h - 8 > 4 ? r.top - h - 8 : r.bottom + 8;
    ttEl.style.left = Math.max(8, Math.min(innerWidth - w - 8, r.left + r.width / 2 - w / 2)) + "px"; ttEl.style.top = top + "px";
  }, 380);
});
document.addEventListener("mousedown", ttHide, true);



/* ---------------- weather: a random but repeatable plan for each week ---------------- */
function mulberry(a) { return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
function hashStr(str) { let h = 2166136261; for (const c of str) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619); } return h >>> 0; }
function isoWeek(d) { const t = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate())); const day = t.getUTCDay() || 7; t.setUTCDate(t.getUTCDate() + 4 - day); const y0 = new Date(Date.UTC(t.getUTCFullYear(), 0, 1)); return [t.getUTCFullYear(), Math.ceil(((t - y0) / 864e5 + 1) / 7)]; }
const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
function weekPlan(d = new Date(), season = curSeason()) {
  const [y, w] = isoWeek(d), r = mulberry(hashStr(`${y}-${w}-${season}`));
  const order = [0, 1, 2, 3, 4, 5, 6]; for (let i = 6; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [order[i], order[j]] = [order[j], order[i]]; }
  const wetN = season === "summer" ? 1 + (r() < .5) : 2 + (r() < .5);   // spring: April showers, 2-3 days
  const windyN = season === "summer" ? (r() < .3 ? 1 : 0) : season === "spring" ? (r() < .6 ? 1 : 0) : 1 + (r() < .4);
  const plan = DAYS.map(() => ({ type: "clear", spells: [] }));
  order.slice(0, wetN).forEach(di => {
    const type = season === "winter" ? "snow" : season === "summer" ? (r() < .3 ? "storm" : "rain") : "rain";
    const n = 1 + Math.floor(r() * 3), spells = [];
    for (let k = 0; k < n; k++) { const start = Math.floor(r() * 22), len = 1 + Math.floor(r() * 5); spells.push([start, Math.min(24, start + len)]); }
    plan[di] = { type, spells: spells.sort((a, b) => a[0] - b[0]) };
  });
  order.slice(wetN, wetN + windyN).forEach(di => plan[di] = { type: "windy", spells: [] });
  return plan;
}
function weatherNow(d = new Date()) {
  const p = weekPlan(d)[(d.getDay() + 6) % 7], h = d.getHours() + d.getMinutes() / 60;
  if (p.type === "rain" || p.type === "storm" || p.type === "snow") {
    const spell = p.spells.find(([a, b]) => h >= a && h < b);
    if (spell) return { type: p.type, until: spell[1] };
    const next = p.spells.find(([a]) => a > h);
    return { type: "cloudy", next: next ? next[0] : null, later: p.type };
  }
  return { type: p.type };
}
const WX_LABEL = { clear: "Clear", cloudy: "Cloudy", rain: "Rain", storm: "Thunderstorm", snow: "Snow", windy: "Windy" };
const hhmm = h => String(Math.floor(h) % 24).padStart(2, "0") + ":00";
/* what each season allows: no snow outside winter, no rain or storms in winter, storms only in summer */
const WX_ALLOWED = { spring: ["clear", "cloudy", "rain", "windy"], summer: ["clear", "cloudy", "rain", "storm", "windy"], autumn: ["clear", "cloudy", "rain", "windy"], winter: ["clear", "cloudy", "snow", "windy"] };
const WX_SWAP = { spring: { snow: "rain", storm: "rain" }, summer: { snow: "rain" }, autumn: { snow: "rain", storm: "rain" }, winter: { rain: "snow", storm: "snow" } };
function curWeather() {
  const pick = S.wx || "auto", se = curSeason();
  if (pick === "clear") return { type: "clear" };
  if (pick !== "auto") { const t = WX_ALLOWED[se].includes(pick) ? pick : (WX_SWAP[se][pick] || "clear"); return { type: t, forced: true }; }
  return weatherNow();
}
function applyWeather() {
  const se = curSeason();
  if (S.wx && S.wx !== "auto" && S.wx !== "clear" && !WX_ALLOWED[se].includes(S.wx)) {
    S.wx = WX_SWAP[se][S.wx] || "auto"; save();
    if (typeof pxWxLbl === "function") pxWxLbl();
    if (S.dev && S.page === "dev" && typeof renderDvWx === "function") renderDvWx();
  }
  const w = curWeather(); sceneTarget({ weather: w.type });
  const chip = $("#heroWx");
  if (chip) chip.textContent = WX_LABEL[w.type] + (w.until ? " until " + hhmm(w.until) : w.next != null ? ", " + WX_LABEL[w.later].toLowerCase() + " from " + hhmm(w.next) : "");
  if ($("#wxSel")) $("#wxSel").value = (S.wx === "clear") ? "clear" : "auto";
}
$("#wxSel").onchange = e => { S.wx = e.target.value; save(); applyWeather(); };
const _applyTheme = applyTheme;
function updLogo(root = document) { const t = curTime(); root.querySelectorAll?.("use").forEach(u => { const h = u.getAttribute("href") || ""; if (h.startsWith("#bunny") && h !== "#bunny-" + t) u.setAttribute("href", "#bunny-" + t); }); }
new MutationObserver(ms => ms.forEach(m => m.addedNodes.forEach(n => n.nodeType === 1 && updLogo(n)))).observe(document.body, { childList: true, subtree: true });
applyTheme = () => { _applyTheme(); applyWeather(); updLogo(); };
const WXS = ["auto", "clear", "cloudy", "rain", "storm", "snow", "windy"];
const pxWxLbl = () => $("#pxWx").textContent = "Weather: " + ((S.wx || "auto") === "auto" ? "forecast (" + WX_LABEL[weatherNow().type].toLowerCase() + ")" : WX_LABEL[curWeather().type].toLowerCase());
$("#pxWx").onclick = () => { const ok = ["auto", ...WX_ALLOWED[curSeason()]]; let i = ok.indexOf(S.wx || "auto"); S.wx = ok[(i + 1) % ok.length]; save(); applyWeather(); pxWxLbl(); };
if (!API) setInterval(pxWxLbl, 5000);
pxWxLbl();
setInterval(applyWeather, 60000);

/* ---------------- background fit: never cut the garden ---------------- */
function fitGarden() { $$(".gsvg").forEach(g => g.setAttribute("preserveAspectRatio", innerWidth / innerHeight >= 16 / 9 ? "xMidYMax slice" : "xMidYMax meet")); }
addEventListener("resize", fitGarden); fitGarden();

/* ---------------- performance: pause the garden when nobody sees it ---------------- */
let appFocused = true;
function updatePause() {
  // minimised or hidden: page visibility; behind other windows: focus and blur below
  const off = running || document.hidden || !appFocused || S.anim === false || S.reduce;
  $(".scene").classList.toggle("paused", off);
}
document.addEventListener("visibilitychange", () => { updatePause(); if (document.hidden) leaveStandby(); });
// the webview's window events follow the launcher window's focus
addEventListener("focus", () => { appFocused = true; updatePause(); });
addEventListener("blur", () => { appFocused = false; updatePause(); });
$("#animSw").onchange = e => { S.anim = e.target.checked; save(); updatePause(); };

/* ---------------- standby ---------------- */
let idleT = 0, swallowClick = false;
const sbMinutes = () => S.standbyMin == null ? 2 : +S.standbyMin;
function sbClock() { $("#sbClock").textContent = new Date().toTimeString().slice(0, 5); }
function enterStandby() {
  if (document.body.classList.contains("peek") || running || document.hidden || listening || document.querySelector(".overlay") || modalStack.length) return resetIdle();
  ddClose(); ctxClose(); closeMenu(); ttHide(); $("#updatePop").hidden = true;
  sbClock(); document.body.classList.add("standby"); updatePause();
}
function leaveStandby() { document.body.classList.remove("standby"); }
function resetIdle() { clearTimeout(idleT); if (sbMinutes() > 0) idleT = setTimeout(enterStandby, sbMinutes() * 60000); }
function activity(e) {
  if (document.body.classList.contains("standby")) {
    leaveStandby();
    // the input that wakes the launcher does nothing else (no accidental clicks or F5)
    if (e.type === "mousedown" || e.type === "keydown" || e.type === "touchstart") { e.preventDefault(); e.stopPropagation(); swallowClick = e.type !== "keydown"; }
  }
  resetIdle();
}
// only the presses may need preventDefault (the waking input does nothing else); moves and wheels stay passive
["mousedown", "keydown", "touchstart"].forEach(t => document.addEventListener(t, activity, { capture: true, passive: false }));
["mousemove", "wheel"].forEach(t => document.addEventListener(t, activity, { capture: true, passive: true }));
document.addEventListener("click", e => { if (swallowClick) { swallowClick = false; e.preventDefault(); e.stopPropagation(); } }, true);
setInterval(() => { if (document.body.classList.contains("standby")) sbClock(); }, 10000);
$("#sbSel").onchange = e => { S.standbyMin = +e.target.value; save(); resetIdle(); toast(S.standbyMin ? `Standby after ${S.standbyMin} minute${S.standbyMin > 1 ? "s" : ""} without input.` : "Standby is off.", "ok"); };
$("#pxPeek").onclick = () => { const on = document.body.classList.toggle("peek"); $("#pxPeek").textContent = on ? "Show launcher" : "Hide launcher"; if (on) { ddClose(); ctxClose(); closeMenu(); ttHide(); clearTimeout(idleT); } else resetIdle(); };
$("#pxStandby").onclick = () => setTimeout(enterStandby, 50);
resetIdle();


/* ---------------- developer mode ---------------- */
const LOG = [];
function dlog(msg, lvl = "i") {
  const t = new Date().toTimeString().slice(0, 8);
  LOG.push({ t, lvl, msg }); if (LOG.length > 500) LOG.shift();
  if (S.dev && S.page === "dev") renderLog();
}
const _toast = toast;
toast = (m, k = "") => { dlog("toast: " + m, k === "bad" ? "w" : "i"); _toast(m, k); };
const ENV = [
  ["XBE_CAPTURE_DIR=captures", "F11 saves a full frame capture (every draw, texture and render target) to captures/"],
  ["XBE_CAPTURE_EACH=1", "A capture also saves the picture after every draw (needs the line above)"],
  ["XBE_PERF=1", "Writes frame timing to the game log every second"],
  ["XBE_SYNC_RENDER=1", "Draws on the game thread instead of the render thread (slower; rules out timing bugs)"],
  ["XBE_KEEP_SENTINEL=1", "Draws triangles of hidden objects instead of leaving them out"],
  ["XBE_REPORT_VISIBLE=1", "Reports every object as visible (lens flares show through walls)"],
  ["XBE_DUMP_ALL=1", "Dumps textures even when the texture pack has them"],
  ["XBE_DRAW_CALLERS=1", "Logs the code that issued each draw in a captured frame"],
  ["XBE_LOG_REPORTS=1", "Logs every visibility result the game reads"],
];
function devApply() {
  if ($("#wzDevSkip")) $("#wzDevSkip").hidden = !S.dev;
  $("#devSw").checked = !!S.dev; $("#navDev").hidden = !S.dev; $("#devChip").hidden = !S.dev;
  if (!S.dev && S.page === "dev") go("dashboard");
}
$("#devSw").onchange = e => { S.dev = e.target.checked; save(); devApply(); dlog("developer mode " + (S.dev ? "on" : "off")); toast(S.dev ? "Developer mode is on. The Developer page is in the sidebar." : "Developer mode is off.", "ok"); };
function renderEnv() {
  S.env = S.env || {};
  $("#dvEnv").innerHTML = ENV.map(([kv, d], i) => `<label class="envrow"><input type="checkbox" data-env="${i}" ${S.env[kv] ? "checked" : ""} data-lock><div><b>${esc(kv)}</b><span>${esc(d)}</span></div></label>`).join("");
  $$("#dvEnv [data-env]").forEach(c => c.onchange = () => { S.env[ENV[+c.dataset.env][0]] = c.checked; save(); renderCmd(); dlog("debug option " + ENV[+c.dataset.env][0] + (c.checked ? " on" : " off")); });
}
function parseVars() {
  const out = [], bad = [];
  ($("#dvVars").value || "").split("\n").map(l => l.trim()).filter(Boolean).forEach(l => {
    const m = /^([A-Za-z_][A-Za-z0-9_]*)=(.*)$/.exec(l); if (m && !/[\0]/.test(m[2])) out.push(m[1] + "=" + m[2]); else bad.push(l);
  });
  return { out, bad };
}
function renderCmd() {
  const { out, bad } = parseVars();
  const args = ($("#dvArgs").value || "").trim();
  $("#dvErr").textContent = bad.length ? `Ignored (not NAME=value): ${bad.join(", ")}` : (/[;&|`$<>]/.test(args) ? "Arguments are passed to the game as they are, never through a shell, so ; & | have no special meaning." : "");
  const env = [...ENV.map(e => e[0]).filter(k => S.env && S.env[k]), ...out];
  const exe = runner() === "wine" ? "wine WereRabbit.exe" : runner() ? "umu-run WereRabbit.exe" : "./WereRabbit";
  $("#dvCmd").textContent = (env.length ? env.join(" \\\n") + " \\\n" : "") + exe + " --data-dir \"<data>/profiles/" + prof().id + "\"" + (args ? " " + args : "");
}
$("#dvArgs").addEventListener("input", () => { S.devArgs = $("#dvArgs").value; save(); renderCmd(); });
$("#dvVars").addEventListener("input", () => { S.devVars = $("#dvVars").value; save(); renderCmd(); });
function renderLog() {
  const lv = $("#dvLvl").value;
  $("#dvLog").innerHTML = LOG.filter(l => lv === "all" || l.lvl === "w").map(l => `<span class="t">${l.t}</span> <span class="${l.lvl}">${esc(l.msg)}</span>`).join("\n") || '<span class="t">Nothing logged yet.</span>';
  $("#dvLog").scrollTop = 1e9;
}
$("#dvLvl").onchange = renderLog;
$("#dvClearLog").onclick = () => { LOG.length = 0; renderLog(); };
$("#dvCopyLog").onclick = () => copyText(LOG.map(l => `${l.t} ${l.lvl === "w" ? "WARN " : ""}${l.msg}`).join("\n")).then(ok => ok && toast("Log copied.", "ok"));
function renderState() { $("#dvState").textContent = JSON.stringify(S, (k, v) => k === "backups" ? `[${v.length} backups]` : v, 2); }
$("#dvCopyState").onclick = () => copyText(JSON.stringify(S, null, 2)).then(ok => ok && toast("State copied.", "ok"));
$("#dvWipe").onclick = async () => {
  // what it really does: the launcher's own choices are kept in this window, the rest is in the data folder
  const body = API ? "The launcher forgets its own choices (theme, run mode, developer options) and starts setup again. Profiles, saves and the disc image stay in the data folder." : "Deletes every profile, its saves and backups, all settings and the disc image record, then starts setup again. This can't be undone.";
  if (!await confirmBox({ title: "Reset everything?", body, ok: "Reset everything" })) return;
  try { localStorage.removeItem("cotwr.state"); } catch {}
  location.reload();
};
const SPEEDS = [0, .25, 1, 1.5, 2, 3, 4, 6, 8];
function applySpeed() {
  const v = SPEEDS[+$("#dvSpeed").value]; $("#dvSpeedV").textContent = v === 0 ? "paused" : v + "x";
  document.getAnimations().forEach(a => { if (a.effect && a.effect.target && a.effect.target.closest && a.effect.target.closest(".scene")) a.playbackRate = v || 0.0001; });
}
$("#dvSpeed").oninput = applySpeed;
function applyHouse() { $(".scene").classList.toggle("shed", S.house === "shed"); $("#dvHouse").value = S.house || "farm"; }
$("#dvHouse").onchange = e => { S.house = e.target.value; save(); applyHouse(); dlog("house: " + S.house); };
applyHouse();
let fpsEl = null, fpsRaf = 0;
$("#dvFps").onchange = e => {
  if (e.target.checked) {
    fpsEl = document.createElement("div"); fpsEl.className = "fps"; document.body.append(fpsEl);
    let n = 0, t0 = performance.now();
    const tick = now => { n++; if (now - t0 >= 500) { fpsEl.textContent = Math.round(n * 1000 / (now - t0)) + " fps" + (activeScene().classList.contains("paused") ? " · garden paused" : ""); n = 0; t0 = now; } fpsRaf = requestAnimationFrame(tick); };
    fpsRaf = requestAnimationFrame(tick);
  } else { cancelAnimationFrame(fpsRaf); fpsEl && fpsEl.remove(); fpsEl = null; }
};
$("#dvFrame").onchange = e => setFramed(e.target.checked);
function renderDvWx() {
  const ok = ["auto", ...WX_ALLOWED[curSeason()]];
  $("#dvWx").innerHTML = WXS.filter(x => ok.includes(x)).map(x => `<button class="btn ${(S.wx || "auto") === x ? "cheese" : "ghost"} sm" data-wx="${x}">${x === "auto" ? "Forecast" : WX_LABEL[x]}</button>`).join("") + `<span class="faint" style="font-size:12.5px;align-self:center">${curSeason()[0].toUpperCase() + curSeason().slice(1)} weather only</span>`;
  $$("#dvWx button").forEach(b => b.onclick = () => { S.wx = b.dataset.wx; save(); applyWeather(); renderDvWx(); pxWxLbl(); dlog("weather: " + b.dataset.wx); });
  const today = (new Date().getDay() + 6) % 7;
  $("#dvPlan").textContent = weekPlan().map((p, i) => `${i === today ? "▶ " : "  "}${DAYS[i].padEnd(10)} ${WX_LABEL[p.type].padEnd(13)}${p.spells.length ? p.spells.map(([a, b]) => hhmm(a) + "-" + hhmm(b)).join(", ") + ", cloudy in between" : ""}`).join("\n") + `\n\nSeason: ${curSeason()}`;
}
function renderDvSeason() {
  $("#dvSeason").innerHTML = SEASONS.map(x => `<button class="btn ${(S.season || "auto") === x ? "cheese" : "ghost"} sm" data-se="${x}">${x === "auto" ? "Calendar" : x[0].toUpperCase() + x.slice(1)}</button>`).join("");
  $$("#dvSeason button").forEach(b => b.onclick = () => { S.season = b.dataset.se; applyTheme(); save(); renderDvSeason(); renderDvWx(); pxSeasonLbl(); pxWxLbl(); dlog("season: " + b.dataset.se); });
}
function renderDvTime() {
  $("#dvTime").innerHTML = ["auto", "dawn", "day", "dusk", "night"].map(t => `<button class="btn ${themePick() === t ? "cheese" : "ghost"} sm" data-tt="${t}">${t === "auto" ? "Clock" : t[0].toUpperCase() + t.slice(1)}</button>`).join("");
  $$("#dvTime button").forEach(b => b.onclick = () => { S.theme = b.dataset.tt; applyTheme(); save(); renderDvTime(); dlog("time of day: " + b.dataset.tt); });
}
$$("[data-dv]").forEach(b => b.onclick = () => {
  const a = b.dataset.dv; dlog("simulate: " + a, "w");
  if (a === "run") { if (!S.installed) { S.installed = S.built = true; S.iso = { name: "Wallace & Gromit - The Curse of the Were-Rabbit (USA).iso", size: "7.3 GB" }; } if (!running) startGame(); }
  if (a === "quit") { if (running) stopGame(); else toast("The game isn't running.", "bad"); }
  if (a === "crash") $("#pxCrash").click();
  if (a === "gpu") $("#pxGpu").click();
  if (a === "notinst") $("#pxNotInst").click();
  if (a === "wizard") $("#pxWizard").click();
  if (a === "standby") setTimeout(enterStandby, 50);
  if (a === "skipsetup") { const sk = $("#wzDevSkip"); if (sk) sk.click(); else toast("Setup isn't open. Use First-start setup to open it.", "bad"); }
  if (a === "peek") { $("#pxPeek").click(); setTimeout(() => document.body.classList.contains("peek") && $("#pxPeek").click(), 8000); }
  if (a === "update") { $("#updatePop").hidden = false; upInfo = { tag: "v9.9", url: "https://github.com/SSH-Kitty/CurseOfTheWere-Rabbit-Recomp/releases", notes: "- **Sample** — what a new version looks like" }; upState = "available"; renderUpdate(); }
  if (a === "offline") { $("#updatePop").hidden = false; upState = "offline"; renderUpdate(); }
});
$("#dvSkipSetup").onchange = e => { S.devSkipSetup = e.target.checked; save(); dlog("skip setup on start: " + (S.devSkipSetup ? "on" : "off")); };
function renderDev() { if (!S.dev) return; $("#dvSkipSetup").checked = !!S.devSkipSetup; renderEnv(); $("#dvArgs").value = S.devArgs || ""; $("#dvVars").value = S.devVars || ""; renderCmd(); renderLog(); renderState(); renderDvTime(); renderDvSeason(); renderDvWx(); $("#dvFrame").checked = !!S.framed; lockUI(); }
devApply();

/* ---------------- developer tools: game side ---------------- */
const GLOG = [];
const GL_SAMPLE = ["Game: default.xbe in <data>/assets/game.iso, sha1 f0d1b278...", "Renderer: Vulkan on an example graphics card", "Audio: SDL3 stream 48000 Hz, 6 channels",
  "Texture pack: HD, 2124 replacements", "Shader cache: 110 loaded, 0 compiled", "Save: GAME.SAV written (slot 1)", "Discord: connected", "perf: 60.0 fps, host 5.6 ms, assemble 1.4 ms",
  "warn: occlusion query result arrived a frame late", "perf: 59.9 fps, host 5.8 ms, assemble 1.5 ms"];
let glTimer = 0;
function glPush(line) { GLOG.push({ t: new Date().toTimeString().slice(0, 8), line }); if (GLOG.length > 400) GLOG.shift(); if (S.dev && S.page === "dev") renderGL(); }
function renderGL() {
  const q = ($("#glSearch").value || "").toLowerCase();
  const rows = GLOG.filter(l => !q || l.line.toLowerCase().includes(q));
  $("#glBox").innerHTML = rows.length ? rows.map(l => `<span class="t">${l.t}</span> ${/^error/.test(l.line) ? `<span class="e">${esc(l.line)}</span>` : /^warn/.test(l.line) ? `<span class="w">${esc(l.line)}</span>` : esc(l.line)}`).join("\n") : `<span class="t">${running ? "Waiting for the game..." : "Start the game to see its log here."}</span>`;
  if ($("#glFollow").checked) $("#glBox").scrollTop = 1e9;
}
$("#glSearch").addEventListener("input", renderGL);
$("#glCopy").onclick = () => copyText(GLOG.map(l => l.t + " " + l.line).join("\n")).then(ok => ok && toast("Game log copied.", "ok"));
// the prototype's pretend game log; the real app has no log feed here yet, and must not show made-up lines
const _start = startGame, _stop = stopGame;
if (!API) startGame = () => { _start(); GLOG.length = 0; let i = 0; clearInterval(glTimer); glTimer = setInterval(() => glPush(GL_SAMPLE[Math.min(i++, GL_SAMPLE.length - 1)]), 1200); };
if (!API) stopGame = (crash) => { clearInterval(glTimer); if (crash === "segv") { glPush("error: signal 11 at 0x7f3a2c41d0e0 (guest 0025D6AD)"); glPush("error:   guest stack: 0025D6AD 0025FB50 000C98C0"); } else if (running) glPush("Exit (0)"); _stop(crash); };

const SYS = [["Launcher", "v" + version + " (" + (S.channel || "stable") + ")"], ["Game runtime", "v1.2, built 2026-12-10"], ["System", "Example Linux"], ["Desktop", "Example desktop, Wayland"],
  ["Processor", "Example 8-core processor"], ["Memory", "16 GB"], ["Graphics", "Example graphics card"], ["Vulkan", "1.4"], ["Proton found", "GE-Proton, Proton"], ["Free space", "100 GB in the data folder"]];
function renderSys() { $("#siTable").innerHTML = SYS.map(([k, v]) => `<tr><td>${esc(k)}</td><td>${esc(v)}</td></tr>`).join(""); }
$("#siCopy").onclick = () => copyText(SYS.map(([k, v]) => k + ": " + v).join("\n")).then(ok => ok && toast("System info copied.", "ok"));

$("#brMake").onclick = () => {
  const items = [["log", "Game log (last run)", true], ["llog", "Launcher log", true], ["sys", "System info", true], ["set", "Game settings of this profile", true], ["dump", "Crash dump (Windows only)", false], ["saves", "Save files of this profile", false]];
  const m = modal(`<h2>Create bug report</h2><p class="muted">Pick what goes into the .zip. Personal paths are replaced with &lt;home&gt;.</p>
    <div class="setlist">${items.map(([k, l, on]) => `<label class="envrow"><input type="checkbox" data-bk="${k}" ${on ? "checked" : ""}><div><b style="font-family:var(--f-body);font-size:15px">${esc(l)}</b></div></label>`).join("")}</div>
    <div class="acts"><button class="btn ghost" data-x>Cancel</button><button class="btn cheese" data-ok><svg><use href="#i-download"/></svg>Save .zip</button></div>`);
  m.el.querySelector("[data-x]").onclick = () => m.close();
  m.el.querySelector("[data-ok]").onclick = () => { const n = m.el.querySelectorAll("[data-bk]:checked").length; m.close(); dlog("bug report created with " + n + " items"); toast(`Saved cotwr-bug-report-${new Date().toISOString().slice(0, 10)}.zip (${n} items). Attach it to a GitHub issue.`, "ok"); };
};

$("#icRun").onclick = () => {
  const files = ["WereRabbit", "WereRabbit.so", "libdxcompiler.so", "compiler/clang++", "compiler/lld", "compiler/xbe_recomp", "compiler/include (412 files)", "LICENSE", "THIRD_PARTY.txt"];
  let i = 0; $("#icRun").disabled = true;
  $("#icOut").innerHTML = `<div class="bar"><i id="icBar"></i></div><div class="faint mono" id="icNow" style="margin-top:6px"></div>`;
  const t = setInterval(() => {
    $("#icBar").style.width = Math.round(++i / files.length * 100) + "%"; $("#icNow").textContent = "Checking " + (files[i - 1] || "");
    if (i >= files.length) { clearInterval(t); $("#icRun").disabled = running;
      $("#icOut").innerHTML = `<div class="alert ok"><svg><use href="#i-check"/></svg><div><b>All ${files.length} items match the release</b><span class="muted">SHA-256 checked against the v${version} file list.</span></div></div>`; dlog("integrity check: all files match"); }
  }, 260);
};

$("#trRen").onchange = e => { S.nextRenderer = e.target.value; save(); renderCmd(); toast(e.target.value ? "The next start uses " + e.target.selectedOptions[0].textContent + "." : "The next start uses the profile's renderer.", "ok"); };
$("#trSecond").onclick = () => { dlog("second copy started (--instance 2)", "w"); toast("Second copy started with --instance 2. Its saves live beside the game in hdd2.", "ok"); };
const _cmd = renderCmd;
renderCmd = () => { _cmd(); if (S.nextRenderer) $("#dvCmd").textContent = "XBE_RENDERER=" + S.nextRenderer + " \\\n" + $("#dvCmd").textContent; };

function renderCaptures() {
  const caps = [["Today 21:14", "town square, 1184 draws", "48 MB", "#3c5f8a"], ["Today 21:02", "Tottington Hall lawn, 912 draws", "41 MB", "#4f8a3a"], ["Yesterday 23:40", "main menu, 214 draws", "12 MB", "#7a4a8a"]];
  $("#fcGrid").innerHTML = caps.map(([w, d, sz, c], i) => `<div class="pcard"><div style="aspect-ratio:16/9;border-radius:12px;background:linear-gradient(160deg, ${c}, #111)"></div><div><b style="font-family:var(--f-display);font-weight:600">${esc(w)}</b><div class="meta">${esc(d)} · ${sz}</div></div>
    <div class="acts"><button class="btn ghost sm" data-open="capture folder">Open</button><button class="btn ghost sm" data-fcdel="${i}">Delete</button></div></div>`).join("");
  $$("#fcGrid [data-open]").forEach(b => b.onclick = () => toast("In the app this opens the capture's folder."));
  $$("#fcGrid [data-fcdel]").forEach(b => b.onclick = async () => { if (await confirmBox({ title: "Delete this capture?", body: "Its frame list and images are deleted.", ok: "Delete" })) { b.closest(".pcard").remove(); toast("Capture deleted.", "ok"); } });
}

$("#utRun").onclick = () => {
  const v = $("#utVer").value.trim();
  if (!verKey(v)) return toast("Use a version like v1.1 or v1.1.2.", "bad");
  dlog("update test: pretending to be " + v, "w");
  version = v.replace(/^v/, ""); $("#verTxt").textContent = "v" + version;
  $("#updatePop").hidden = false; checkUpdate();
};
const _renderDev = renderDev;
renderDev = () => { _renderDev(); renderGL(); renderSys(); renderCaptures(); $("#trRen").value = S.nextRenderer || ""; };

/* tools the prototype only pretends to have: in the real app they say so instead of showing made-up results */
if (API) {
  const notYet = () => toast("That isn't in this version of the launcher yet.", "bad");
  for (const id of ["#clearShaders", "#reverifyBtn", "#shortcutBtn", "#brMake", "#icRun", "#trSecond"]) { const b = $(id); if (b) b.onclick = notYet; }
  SYS.length = 0; SYS.push(["Launcher", "v" + version + " (" + (S.channel || "stable") + ")"], ["Platform", onWindows ? "Windows" : "Linux"], ["Details", "Not in this version of the launcher yet"]);
  renderCaptures = () => { $("#fcGrid").innerHTML = `<p class="muted">Frame captures aren't listed in this version yet. Use Open folder: captures.</p>`; };
}

/* ---------------- keyboard ---------------- */
document.addEventListener("keydown", e => {
  if (bindKey(e)) return;
  if (ddOpen) {
    if (e.key === "Escape") { e.preventDefault(); const b = ddOpen.btn; ddClose(); b.focus(); return; }
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); ddMove(ddOpen.act + (e.key === "ArrowDown" ? 1 : -1)); return; }
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); ddPick(ddOpen.act); return; }
    if (e.key === "Tab") ddClose();
  }
  if (e.key === "Escape") {
    if (ctxClose()) return;
    if (menuEl) return closeMenu();
    if (!$("#updatePop").hidden) { $("#updatePop").hidden = true; return; }
    const top = modalStack[modalStack.length - 1]; if (top) { top(); return; }
  }
  if (e.target.matches("input, select, textarea")) return;
  if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key.toLowerCase() === "d") { e.preventDefault(); $("#devSw").click(); return; }
  if ((e.ctrlKey || e.metaKey) && /^[1-4]$/.test(e.key)) { e.preventDefault(); go(["dashboard", "install", "configure", "profiles"][+e.key - 1]); }
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "b") { e.preventDefault(); $("#railBtn").click(); }
  if (e.key === "F5" && !modalStack.length) { e.preventDefault(); $("#playBtn").click(); }
});

/* ---------------- boot ---------------- */
function renderAll() {
  const p = prof(); $("#pName").textContent = p.name; $("#pAv").textContent = initial(p.name);
  $("#app").classList.toggle("collapsed", !!S.collapsed);
  $("#chanSel").value = S.channel; $("#upSw").checked = S.checkAtStart; $("#protonSel").innerHTML = protonOptions(S.proton); ddSync($("#protonSel")); $("#runSel").value = S.runMode; $("#runSel").closest(".set").hidden = onWindows; $("#protonRow").hidden = onWindows || S.runMode !== "proton";
  $("#verTxt").textContent = $("#aboutVer").textContent = "v" + version;
  $("#upDot").hidden = upState !== "available";
  applyTheme(); renderDash(); renderInstall(); renderCfg(); renderProfiles(); renderUpdate();
}
renderAll();
// once per start: renderAll runs after every change, and GitHub allows 60 unauthenticated checks an hour
if (S.checkAtStart) checkUpdate(true);
go(location.hash.slice(1) || S.page || "dashboard", false);
if (S.firstRun && S.dev && S.devSkipSetup) { S.firstRun = false; S.installed = S.built = true; if (!S.iso.name) S.iso = { name: "Wallace & Gromit - The Curse of the Were-Rabbit (USA).iso", size: "7.3 GB" }; save(); renderAll(); }
else if (S.firstRun) setTimeout(openWizard, 400);

/* the game may still run from before the launcher was closed and opened; otherwise see to its files */
refreshRuntime();
}
