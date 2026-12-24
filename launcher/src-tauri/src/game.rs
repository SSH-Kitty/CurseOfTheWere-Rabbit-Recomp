//! Runs our runtime (the recompiled game): builds its game code ahead of time with `--prepare-only`, starts it
//! for a profile with `--data-dir`, watches it, and turns a bad exit into a plain-English explanation.
//!
//! The runtime lives in `<data>/runtime/`, copied there from the launcher package (a packaged AppImage is
//! read-only, and the runtime writes logs, the shader cache and its built game code beside itself). It finds the
//! disc image in `<data>/assets/` through its parent-folder search.

use crate::proton;
use serde::Serialize;
use sha1::Digest;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::{Duration, Instant};

/// What the game runs with: `None` is the build for this system, `Some` a Proton from `proton::list` (Linux only),
/// which runs the Windows build.
pub type Runner = Option<String>;

fn windows_build(runner: &Runner) -> bool {
    cfg!(windows) || runner.is_some()
}

pub fn exe(runner: &Runner) -> &'static str {
    if windows_build(runner) {
        "WereRabbit.exe"
    } else {
        "WereRabbit"
    }
}

/// The folder's name, in the data folder and in the launcher's resources: "runtime", or "runtime-win" for Proton.
fn folder(runner: &Runner) -> &'static str {
    if runner.is_some() {
        "runtime-win"
    } else {
        "runtime"
    }
}

pub fn runtime_dir(data: &Path, runner: &Runner) -> PathBuf {
    data.join(folder(runner))
}

/// The packaged runtime: in `COTWR_RUNTIME_SRC` (development), else in the app's resources.
pub fn package(resources: Option<PathBuf>, runner: &Runner) -> Option<PathBuf> {
    let base = std::env::var_os("COTWR_RUNTIME_SRC").map(PathBuf::from).or(resources)?;
    Some(base.join(folder(runner)).with_extension("zip")).filter(|p| p.is_file())
}

/// Unpacks the packaged runtime into the data folder when it is missing or a different build. What the player has
/// there (logs, shader cache, built game code, texture packs) is left alone.
pub fn sync_runtime(data: &Path, package: &Path, runner: &Runner) -> Result<bool, String> {
    let fail = |e: &dyn std::fmt::Display| format!("Unpacking the game files failed: {e}");
    let dst = runtime_dir(data, runner);
    let mut zip = zip::ZipArchive::new(std::fs::File::open(package).map_err(|e| fail(&e))?).map_err(|e| fail(&e))?;
    // every file's name and checksum: what tells one build from another
    let mut id = sha1::Sha1::new();
    for i in 0..zip.len() {
        let f = zip.by_index(i).map_err(|e| fail(&e))?;
        id.update(format!("{} {:08x}\n", f.name().map_err(|e| fail(&e))?, f.crc32()));
    }
    let id = format!("{:x}", id.finalize());
    // written last, so a copy that was cut short is done again
    let mark = dst.join("package.txt");
    if dst.join(exe(runner)).is_file() && std::fs::read_to_string(&mark).is_ok_and(|m| m == id) {
        return Ok(false);
    }
    let _ = std::fs::remove_file(&mark);
    // an older compiler goes, but not the finished objects in work/: they make a rebuild much faster
    for e in std::fs::read_dir(dst.join("compiler")).into_iter().flatten().flatten() {
        if e.file_name() != "work" {
            let _ = std::fs::remove_dir_all(e.path()).or_else(|_| std::fs::remove_file(e.path()));
        }
    }
    for i in 0..zip.len() {
        let mut f = zip.by_index(i).map_err(|e| fail(&e))?;
        let name = f.enclosed_name().ok_or_else(|| fail(&"unexpected file name"))?;
        let to = dst.join(name);
        if f.is_dir() {
            std::fs::create_dir_all(&to).map_err(|e| fail(&e))?;
            continue;
        }
        std::fs::create_dir_all(to.parent().unwrap_or(&dst)).map_err(|e| fail(&e))?;
        // beside it and renamed: a running program's own file can't be written to
        let tmp = dst.join("unpacking.tmp");
        let mut out = std::fs::File::create(&tmp).map_err(|e| fail(&e))?;
        std::io::copy(&mut f, &mut out).map_err(|e| fail(&e))?;
        #[cfg(unix)]
        if f.unix_mode().is_some_and(|m| m & 0o111 != 0) {
            use std::os::unix::fs::PermissionsExt;
            let _ = out.set_permissions(std::fs::Permissions::from_mode(0o755));
        }
        drop(out);
        std::fs::rename(&tmp, &to).map_err(|e| fail(&e))?;
    }
    // texture packs and the menu video are shared with the Linux build
    #[cfg(unix)]
    if runner.is_some() {
        let _ = std::fs::create_dir_all(data.join("runtime").join("textures"));
        let _ = std::os::unix::fs::symlink("../runtime/textures", dst.join("textures"));
    }
    std::fs::write(&mark, id).map_err(|e| fail(&e))?;
    Ok(true)
}

