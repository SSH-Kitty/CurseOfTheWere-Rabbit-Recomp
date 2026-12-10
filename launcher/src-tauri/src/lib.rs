mod paths;
mod profiles;
mod settings;
mod disc;
mod install;
mod legacy;
mod game;
mod proton;

use serde_json::Value;
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use tauri::{AppHandle, Emitter, Manager, State};

/// The data folder in use (it can be changed during setup).
struct AppState {
    data: Mutex<PathBuf>,
    config_dir: PathBuf,
    copy_cancel: Arc<AtomicBool>,
    build_cancel: Arc<AtomicBool>,
    /// The profile the game is running for, while it runs.
    playing: Arc<Mutex<Option<String>>>,
}

impl AppState {
    fn data(&self) -> PathBuf {
        self.data.lock().unwrap().clone()
    }
}

#[derive(serde::Serialize)]
#[serde(rename_all = "camelCase")]
struct PathsInfo {
    data_dir: String,
    default_data_dir: String,
    platform: &'static str,
}

#[tauri::command]
fn paths_info(st: State<AppState>) -> PathsInfo {
    PathsInfo {
        data_dir: st.data().display().to_string(),
        default_data_dir: paths::default_data_dir().display().to_string(),
        platform: if cfg!(windows) { "windows" } else { "linux" },
    }
}

#[tauri::command]
fn profiles_list(st: State<AppState>) -> Result<profiles::ProfileList, String> {
    profiles::list(&st.data())
}
#[tauri::command]
fn profile_create(st: State<AppState>, name: String) -> Result<profiles::ProfileInfo, String> {
    profiles::create(&st.data(), &name)
}
#[tauri::command]
fn profile_duplicate(st: State<AppState>, id: String, name: String) -> Result<profiles::ProfileInfo, String> {
    profiles::duplicate(&st.data(), &id, &name)
}
#[tauri::command]
fn profile_rename(st: State<AppState>, id: String, name: String) -> Result<(), String> {
    profiles::rename(&st.data(), &id, &name)
}
#[tauri::command]
fn profile_remove(st: State<AppState>, id: String) -> Result<(), String> {
    profiles::remove(&st.data(), &id)
}
#[tauri::command]
fn profile_set_active(st: State<AppState>, id: String) -> Result<(), String> {
    profiles::set_active(&st.data(), &id)
}

#[tauri::command]
fn game_settings_get(st: State<AppState>, id: String) -> Result<Value, String> {
    Ok(settings::get(&profiles::dir(&st.data(), &id)?))
}
#[tauri::command]
fn game_settings_set(st: State<AppState>, id: String, key: String, value: Value) -> Result<(), String> {
    settings::set(&profiles::dir(&st.data(), &id)?, &key, &value)
}
#[tauri::command]
fn game_settings_reset(st: State<AppState>, id: String, keys: Vec<String>) -> Result<(), String> {
    settings::reset(&profiles::dir(&st.data(), &id)?, &keys)
}
#[tauri::command]
fn game_keys_set(st: State<AppState>, id: String, target: String, keys: Vec<String>) -> Result<(), String> {
    settings::set_keys(&profiles::dir(&st.data(), &id)?, &target, &keys)
}


#[tauri::command]
fn profile_add_play_time(st: State<AppState>, id: String, minutes: u64) -> Result<(), String> {
    profiles::add_play_time(&st.data(), &id, minutes)
}

#[derive(serde::Serialize)]
#[serde(rename_all = "camelCase")]
struct FolderInfo {
    path: String,
    free: u64,
    free_text: String,
    has_data: bool,
}

#[tauri::command]
fn folder_info(path: String) -> FolderInfo {
    let p = PathBuf::from(&path);
    let free = install::free_space(&p);
    FolderInfo { has_data: p.join("profiles").exists() || p.join("assets").exists(), free_text: install::gb(free), free, path }
}

