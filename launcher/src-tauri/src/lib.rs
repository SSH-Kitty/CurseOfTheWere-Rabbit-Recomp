mod backups;
mod disc;
mod game;
mod install;
mod legacy;
mod paths;
mod profiles;
mod proton;
mod settings;

use serde_json::Value;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex, MutexGuard};
use tauri::{AppHandle, Emitter, Manager, State};

/// The data folder in use (it can be changed during setup).
struct AppState {
    data: Mutex<PathBuf>,
    config_dir: PathBuf,
    copy_cancel: Arc<AtomicBool>,
    build_cancel: Arc<AtomicBool>,
    /// The profile the game is running for, while it runs.
    playing: Arc<Mutex<Option<String>>>,
    /// The job that changes files in the data folder right now ("building the game code"): one at a time, and none
    /// while the game runs.
    job: Arc<Mutex<Option<&'static str>>>,
}

/// A lock that still opens after a panic elsewhere; what it guards stays usable.
fn lock<T>(m: &Mutex<T>) -> MutexGuard<'_, T> {
    m.lock().unwrap_or_else(|e| e.into_inner())
}

/// A running job; it ends when this is dropped.
struct Job(Arc<Mutex<Option<&'static str>>>);

impl Drop for Job {
    fn drop(&mut self) {
        *lock(&self.0) = None;
    }
}

impl AppState {
    fn data(&self) -> PathBuf {
        lock(&self.data).clone()
    }

    /// Starts the job `what`, unless the game or another job is running.
    fn begin(&self, what: &'static str) -> Result<Job, String> {
        // the same order as game_start: playing, then job
        let playing = lock(&self.playing);
        if playing.is_some() {
            return Err("Close the game first.".into());
        }
        let mut job = lock(&self.job);
        if let Some(j) = *job {
            return Err(format!("Wait until the launcher has finished {j}."));
        }
        *job = Some(what);
        Ok(Job(self.job.clone()))
    }
}

/// Runs file work off the main thread: commands that aren't async run on it, and the window freezes meanwhile.
async fn blocking<T: Send + 'static>(f: impl FnOnce() -> Result<T, String> + Send + 'static) -> Result<T, String> {
    tauri::async_runtime::spawn_blocking(f)
        .await
        .map_err(|e| e.to_string())?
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
async fn profile_duplicate(app: AppHandle, id: String, name: String) -> Result<profiles::ProfileInfo, String> {
    let st = app.state::<AppState>();
    let (job, data) = (st.begin("copying a profile")?, st.data());
    blocking(move || {
        let _job = job;
        profiles::duplicate(&data, &id, &name)
    })
    .await
}
#[tauri::command]
fn profile_rename(st: State<AppState>, id: String, name: String) -> Result<(), String> {
    profiles::rename(&st.data(), &id, &name)
}
#[tauri::command]
async fn profile_remove(app: AppHandle, id: String) -> Result<(), String> {
    let st = app.state::<AppState>();
    let (job, data) = (st.begin("removing a profile")?, st.data());
    blocking(move || {
        let _job = job;
        profiles::remove(&data, &id)
    })
    .await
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
    FolderInfo {
        has_data: p.join("profiles").exists() || p.join("assets").exists(),
        free_text: install::gb(free),
        free,
        path,
    }
}

/// Uses another data folder. With `move_existing`, profiles, the disc image and the runtime move along.
#[tauri::command]
async fn data_dir_set(app: AppHandle, path: String, move_existing: bool) -> Result<String, String> {
    let st = app.state::<AppState>();
    let (job, old, config_dir) = (st.begin("moving the data folder")?, st.data(), st.config_dir.clone());
    // the job lasts until the new folder is in use, so the game can't start from the old one in between
    let (new, _job) =
        blocking(move || move_data(&old, Path::new(path.trim()), move_existing, &config_dir).map(|n| (n, job))).await?;
    *lock(&st.data) = new.clone();
    Ok(new.display().to_string())
}

const DATA_PARTS: [&str; 6] = [
    "profiles",
    "assets",
    "runtime",
    "runtime-win",
    "prefix-proton",
    "prefix-wine",
];

/// Switches to the data folder `new`, moving the parts of `old` there with `move_existing`. All or nothing: when
/// one part can't be moved, the ones already moved go back, and the old folder stays in use.
fn move_data(old: &Path, new: &Path, move_existing: bool, config_dir: &Path) -> Result<PathBuf, String> {
    if !new.is_absolute() {
        return Err("Pick a full folder path.".into());
    }
    std::fs::create_dir_all(new).map_err(|e| format!("That folder can't be created: {e}"))?;
    let probe = new.join(".cotwr-write-test");
    std::fs::write(&probe, b"ok").map_err(|_| {
        "That folder can't be written to. Pick one in your home folder or on another drive.".to_string()
    })?;
    let _ = std::fs::remove_file(&probe);
    // compared as real paths, so a link or ".." can't hide that it's the same folder or one inside it
    let new = std::fs::canonicalize(new).unwrap_or_else(|_| new.to_path_buf());
    let old_real = std::fs::canonicalize(old).unwrap_or_else(|_| old.to_path_buf());
    let mut moved: Vec<(PathBuf, PathBuf, bool)> = vec![];
    let undo = |moved: &[(PathBuf, PathBuf, bool)]| {
        for (from, to, renamed) in moved.iter().rev() {
            let _ = if *renamed {
                std::fs::rename(to, from)
            } else {
                std::fs::remove_dir_all(to)
            };
        }
    };
    if move_existing && old_real != new {
        if new.starts_with(&old_real) {
            return Err("The new folder can't be inside the current data folder.".into());
        }
        if let Some(part) = DATA_PARTS
            .iter()
            .find(|p| old.join(p).exists() && new.join(p).symlink_metadata().is_ok())
        {
            return Err(format!(
                "The new folder already has a {part} folder. Pick an empty folder."
            ));
        }
        for part in DATA_PARTS {
            let (from, to) = (old.join(part), new.join(part));
            if !from.exists() {
                continue;
            }
            if std::fs::rename(&from, &to).is_ok() {
                moved.push((from, to, true));
                continue;
            }
            // another drive: copied now, and the old copy removed only once everything is across
            if let Err(e) = profiles::copy_dir_keep_links(&from, &to) {
                let _ = std::fs::remove_dir_all(&to);
                undo(&moved);
                return Err(format!("Moving {part} failed, so nothing was moved: {e}"));
            }
            moved.push((from, to, false));
        }
    }
    let mut cfg = paths::load_config(config_dir);
    let default = paths::default_data_dir();
    cfg.data_dir = if new == std::fs::canonicalize(&default).unwrap_or(default) {
        None
    } else {
        Some(new.clone())
    };
    if let Err(e) = paths::save_config(config_dir, &cfg) {
        undo(&moved);
        return Err(e);
    }
    for (from, _, renamed) in &moved {
        if !renamed {
            // ponytail: a failure here only leaves a second copy behind in the old folder
            let _ = std::fs::remove_dir_all(from);
        }
    }
    Ok(new)
}

#[tauri::command]
async fn disc_check(path: String) -> disc::CheckResult {
    tauri::async_runtime::spawn_blocking(move || {
        disc::check(
            std::path::Path::new(&path),
            (disc::SUPPORTED_SHA256, disc::SUPPORTED_SHA1),
        )
    })
    .await
    .unwrap_or_else(|e| disc::CheckResult {
        kind: "read_error".into(),
        message: e.to_string(),
        title: None,
        title_id: None,
        version: None,
        sha256: None,
        size: 0,
        layout: None,
    })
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
    let (job, data) = (st.begin("copying the disc image")?, st.data());
    let cancel = st.copy_cancel.clone();
    cancel.store(false, Ordering::Relaxed);
    let app2 = app.clone();
    blocking(move || {
        let _job = job;
        install::install(Path::new(&path), &data, &cancel, |done, total| {
            let _ = app2.emit("disc-copy", CopyProgress { done, total });
        })
    })
    .await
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
    let _job = st.begin("removing the disc image")?;
    install::remove(&st.data())
}

#[tauri::command]
fn legacy_saves_find() -> Option<legacy::Found> {
    legacy::find()
}
/// Brings settings, HD texture packs and the HD menu video in from the folder an earlier version ran from.
#[tauri::command]
async fn legacy_bring_in(app: AppHandle, path: String, id: String) -> Result<legacy::Brought, String> {
    let st = app.state::<AppState>();
    let (job, data) = (st.begin("bringing in the earlier files")?, st.data());
    blocking(move || {
        let _job = job;
        legacy::bring_in(
            Path::new(&path),
            &profiles::dir(&data, &id)?,
            &game::runtime_dir(&data, &None),
        )
    })
    .await
}

#[tauri::command]
async fn legacy_saves_import(app: AppHandle, id: String) -> Result<usize, String> {
    let st = app.state::<AppState>();
    let (job, data) = (st.begin("bringing in the earlier saves")?, st.data());
    blocking(move || {
        let _job = job;
        legacy::import(&profiles::dir(&data, &id)?)
    })
    .await
}

/// Copies the game files for this runner into the data folder if they aren't there yet.
fn sync(app: &AppHandle, data: &Path, runner: &game::Runner) -> Result<(), String> {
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
        Some(id) if !proton::list().iter().any(|p| p.id == *id) => {
            Err("The Proton version picked in Launcher settings isn't installed any more. Pick another one.".into())
        }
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
    let st = app.state::<AppState>();
    let data = st.data();
    // while the game or a job runs, the files are left as they are
    let job = st.begin("unpacking the game files").ok();
    tauri::async_runtime::spawn_blocking(move || {
        let problem = if job.is_some() {
            sync(&app, &data, &runner).err()
        } else {
            None
        };
        drop(job);
        RuntimeStatus {
            built: game::code_built(&data, &runner),
            problem,
        }
    })
    .await
    .unwrap_or_else(|e| RuntimeStatus {
        built: false,
        problem: Some(e.to_string()),
    })
}

/// Builds the game code; progress arrives as "game-prepare" events.
#[tauri::command]
async fn game_prepare(app: AppHandle, id: String, runner: game::Runner) -> Result<(), String> {
    let st = app.state::<AppState>();
    let data = st.data();
    let profile = profiles::dir(&data, &id)?;
    let runner = blocking(move || known(runner)).await?;
    let job = st.begin("building the game code")?;
    let cancel = st.build_cancel.clone();
    // before the unpacking, so a cancel pressed during it counts
    cancel.store(false, Ordering::Relaxed);
    let app = app.clone(); // `st` still borrows the other one
    blocking(move || {
        let _job = job;
        sync(&app, &data, &runner)?;
        if cancel.load(Ordering::Relaxed) {
            return Err("cancelled".into());
        }
        game::prepare(&data, &profile, &runner, &cancel, |p| {
            let _ = app.emit("game-prepare", p);
        })
    })
    .await
}

#[tauri::command]
fn game_prepare_cancel(st: State<AppState>) {
    st.build_cancel.store(true, Ordering::Relaxed);
}

/// Starts the game for a profile. When it ends, a "game-exit" event says how (with an explanation if it crashed).
#[tauri::command]
async fn game_start(
    app: AppHandle,
    id: String,
    runner: game::Runner,
    extra_args: Vec<String>,
    env: Vec<(String, String)>,
) -> Result<(), String> {
    blocking(move || start_game(app, id, runner, extra_args, env)).await
}

fn start_game(
    app: AppHandle,
    id: String,
    runner: game::Runner,
    extra_args: Vec<String>,
    env: Vec<(String, String)>,
) -> Result<(), String> {
    let st = app.state::<AppState>();
    let data = st.data();
    let runner = known(runner)?;
    // the Developer page's extras go to the game as they are (no shell); only their size is limited
    if extra_args.len() > 64
        || env.len() > 64
        || extra_args
            .iter()
            .chain(env.iter().map(|(_, v)| v))
            .any(|a| a.len() > 4096 || a.contains('\0'))
    {
        return Err("There are too many or too long extra arguments or variables on the Developer page.".into());
    }
    // the launcher sets these itself
    if let Some(a) = extra_args
        .iter()
        .find(|a| ["--data-dir", "--status-file", "--prepare-only"].contains(&a.as_str()))
    {
        return Err(format!(
            "{a} is set by the launcher. Remove it from the extra arguments."
        ));
    }
    for (k, _) in &env {
        if k.is_empty() || k.len() > 128 || !k.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'_') {
            return Err(format!("\"{k}\" isn't a valid variable name."));
        }
    }
    let mut playing = lock(&st.playing);
    if playing.is_some() {
        return Err("The game is already running.".into());
    }
    if let Some(j) = *lock(&st.job) {
        return Err(format!("Wait until the launcher has finished {j}."));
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
        *lock(&playing) = None;
        let _ = app.emit("game-exit", exit);
    });
    Ok(())
}