/// True when the game code was built (the runtime's own stamp file is present).
pub fn code_built(data: &Path, runner: &Runner) -> bool {
    let rt = runtime_dir(data, runner);
    rt.join(if windows_build(runner) {
        "WereRabbit.dll"
    } else {
        "WereRabbit.so"
    })
    .is_file()
        && rt.join("WereRabbit_built.txt").is_file()
}

/// The command that starts the runtime for a profile, through Proton if asked.
fn command(data: &Path, profile: &Path, runner: &Runner) -> Result<Command, String> {
    let rt = runtime_dir(data, runner);
    let exe = rt.join(exe(runner));
    if !exe.is_file() {
        return Err("The game files aren't in the data folder yet. Finish setup first.".into());
    }
    let _ = std::fs::create_dir_all(rt.join("logs"));
    let mut cmd = match runner {
        Some(id) => proton::command(id, &exe, data)?,
        None => proton::system_command(&exe),
    };
    cmd.current_dir(&rt)
        .arg("--data-dir")
        .arg(game_path(profile, runner))
        .stdin(Stdio::null())
        .stdout(Stdio::null());
    // Proton and umu say there what went wrong when the game doesn't even start
    match std::fs::File::create(rt.join("logs").join("proton.log")) {
        Ok(f) if runner.is_some() => cmd.stderr(f),
        _ => cmd.stderr(Stdio::null()),
    };
    Ok(cmd)
}

fn game_path(p: &Path, runner: &Runner) -> std::ffi::OsString {
    if runner.is_some() {
        proton::windows_path(p).into()
    } else {
        p.into()
    }
}

#[derive(Clone, Serialize, Debug, PartialEq)]
#[serde(rename_all = "camelCase")]
pub struct Prepare {
    pub stage: String,
    pub permille: u32,
    pub files_done: u32,
    pub files_total: u32,
    pub minutes_left: i64,
}

/// What the runtime printed while building its code.
#[derive(Default)]
struct Report {
    done: bool,
    failed: Option<String>,
    log: Vec<String>,
}

impl Report {
    fn line(&mut self, line: &str) -> Option<Prepare> {
        let (word, rest) = line.trim_end().split_once(' ')?;
        match word {
            "progress" => {
                let f: Vec<&str> = rest.split(' ').collect();
                return (f.len() >= 5).then(|| Prepare {
                    stage: f[0].to_string(),
                    permille: f[1].parse().unwrap_or(0),
                    files_done: f[2].parse().unwrap_or(0),
                    files_total: f[3].parse().unwrap_or(0),
                    minutes_left: f[4].parse().unwrap_or(-1),
                });
            }
            "failed" => self.failed = Some(rest.to_string()),
            "log" => self.log.push(rest.to_string()),
            "done" => self.done = true,
            _ => {}
        }
        None
    }
}