/// Uses another data folder. With `move_existing`, profiles, the disc image and the runtime move along.
#[tauri::command]
async fn data_dir_set(app: AppHandle, path: String, move_existing: bool) -> Result<String, String> {
    let st = app.state::<AppState>();
    let new = PathBuf::from(path.trim());
    if !new.is_absolute() {
        return Err("Pick a full folder path.".into());
    }
    std::fs::create_dir_all(&new).map_err(|e| format!("That folder can't be created: {e}"))?;
    let probe = new.join(".cotwr-write-test");
    std::fs::write(&probe, b"ok").map_err(|_| "That folder can't be written to. Pick one in your home folder or on another drive.".to_string())?;
    let _ = std::fs::remove_file(&probe);
    let old = st.data();
    if move_existing && old != new {
        if new.starts_with(&old) {
            return Err("The new folder can't be inside the current data folder.".into());
        }
        for part in ["profiles", "assets", "runtime", "runtime-win", "prefix-proton", "prefix-wine"] {
            let (from, to) = (old.join(part), new.join(part));
            if !from.exists() {
                continue;
            }
            if to.exists() {
                return Err(format!("The new folder already has a {part} folder. Pick an empty folder."));
            }
            if std::fs::rename(&from, &to).is_err() {
                profiles::copy_dir(&from, &to).map_err(|e| format!("Moving {part} failed: {e}"))?;
                std::fs::remove_dir_all(&from).map_err(|e| format!("Moved {part}, but couldn't clean up the old folder: {e}"))?;
            }
        }
    }
    let mut cfg = paths::load_config(&st.config_dir);
    cfg.data_dir = if new == paths::default_data_dir() { None } else { Some(new.clone()) };
    paths::save_config(&st.config_dir, &cfg)?;
    *st.data.lock().unwrap() = new.clone();
    Ok(new.display().to_string())
}

#[tauri::command]
async fn disc_check(path: String) -> disc::CheckResult {
    tauri::async_runtime::spawn_blocking(move || disc::check(std::path::Path::new(&path), (disc::SUPPORTED_SHA256, disc::SUPPORTED_SHA1)))
        .await
        .unwrap_or_else(|e| disc::CheckResult { kind: "read_error".into(), message: e.to_string(), title: None, title_id: None, version: None, sha256: None, size: 0, layout: None })
}

#[derive(Clone, serde::Serialize)]
struct CopyProgress {
    done: u64,
    total: u64,
}

/// Copies the disc image in the background; progress arrives as "disc-copy" events.
#[tauri::command]
async fn disc_install(app: AppHandle, path: String) -> Result<install::Installed, String> {
    let st = app.state::<AppState>();
    let data = st.data();
    let cancel = st.copy_cancel.clone();
    cancel.store(false, Ordering::Relaxed);
    let app2 = app.clone();
    tauri::async_runtime::spawn_blocking(move || {
        install::install(std::path::Path::new(&path), &data, &cancel, |done, total| {
            let _ = app2.emit("disc-copy", CopyProgress { done, total });
        })
    })
    .await
    .map_err(|e| e.to_string())?
}

#[tauri::command]
fn disc_cancel(st: State<AppState>) {
    st.copy_cancel.store(true, Ordering::Relaxed);
}
#[tauri::command]
fn disc_status(st: State<AppState>) -> Option<install::Installed> {
    install::status(&st.data())
}
#[tauri::command]
fn disc_remove(st: State<AppState>) -> Result<(), String> {
    install::remove(&st.data())
}

#[tauri::command]
fn legacy_saves_find() -> Option<legacy::Found> {
    legacy::find()
}
/// Brings settings, HD texture packs and the HD menu video in from the folder an earlier version ran from.
#[tauri::command]
fn legacy_bring_in(st: State<AppState>, path: String, id: String) -> Result<legacy::Brought, String> {
    let data = st.data();
    legacy::bring_in(std::path::Path::new(&path), &profiles::dir(&data, &id)?, &game::runtime_dir(&data, &None))
}