/// Forgets the built game code so the next build starts from scratch.
#[tauri::command]
async fn game_code_reset(app: AppHandle, runner: game::Runner) -> Result<(), String> {
    let st = app.state::<AppState>();
    let (job, rt) = (
        st.begin("resetting the game code")?,
        game::runtime_dir(&st.data(), &runner),
    );
    blocking(move || {
        let _job = job;
        for f in ["WereRabbit_built.txt", "WereRabbit.so", "WereRabbit.dll"] {
            let p = rt.join(f);
            if p.exists() {
                std::fs::remove_file(&p).map_err(|e| format!("Couldn't remove the old game code: {e}"))?;
            }
        }
        let _ = std::fs::remove_dir_all(rt.join("compiler").join("work"));
        Ok(())
    })
    .await
}

#[tauri::command]
async fn backups_list(app: AppHandle, id: String) -> Result<Vec<backups::Backup>, String> {
    let dir = profiles::dir(&app.state::<AppState>().data(), &id)?;
    blocking(move || Ok(backups::list(&dir))).await
}
#[tauri::command]
async fn backup_restore(app: AppHandle, id: String, name: String) -> Result<(), String> {
    // saves can't change under a running game
    let st = app.state::<AppState>();
    let _job = st.begin("restoring the saves")?;
    backups::restore(&profiles::dir(&st.data(), &id)?, &name)
}
/// Saves a backup (or with no `name`, the current saves) as a zip at `dest`, a path the player picked.
#[tauri::command]
async fn backup_export(app: AppHandle, id: String, name: Option<String>, dest: String) -> Result<(), String> {
    let st = app.state::<AppState>();
    let data = st.data();
    let pname = profiles::list(&data)?
        .profiles
        .into_iter()
        .find(|p| p.id == id)
        .map(|p| p.name)
        .unwrap_or_default();
    backups::export(&profiles::dir(&data, &id)?, &pname, name.as_deref(), Path::new(&dest))
}
#[tauri::command]
async fn backup_import(app: AppHandle, id: String, path: String) -> Result<usize, String> {
    let st = app.state::<AppState>();
    let _job = st.begin("restoring the saves")?;
    backups::import(&profiles::dir(&st.data(), &id)?, Path::new(&path))
}