/// Builds the game code; `on` gets its progress. The runtime reports through a file, because Proton doesn't pass a
/// program's output on; creating `<file>.cancel` stops it. The caller clears `cancel` before it starts.
pub fn prepare(
    data: &Path,
    profile: &Path,
    runner: &Runner,
    cancel: &AtomicBool,
    on: impl Fn(Prepare),
) -> Result<(), String> {
    let mut cmd = command(data, profile, runner)?;
    let status = runtime_dir(data, runner).join("logs").join("prepare.txt");
    let stop = status.with_extension("txt.cancel");
    let _ = std::fs::remove_file(&stop);
    std::fs::write(&status, "").map_err(|e| format!("The data folder can't be written to: {e}"))?;
    cmd.arg("--prepare-only")
        .arg("--status-file")
        .arg(game_path(&status, runner));
    let mut child = cmd
        .spawn()
        .map_err(|e| format!("The game couldn't be started to build its code: {e}"))?;
    let (mut report, mut read, mut cancelled_at) = (Report::default(), 0, None::<Instant>);
    loop {
        // asked before reading, so what it printed last is never missed
        let ended = match child.try_wait() {
            Ok(s) => s.is_some(),
            Err(e) => {
                let _ = child.kill();
                let _ = child.wait();
                return Err(e.to_string());
            }
        };
        let bytes = std::fs::read(&status).unwrap_or_default();
        // whole lines only; the runtime empties the file when it starts
        read = read.min(bytes.len());
        if let Some(end) = bytes[read..].iter().rposition(|&b| b == b'\n') {
            for line in String::from_utf8_lossy(&bytes[read..read + end]).lines() {
                if let Some(p) = report.line(line) {
                    on(p);
                }
            }
            read += end + 1;
        }
        if ended {
            break;
        }
        if cancel.load(Ordering::Relaxed) {
            let _ = std::fs::write(&stop, "");
            // it stops by itself within a second; one that doesn't is hung, and is ended
            if cancelled_at.get_or_insert_with(Instant::now).elapsed() > Duration::from_secs(15) {
                let _ = child.kill();
            }
        }
        std::thread::sleep(Duration::from_millis(200));
    }
    let _ = std::fs::remove_file(&stop);
    match report.failed {
        Some(f) if f == "cancelled" => return Err(f),
        None if report.done => return Ok(()),
        None if cancel.load(Ordering::Relaxed) => return Err("cancelled".into()),
        _ => {}
    }
    let mut msg = report
        .failed
        .unwrap_or_else(|| "Preparing the game stopped unexpectedly.".into());
    if report.log.is_empty() && runner.is_some() {
        report.log = tail(&status.with_file_name("proton.log"));
    }
    if !report.log.is_empty() {
        msg += &format!("\n\nThe last lines of the log:\n{}", report.log.join("\n"));
    }
    Err(msg)
}

/// What a run of the game ended with, explained.
#[derive(Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Exit {
    pub ok: bool,
    pub minutes: u64,
    /// "Exit code 1", "Signal 11 (SIGSEGV)"...
    pub code: String,
    pub title: String,
    pub what: String,
    pub fix: String,
    pub log: Vec<String>,
}

/// The newest game log: wererabbit.log in releases, wererabbit_NNN.log in development builds.
pub fn newest_log(data: &Path, runner: &Runner) -> Option<PathBuf> {
    std::fs::read_dir(runtime_dir(data, runner).join("logs"))
        .ok()?
        .flatten()
        .filter(|e| {
            let n = e.file_name().to_string_lossy().to_string();
            n.starts_with("wererabbit") && n.ends_with(".log")
        })
        .max_by_key(|e| e.metadata().and_then(|m| m.modified()).ok())
        .map(|e| e.path())
}

/// The last lines of a log.
fn tail(path: &Path) -> Vec<String> {
    let bytes = std::fs::read(path).unwrap_or_default();
    let text = String::from_utf8_lossy(&bytes);
    let lines: Vec<&str> = text.lines().collect();
    lines[lines.len().saturating_sub(12)..]
        .iter()
        .map(|s| s.to_string())
        .collect()
}