#[tauri::command]
fn legacy_saves_import(st: State<AppState>, id: String) -> Result<usize, String> {
    legacy::import(&profiles::dir(&st.data(), &id)?)
}

/// Copies the game files for this runner into the data folder if they aren't there yet.
fn sync(app: &AppHandle, data: &std::path::Path, runner: &game::Runner) -> Result<(), String> {
    match game::package(app.path().resource_dir().ok(), runner) {
        Some(p) => game::sync_runtime(data, &p, runner).map(|_| ()),
        None if game::runtime_dir(data, runner).join(game::exe(runner)).is_file() => Ok(()),
        // ponytail: the Proton part becomes a download of its own once the updater can fetch and verify one
        None if runner.is_some() => Err("This version of the launcher can't run the game through Proton yet. Pick Native Linux in Launcher settings.".into()),
        None => Err("The game files are missing from the launcher. Download the launcher again.".into()),
    }
}

/// `runner` as the interface sent it, if it's one of the Protons on this system.
fn known(runner: game::Runner) -> Result<game::Runner, String> {
    match &runner {
        Some(id) if !proton::list().iter().any(|p| p.id == *id) => Err("The Proton version picked in Launcher settings isn't installed any more. Pick another one.".into()),
        _ => Ok(runner),
    }
}

#[tauri::command]
async fn protons() -> Vec<proton::Proton> {
    proton::list()
}

#[derive(serde::Serialize)]
struct RuntimeStatus {
    /// its game code is built
    built: bool,
    /// why the game files aren't in the data folder, if they aren't
    problem: Option<String>,
}

#[tauri::command]
async fn runtime_status(app: AppHandle, runner: game::Runner) -> RuntimeStatus {
    let data = app.state::<AppState>().data();
    let busy = app.state::<AppState>().playing.lock().unwrap().is_some();
    tauri::async_runtime::spawn_blocking(move || {
        let problem = if busy { None } else { sync(&app, &data, &runner).err() };
        RuntimeStatus { built: game::code_built(&data, &runner), problem }
    })
    .await
    .unwrap_or_else(|e| RuntimeStatus { built: false, problem: Some(e.to_string()) })
}

/// Builds the game code; progress arrives as "game-prepare" events.
#[tauri::command]
async fn game_prepare(app: AppHandle, id: String, runner: game::Runner) -> Result<(), String> {
    let st = app.state::<AppState>();
    let data = st.data();
    let profile = profiles::dir(&data, &id)?;
    let runner = known(runner)?;
    let cancel = st.build_cancel.clone();
    let app = app.clone(); // `st` still borrows the other one
    tauri::async_runtime::spawn_blocking(move || {
        sync(&app, &data, &runner)?;
        game::prepare(&data, &profile, &runner, &cancel, |p| {
            let _ = app.emit("game-prepare", p);
        })
    })
    .await
    .map_err(|e| e.to_string())?
}

#[tauri::command]
fn game_prepare_cancel(st: State<AppState>) {
    st.build_cancel.store(true, Ordering::Relaxed);
}

/// Starts the game for a profile. When it ends, a "game-exit" event says how (with an explanation if it crashed).
#[tauri::command]
fn game_start(app: AppHandle, id: String, runner: game::Runner, extra_args: Vec<String>, env: Vec<(String, String)>) -> Result<(), String> {
    let st = app.state::<AppState>();
    let data = st.data();
    let runner = known(runner)?;
    for (k, _) in &env {
        if k.is_empty() || !k.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'_') {
            return Err(format!("\"{k}\" isn't a valid variable name."));
        }
    }
    let mut playing = st.playing.lock().unwrap();
    if playing.is_some() {
        return Err("The game is already running.".into());
    }
    let (started, began) = (std::time::Instant::now(), std::time::SystemTime::now());
    let mut child = game::start(&data, &profiles::dir(&data, &id)?, &runner, &extra_args, &env)?;
    *playing = Some(id.clone());
    let (playing, app) = (st.playing.clone(), app.clone());
    std::thread::spawn(move || {
        let exit = match child.wait() {
            Ok(s) => game::finish(&data, &runner, started, began, s),
            Err(e) => game::explain(Some(-1), None, vec![e.to_string()], 0),
        };
        let _ = profiles::add_play_time(&data, &id, exit.minutes);
        *playing.lock().unwrap() = None;
        let _ = app.emit("game-exit", exit);
    });
    Ok(())
}