/// This project's pages: the repository itself, or a page under it (not another repository whose name starts the same).
fn project_url(url: &str) -> bool {
    url.strip_prefix("https://github.com/SSH-Kitty/CurseOfTheWere-Rabbit-Recomp")
        .is_some_and(|rest| rest.is_empty() || rest.starts_with(['/', '?', '#']))
}

/// Opens a link or folder with the desktop's own program, and waits for that in the background so it doesn't linger.
fn open_with_system(what: &std::ffi::OsStr) -> std::io::Result<()> {
    let mut child = proton::system_command(if cfg!(windows) { "explorer" } else { "xdg-open" })
        .arg(what)
        .spawn()?;
    std::thread::spawn(move || child.wait());
    Ok(())
}

/// Opens a web page in the browser. Only this project's pages.
#[tauri::command]
fn open_url(url: String) -> Result<(), String> {
    if !project_url(&url) {
        return Err("That link can't be opened.".into());
    }
    open_with_system(url.as_ref()).map_err(|e| format!("Couldn't open the browser: {e}"))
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
    open_with_system(path.as_os_str()).map_err(|e| format!("Couldn't open the folder: {e}"))
}

#[tauri::command]
fn game_running(st: State<AppState>) -> Option<String> {
    lock(&st.playing).clone()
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
            app.manage(AppState {
                data: Mutex::new(paths::data_dir(&cfg)),
                config_dir,
                copy_cancel: Arc::new(AtomicBool::new(false)),
                build_cancel: Arc::new(AtomicBool::new(false)),
                playing: Arc::new(Mutex::new(None)),
                job: Arc::new(Mutex::new(None)),
            });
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
            open_url,
            backups_list,
            backup_restore,
            backup_export,
            backup_import,
        ])
        .run(tauri::generate_context!())
        .expect("error while running the launcher");
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_project_links() {
        assert!(project_url("https://github.com/SSH-Kitty/CurseOfTheWere-Rabbit-Recomp"));
        assert!(project_url(
            "https://github.com/SSH-Kitty/CurseOfTheWere-Rabbit-Recomp/releases/tag/v1.2"
        ));
        assert!(!project_url(
            "https://github.com/SSH-Kitty/CurseOfTheWere-Rabbit-Recomp-evil/x"
        ));
        assert!(!project_url(
            "https://github.com/SSH-Kitty/CurseOfTheWere-Rabbit-Recomp.evil.com"
        ));
        assert!(!project_url("file:///etc/passwd"));
    }

    #[test]
    fn jobs_exclude_each_other_and_the_game() {
        let st = AppState {
            data: Mutex::new(PathBuf::new()),
            config_dir: PathBuf::new(),
            copy_cancel: Default::default(),
            build_cancel: Default::default(),
            playing: Default::default(),
            job: Default::default(),
        };
        let j = st.begin("copying").unwrap();
        assert!(st.begin("building").err().unwrap().contains("copying"));
        drop(j);
        let j = st.begin("building").unwrap();
        drop(j);
        *lock(&st.playing) = Some("p".into());
        assert!(st.begin("restoring").is_err());
    }

    #[test]
    fn moving_the_data_folder() {
        let t = tempfile::tempdir().unwrap();
        let (old, new, cfg) = (t.path().join("old"), t.path().join("new"), t.path().join("cfg"));
        std::fs::create_dir_all(old.join("profiles/abcdef/hdd")).unwrap();
        std::fs::write(old.join("profiles/abcdef/hdd/save"), b"x").unwrap();
        std::fs::create_dir_all(old.join("prefix-wine")).unwrap();
        #[cfg(unix)]
        std::os::unix::fs::symlink("/", old.join("prefix-wine/z:")).unwrap();
        assert!(
            move_data(&old, &old.join("inner"), true, &cfg).is_err(),
            "not into itself"
        );
        std::fs::create_dir_all(new.join("assets")).unwrap();
        std::fs::create_dir_all(old.join("assets")).unwrap();
        assert!(move_data(&old, &new, true, &cfg).is_err(), "not over an existing part");
        assert!(old.join("profiles/abcdef/hdd/save").is_file(), "and then nothing moved");
        std::fs::remove_dir(new.join("assets")).unwrap();
        let got = move_data(&old, &new, true, &cfg).unwrap();
        assert_eq!(got, std::fs::canonicalize(&new).unwrap());
        assert!(new.join("profiles/abcdef/hdd/save").is_file() && !old.join("profiles").exists());
        #[cfg(unix)]
        assert!(new
            .join("prefix-wine/z:")
            .symlink_metadata()
            .unwrap()
            .file_type()
            .is_symlink());
        assert_eq!(paths::load_config(&cfg).data_dir, Some(got));
    }
}