/// Turns an exit into words. `code` is the exit code, `signal` the signal that ended it (Linux).
pub fn explain(code: Option<i32>, signal: Option<i32>, log: Vec<String>, minutes: u64) -> Exit {
    let all = log.join("\n");
    let has = |s: &str| all.contains(s);
    let mk = |code: String, title: &str, what: &str, fix: &str| Exit {
        ok: false,
        minutes,
        code,
        title: title.into(),
        what: what.into(),
        fix: fix.into(),
        log: log.clone(),
    };
    if code == Some(0) && signal.is_none() {
        return Exit {
            ok: true,
            minutes,
            code: "Exit code 0".into(),
            title: String::new(),
            what: String::new(),
            fix: String::new(),
            log: vec![],
        };
    }
    if let Some(sig) = signal {
        let name = match sig {
            11 => "SIGSEGV",
            7 => "SIGBUS",
            8 => "SIGFPE",
            4 => "SIGILL",
            6 => "SIGABRT",
            9 => "SIGKILL",
            15 => "SIGTERM",
            _ => "",
        };
        let code = if name.is_empty() {
            format!("Signal {sig}")
        } else {
            format!("Signal {sig} ({name})")
        };
        return match sig {
            9 | 15 => mk(code, "The game was closed from outside", "Something outside the game ended it, for example the system ran out of memory or the process was killed.", "Start the game again. If it keeps happening, check that other programs aren't using all the memory."),
            _ => mk(code, "The game crashed while running", "The game hit an error it couldn't recover from. This is usually a bug in the port, not a problem with your PC.", "Start the game again; your last save is safe. If it keeps happening at the same place, report it with the details below so it can be fixed."),
        };
    }
    let c = code.unwrap_or(-1);
    let code_text = if c as u32 >= 0xC000_0000 {
        format!("Exit code 0x{:08X}", c as u32)
    } else {
        format!("Exit code {c}")
    };
    match () {
        _ if c as u32 == 0xC000_0005 => mk(code_text, "The game crashed while running", "The game tried to use memory it shouldn't (an access violation). This is usually a bug in the port.", "Start the game again; your last save is safe. If it keeps happening, report it with the details below."),
        _ if c as u32 == 0xC000_0135 => mk(code_text, "A required file is missing", "A library the game needs wasn't found next to it.", "Reinstall the launcher, then start the game again."),
        _ if has("could not be started") || has("renderer init failed") => mk(code_text, "The graphics renderer could not be started", "Your graphics card or its driver couldn't start the renderer the game is set to use.", "Update your graphics driver. On Windows you can also pick Direct3D 12 or 11 under Configure > Display > Renderer."),
        _ if has("lost the GPU") => mk(code_text, "The graphics driver reset", "The graphics driver stopped responding while the game was running.", "Update your graphics driver, or lower the render scale and texture filtering in Configure."),
        _ if has("needs clang") => mk(code_text, "The compiler is missing", "The game's code couldn't be built because the compiler wasn't found.", "Reinstall the launcher, then start the game again."),
        _ if has("free space") => mk(code_text, "Not enough free space", "Building the game's code needs about 1 GB of free space in the data folder.", "Free some space, or move the data folder in Launcher settings."),
        _ if has("Put the game in the assets folder") => mk(code_text, "The disc image wasn't found", "The game couldn't find your disc image.", "Add it again on the Install page."),
        _ if has("Game code") || has("could not be loaded") => mk(code_text, "The game's code couldn't be loaded", "The built game code is missing or doesn't match this version.", "Use Rebuild game code in Launcher settings, then start the game again."),
        _ if has("SDL failed") || has("window:") => mk(code_text, "The game window couldn't be opened", "The game couldn't open its window on this desktop.", "Make sure your graphics driver is installed and up to date."),
        _ => mk(code_text, "The game closed with an error", "The game stopped and reported an error. The log lines below show what it was doing.", "Start the game again. If it keeps happening, report it with the details below."),
    }
}

/// Starts the game for a profile. `extra_args` and `env` come from the Developer page and are passed as they are,
/// never through a shell.
pub fn start(
    data: &Path,
    profile: &Path,
    runner: &Runner,
    extra_args: &[String],
    env: &[(String, String)],
) -> Result<Child, String> {
    let mut cmd = command(data, profile, runner)?;
    cmd.args(extra_args).envs(env.iter().map(|(k, v)| (k, v)));
    cmd.spawn().map_err(|e| format!("The game couldn't be started: {e}"))
}

