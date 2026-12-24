//! Linux: finds the Proton versions installed, and puts together the command that runs the Windows build of the
//! game through one of them (with umu-run when it's there, plain Wine as the last resort).

use serde::Serialize;
use std::ffi::OsString;
use std::path::{Path, PathBuf};
use std::process::Command;

#[derive(Serialize, Clone, Debug, PartialEq)]
pub struct Proton {
    /// its folder, or "wine"
    pub id: String,
    pub name: String,
}

fn home() -> PathBuf {
    std::env::var_os("HOME").map(PathBuf::from).unwrap_or_default()
}

pub fn on_path(name: &str) -> Option<PathBuf> {
    std::env::split_paths(&std::env::var_os("PATH")?)
        .map(|d| d.join(name))
        .find(|p| p.is_file())
}

/// Every Proton found, best first: the newest GE-Proton, then proton-cachyos, the others, system Wine.
pub fn list() -> Vec<Proton> {
    if cfg!(windows) {
        return vec![];
    }
    let h = home();
    let steam = [
        ".local/share/Steam",
        ".steam/root",
        ".steam/steam",
        ".var/app/com.valvesoftware.Steam/data/Steam",
    ]
    .map(|s| h.join(s));
    let mut dirs: Vec<PathBuf> = steam
        .iter()
        .flat_map(|s| [s.join("compatibilitytools.d"), s.join("steamapps/common")])
        .collect();
    dirs.extend(
        [
            "/usr/share/steam/compatibilitytools.d",
            "/usr/local/share/steam/compatibilitytools.d",
        ]
        .map(PathBuf::from),
    );
    let mut out = find(&dirs);
    if on_path("wine").is_some() {
        out.push(Proton {
            id: "wine".into(),
            name: "System Wine".into(),
        });
    }
    out
}

fn find(dirs: &[PathBuf]) -> Vec<Proton> {
    let mut seen = std::collections::HashSet::new();
    let mut found: Vec<(u8, std::cmp::Reverse<u64>, Proton)> = vec![];
    for e in dirs
        .iter()
        .filter_map(|d| std::fs::read_dir(d).ok())
        .flatten()
        .flatten()
    {
        // .steam/root and friends are links to the same place
        let Ok(dir) = e.path().canonicalize() else {
            continue;
        };
        if !dir.join("proton").is_file() || !seen.insert(dir.clone()) {
            continue;
        }
        // "version" holds "<build time> <name>"; Valve's names there are terse, its folder names read better
        let text = std::fs::read_to_string(dir.join("version")).unwrap_or_default();
        let mut w = text.split_whitespace();
        let built: u64 = w.next().and_then(|t| t.parse().ok()).unwrap_or(0);
        let folder = e.file_name().to_string_lossy().to_string();
        let version = w.next().unwrap_or("");
        let (rank, name) = if version.starts_with("GE-Proton") {
            (0, version.to_string())
        } else if version.starts_with("cachyos") {
            (1, format!("proton-{version}"))
        } else {
            (2, folder)
        };
        found.push((
            rank,
            std::cmp::Reverse(built),
            Proton {
                id: dir.display().to_string(),
                name,
            },
        ));
    }
    found.sort_by(|a, b| (a.0, &a.1, &a.2.name).cmp(&(b.0, &b.1, &b.2.name)));
    found.into_iter().map(|f| f.2).collect()
}

/// A Linux path as the Windows program sees it.
pub fn windows_path(p: &Path) -> String {
    format!("Z:{}", p.display()).replace('/', "\\")
}

/// A command for a program of the player's system. Inside an AppImage the environment points at the AppImage's own
/// libraries, Python and so on, which would break what we start, so anything inside it is taken out again.
pub fn system_command(program: impl AsRef<std::ffi::OsStr>) -> Command {
    let mut cmd = Command::new(program);
    if let Some(appdir) = std::env::var_os("APPDIR").filter(|d| !d.is_empty()) {
        for (k, v) in std::env::vars_os() {
            match without(&v, Path::new(&appdir)) {
                Some(v) if v.is_empty() => cmd.env_remove(&k),
                Some(v) => cmd.env(&k, v),
                None => &mut cmd,
            };
        }
        for k in ["APPIMAGE", "ARGV0", "OWD", "GDK_BACKEND", "GTK_THEME"] {
            cmd.env_remove(k);
        }
    }
    cmd
}