/// Forgets the built game code so the next build starts from scratch.
#[tauri::command]
fn game_code_reset(st: State<AppState>, runner: game::Runner) -> Result<(), String> {
    let rt = game::runtime_dir(&st.data(), &runner);
    for f in ["WereRabbit_built.txt", "WereRabbit.so", "WereRabbit.dll"] {
        let p = rt.join(f);
        if p.exists() {
            std::fs::remove_file(&p).map_err(|e| format!("Couldn't remove the old game code: {e}"))?;
        }
    }
    let _ = std::fs::remove_dir_all(rt.join("compiler").join("work"));
    Ok(())
}

/// Opens one of the launcher's folders in the file manager. Only these known folders can be opened.
#[tauri::command]
fn open_folder(st: State<AppState>, which: String, id: Option<String>, runner: game::Runner) -> Result<(), String> {
    let data = st.data();
    let rt = game::runtime_dir(&data, &runner);
    let path = match which.as_str() {
        "data" => data.clone(),
        "saves" => profiles::dir(&data, id.as_deref().unwrap_or(""))?.join("hdd"),
        "backups" => profiles::dir(&data, id.as_deref().unwrap_or(""))?.join("backups"),
        "logs" => rt.join("logs"),
        "textures" => rt.join("textures").join("packs"),
        "shaders" => rt.join("shadercache"),
        "captures" => rt.join("captures"),
        _ => return Err("Unknown folder.".into()),
    };
    std::fs::create_dir_all(&path).map_err(|e| format!("Couldn't open the folder: {e}"))?;
    let mut cmd = proton::system_command(if cfg!(windows) { "explorer" } else { "xdg-open" });
    cmd.arg(&path).spawn().map(|_| ()).map_err(|e| format!("Couldn't open the folder: {e}"))
}

#[tauri::command]
fn game_running(st: State<AppState>) -> Option<String> {
    st.playing.lock().unwrap().clone()
}

/// Starts the launcher. A second start only brings the running window to the front.
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            if let Some(w) = app.get_webview_window("main") {
                let _ = w.unminimize();
                let _ = w.show();
                let _ = w.set_focus();
            }
        }))
        .plugin(tauri_plugin_dialog::init())
        .setup(|app| {
            let config_dir = app.path().app_config_dir().unwrap_or_else(|_| PathBuf::from("."));
            let cfg = paths::load_config(&config_dir);
            app.manage(AppState { data: Mutex::new(paths::data_dir(&cfg)), config_dir, copy_cancel: Arc::new(AtomicBool::new(false)), build_cancel: Arc::new(AtomicBool::new(false)), playing: Arc::new(Mutex::new(None)) });
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            paths_info,
            profiles_list,
            profile_create,
            profile_duplicate,
            profile_rename,
            profile_remove,
            profile_set_active,
            game_settings_get,
            game_settings_set,
            game_settings_reset,
            game_keys_set,
            profile_add_play_time,
            folder_info,
            data_dir_set,
            disc_check,
            disc_install,
            disc_cancel,
            disc_status,
            disc_remove,
            legacy_saves_find,
            legacy_saves_import,
            legacy_bring_in,
            protons,
            runtime_status,
            game_prepare,
            game_prepare_cancel,
            game_start,
            game_running,
            game_code_reset,
            open_folder,
        ])
        .run(tauri::generate_context!())
        .expect("error while running the launcher");
}