/// How a run that started at `started` ended.
pub fn finish(
    data: &Path,
    runner: &Runner,
    started: Instant,
    began: std::time::SystemTime,
    status: std::process::ExitStatus,
) -> Exit {
    let minutes = (started.elapsed().as_secs() + 30) / 60;
    #[cfg(unix)]
    let signal = std::os::unix::process::ExitStatusExt::signal(&status);
    #[cfg(not(unix))]
    let signal = None;
    // Wine keeps only the low byte of a Windows exit code: 5 is an access violation, 0x35 a missing DLL
    let code = match status.code() {
        Some(5) if runner.is_some() => Some(0xC000_0005u32 as i32),
        Some(0x35) if runner.is_some() => Some(0xC000_0135u32 as i32),
        c => c,
    };
    // this run's own log; one from before means the game never got that far
    let log = newest_log(data, runner).filter(|p| p.metadata().and_then(|m| m.modified()).is_ok_and(|t| t >= began));
    let log = match log {
        None if runner.is_some() => Some(runtime_dir(data, runner).join("logs").join("proton.log")),
        l => l,
    };
    explain(code, signal, log.map(|p| tail(&p)).unwrap_or_default(), minutes)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn reads_the_build_report() {
        let mut r = Report::default();
        let p = r.line("progress compile 971 63 65 0").unwrap();
        assert_eq!(
            (
                p.stage.as_str(),
                p.permille,
                p.files_done,
                p.files_total,
                p.minutes_left
            ),
            ("compile", 971, 63, 65, 0)
        );
        assert!(r.line("progress compile 9").is_none() && r.line("garbage").is_none());
        r.line("failed The disc\r");
        r.line("done ok");
        assert!(r.done && r.failed.as_deref() == Some("The disc"));
    }
    #[test]
    fn explanations() {
        assert!(explain(Some(0), None, vec![], 3).ok);
        let e = explain(None, Some(11), vec!["error: signal 11 at 0x1".into()], 1);
        assert_eq!(e.code, "Signal 11 (SIGSEGV)");
        assert!(!e.ok && e.title.contains("crashed"));
        let e = explain(
            Some(1),
            None,
            vec!["error: Renderer: Vulkan could not be started".into()],
            0,
        );
        assert!(e.title.contains("renderer"));
        let e = explain(Some(0xC0000005u32 as i32), None, vec![], 0);
        assert_eq!(e.code, "Exit code 0xC0000005");
    }
}

#[cfg(test)]
mod real {
    use super::*;
    /// End to end with the real runtime and disc (minutes; opens the game window for ~20 s):
    /// `COTWR_RUNTIME_SRC=$PWD COTWR_ISO=<iso> cargo test real_play -- --ignored --nocapture`
    /// With `COTWR_PROTON=<folder>` (or `wine`) it runs the Windows build.
    #[test]
    #[ignore]
    fn real_play() {
        let runner: Runner = std::env::var("COTWR_PROTON").ok();
        // not /tmp: Proton's container has its own
        let t = tempfile::tempdir_in(env!("CARGO_MANIFEST_DIR").to_string() + "/target").unwrap();
        let data = t.path();
        let pkg = package(None, &runner).expect("set COTWR_RUNTIME_SRC");
        assert!(sync_runtime(data, &pkg, &runner).unwrap(), "first sync copies");
        assert!(
            !sync_runtime(data, &pkg, &runner).unwrap(),
            "second sync has nothing to do"
        );
        std::fs::create_dir_all(data.join("assets")).unwrap();
        #[cfg(unix)]
        std::os::unix::fs::symlink(std::env::var("COTWR_ISO").unwrap(), data.join("assets/game.iso")).unwrap();
        let profile = data.join("profiles/0123456789");
        std::fs::create_dir_all(profile.join("hdd")).unwrap();
        // stop it once, early on
        let cancel = AtomicBool::new(false);
        let r = prepare(data, &profile, &runner, &cancel, |p| {
            if p.files_done > 0 {
                cancel.store(true, Ordering::Relaxed)
            }
        });
        assert_eq!(r, Err("cancelled".to_string()));
        println!("cancelled");
        let t0 = Instant::now();
        cancel.store(false, Ordering::Relaxed);
        let last = std::sync::Mutex::new(String::new());
        prepare(data, &profile, &runner, &cancel, |p| {
            *last.lock().unwrap() = format!("{p:?}")
        })
        .unwrap();
        println!("built in {:?}, last progress: {}", t0.elapsed(), last.lock().unwrap());
        assert!(code_built(data, &runner));
        let began = std::time::SystemTime::now();
        let mut child = start(data, &profile, &runner, &[], &[]).unwrap();
        std::thread::sleep(Duration::from_secs(20));
        let log = newest_log(data, &runner).unwrap();
        println!("log tail:\n{}", tail(&log).join("\n"));
        assert!(child.try_wait().unwrap().is_none(), "game still running after 20 s");
        // only our own copy of the game, found by its folder
        assert!(Command::new("pkill")
            .arg("-KILL")
            .arg("-f")
            .arg(format!("{}.*WereRabbit", data.display()))
            .status()
            .is_ok());
        let _ = Command::new("pkill")
            .arg("-KILL")
            .arg("-f")
            .arg("profiles.0123456789")
            .status();
        let st = child.wait().unwrap();
        let e = finish(data, &runner, t0, began, st);
        println!("explained: {} / {}", e.code, e.title);
    }
}