/// The path list `v` without its entries inside `dir`; None when it has none.
fn without(v: &OsString, dir: &Path) -> Option<OsString> {
    let all: Vec<PathBuf> = std::env::split_paths(v).collect();
    let kept: Vec<&PathBuf> = all.iter().filter(|p| !p.starts_with(dir)).collect();
    if kept.len() == all.len() {
        return None;
    }
    std::env::join_paths(kept).ok()
}

/// The command that runs `exe` through the Proton `id` (one that `list` returned). Arguments are added by the caller.
pub fn command(id: &str, exe: &Path, data: &Path) -> Result<Command, String> {
    let mut cmd;
    if id == "wine" {
        cmd = system_command(on_path("wine").ok_or("Wine isn't installed.")?);
        cmd.arg(exe)
            .env("WINEPREFIX", data.join("prefix-wine"))
            .env("WINEDEBUG", "-all");
        return Ok(cmd);
    }
    let proton = Path::new(id).join("proton");
    if !proton.is_file() {
        return Err(
            "The Proton version picked in Launcher settings isn't installed any more. Pick another one.".into(),
        );
    }
    let prefix = data.join("prefix-proton");
    std::fs::create_dir_all(&prefix).map_err(|e| format!("The data folder can't be written to: {e}"))?;
    if let Some(umu) = on_path("umu-run") {
        cmd = system_command(umu);
        cmd.env("WINEPREFIX", &prefix)
            .env("GAMEID", "umu-0")
            .env("PROTONPATH", id);
    } else {
        cmd = system_command(proton);
        cmd.arg("waitforexitandrun")
            .env("STEAM_COMPAT_DATA_PATH", &prefix)
            .env("STEAM_COMPAT_CLIENT_INSTALL_PATH", home().join(".local/share/Steam"));
    }
    cmd.arg(exe);
    if std::env::var_os("WAYLAND_DISPLAY").is_some() {
        cmd.env("PROTON_ENABLE_WAYLAND", "1");
    }
    // the profile may be on another drive than the runtime; let the container see it
    cmd.env("PRESSURE_VESSEL_FILESYSTEMS_RW", data);
    Ok(cmd)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn finds_and_ranks() {
        let t = tempfile::tempdir().unwrap();
        for (folder, version) in [
            ("Proton 10.0", "100 proton-10.0-2"),
            ("GE-old", "200 GE-Proton11-9"),
            ("cachy", "500 cachyos-11.0-slr"),
            ("GE-new", "300 GE-Proton11-17"),
        ] {
            let d = t.path().join(folder);
            std::fs::create_dir_all(&d).unwrap();
            std::fs::write(d.join("proton"), "").unwrap();
            std::fs::write(d.join("version"), version).unwrap();
        }
        std::fs::create_dir_all(t.path().join("not a proton")).unwrap();
        // the same folder twice, as .steam/root and .local/share/Steam are
        let l = find(&[t.path().into(), t.path().into()]);
        let names: Vec<&str> = l.iter().map(|p| p.name.as_str()).collect();
        assert_eq!(
            names,
            [
                "GE-Proton11-17",
                "GE-Proton11-9",
                "proton-cachyos-11.0-slr",
                "Proton 10.0"
            ]
        );
    }
    #[test]
    fn appimage_paths_removed() {
        let dir = Path::new("/tmp/.mount_x");
        assert_eq!(
            without(&"/tmp/.mount_x/usr/lib:/usr/lib".into(), dir),
            Some("/usr/lib".into())
        );
        assert_eq!(without(&"/tmp/.mount_x/usr".into(), dir), Some("".into()));
        assert_eq!(without(&"hello".into(), dir), None);
        assert_eq!(windows_path(Path::new("/home/a b/x")), "Z:\\home\\a b\\x");
    }
}
