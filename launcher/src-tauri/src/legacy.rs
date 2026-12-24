//! Saves from the game as it was before the launcher. Its hdd folder lives in
//! `~/.local/share/were-rabbit-recomp/hdd` on Linux and under Wine/Proton, and in
//! `Saved Games\Curse of the Were-Rabbit Recompiled\hdd` on Windows. They are only ever copied, never moved or deleted.

use serde::Serialize;
use std::path::{Path, PathBuf};

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Found {
    pub path: String,
    pub saves: usize,
}

fn candidates() -> Vec<PathBuf> {
    let mut v = vec![];
    #[cfg(not(windows))]
    {
        if let Some(x) = std::env::var_os("XDG_DATA_HOME")
            .map(PathBuf::from)
            .filter(|p| p.is_absolute())
        {
            v.push(x.join("were-rabbit-recomp/hdd"));
        }
        if let Some(h) = std::env::var_os("HOME") {
            v.push(PathBuf::from(h).join(".local/share/were-rabbit-recomp/hdd"));
        }
    }
    #[cfg(windows)]
    {
        if let Some(h) = std::env::var_os("USERPROFILE") {
            v.push(
                PathBuf::from(h)
                    .join("Saved Games")
                    .join("Curse of the Were-Rabbit Recompiled")
                    .join("hdd"),
            );
        }
    }
    v
}

/// Counts the game's save slots (each is a folder holding GAME.SAV).
fn count_saves(hdd: &Path) -> usize {
    let udata = hdd.join("E").join("UDATA").join("4b4e0034");
    std::fs::read_dir(udata)
        .map(|rd| rd.flatten().filter(|e| e.path().join("GAME.SAV").is_file()).count())
        .unwrap_or(0)
}

pub fn find() -> Option<Found> {
    candidates().into_iter().find_map(|p| {
        let n = count_saves(&p);
        (n > 0).then(|| Found {
            path: p.display().to_string(),
            saves: n,
        })
    })
}

/// Copies the old saves into a profile in place of its own. If the profile already has saves, they are backed up
/// first.
pub fn import(profile_dir: &Path) -> Result<usize, String> {
    let found = find().ok_or("No saves from an earlier version were found.")?;
    let src = PathBuf::from(&found.path).join("E");
    let tmp = profile_dir.join("hdd").join("E.restore");
    let _ = std::fs::remove_dir_all(&tmp);
    if let Err(e) = crate::profiles::copy_dir(&src, &tmp) {
        let _ = std::fs::remove_dir_all(&tmp);
        return Err(format!("Couldn't copy the saves: {e}"));
    }
    // swapped in whole, like a restore: merged into the profile's own, old and new files would mix
    crate::backups::swap_in(profile_dir, &tmp, "Before bringing in earlier saves")?;
    Ok(count_saves(&profile_dir.join("hdd")))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn counts_slots() {
        let t = tempfile::tempdir().unwrap();
        let slot = t.path().join("E/UDATA/4b4e0034/slot1");
        std::fs::create_dir_all(&slot).unwrap();
        std::fs::write(slot.join("GAME.SAV"), b"x").unwrap();
        std::fs::create_dir_all(t.path().join("E/UDATA/4b4e0034/empty")).unwrap();
        assert_eq!(count_saves(t.path()), 1);
    }
}

#[cfg(test)]
mod real {
    /// Imports the real earlier saves into a temporary profile (read-only on the originals):
    /// `cargo test real_import -- --ignored --nocapture`
    #[test]
    #[ignore]
    fn real_import() {
        let t = tempfile::tempdir().unwrap();
        let before = super::find().expect("no earlier saves on this machine");
        let n = super::import(t.path()).unwrap();
        println!("found {} in {}, imported {n}", before.saves, before.path);
        assert_eq!(n, before.saves);
        assert_eq!(super::find().unwrap().saves, before.saves, "originals untouched");
    }
}

/// What was brought in from an earlier game folder.
#[derive(Serialize, Default)]
#[serde(rename_all = "camelCase")]
pub struct Brought {
    pub settings: bool,
    pub packs: Vec<String>,
    pub movie: bool,
}

/// The folder an earlier version ran from: it holds WereRabbit / WereRabbit.exe, settings.toml or textures/.
pub fn looks_like_game_folder(dir: &Path) -> bool {
    ["WereRabbit", "WereRabbit.exe", "settings.toml"]
        .iter()
        .any(|f| dir.join(f).is_file())
        || dir.join("textures").is_dir()
}

/// Brings settings.toml into the profile, and the HD texture packs and menu video into the runtime's textures
/// folder. On Linux they're linked (no second 1.4 GB copy); on Windows they're copied. Nothing in the old
/// folder is changed, and packs already present are left alone.
pub fn bring_in(old: &Path, profile_dir: &Path, runtime: &Path) -> Result<Brought, String> {
    if !looks_like_game_folder(old) {
        return Err("That folder doesn't look like the game's folder. Pick the folder that holds WereRabbit (or WereRabbit.exe) and settings.toml.".into());
    }
    let mut b = Brought::default();
    let s = old.join("settings.toml");
    if s.is_file() {
        let text = std::fs::read_to_string(&s).map_err(|e| format!("Couldn't read the old settings: {e}"))?;
        text.parse::<toml_edit::DocumentMut>()
            .map_err(|_| "The old settings.toml couldn't be read, so it was left out.".to_string())?;
        let mine = profile_dir.join("settings.toml");
        if mine.is_file() {
            std::fs::copy(&mine, profile_dir.join("settings.toml.bak"))
                .map_err(|e| format!("Couldn't keep a copy of the profile's settings: {e}"))?;
        }
        crate::paths::write_atomic(&mine, text.as_bytes())?;
        b.settings = true;
    }
    let (packs_src, packs_dst) = (
        old.join("textures").join("packs"),
        runtime.join("textures").join("packs"),
    );
    if let Ok(rd) = std::fs::read_dir(&packs_src) {
        std::fs::create_dir_all(&packs_dst).map_err(|e| format!("Couldn't create the texture packs folder: {e}"))?;
        for e in rd.flatten() {
            let (src, dst) = (
                std::fs::canonicalize(e.path()).unwrap_or(e.path()),
                packs_dst.join(e.file_name()),
            );
            if !src.is_dir() || present(&dst) {
                continue;
            }
            link_or_copy(&src, &dst).map_err(|e| format!("Couldn't add a texture pack: {e}"))?;
            b.packs.push(e.file_name().to_string_lossy().to_string());
        }
    }
    let (mv_src, mv_dst) = (
        old.join("textures").join("movies"),
        runtime.join("textures").join("movies"),
    );
    if mv_src.is_dir() && !present(&mv_dst) {
        std::fs::create_dir_all(runtime.join("textures")).map_err(|e| e.to_string())?;
        link_or_copy(&std::fs::canonicalize(&mv_src).unwrap_or(mv_src), &mv_dst)
            .map_err(|e| format!("Couldn't add the menu video: {e}"))?;
        b.movie = true;
    }
    Ok(b)
}

/// There, even as a link whose target is gone (`exists` says no to those, and making a link there would fail).
fn present(p: &Path) -> bool {
    p.symlink_metadata().is_ok()
}

fn link_or_copy(src: &Path, dst: &Path) -> std::io::Result<()> {
    #[cfg(unix)]
    {
        std::os::unix::fs::symlink(src, dst)
    }
    #[cfg(not(unix))]
    {
        crate::profiles::copy_dir(src, dst)
    }
}

#[cfg(test)]
mod bring {
    use super::*;
    #[test]
    fn brings_settings_packs_and_movie() {
        let t = tempfile::tempdir().unwrap();
        let old = t.path().join("old");
        std::fs::create_dir_all(old.join("textures/packs/HD")).unwrap();
        std::fs::create_dir_all(old.join("textures/movies/202n")).unwrap();
        std::fs::write(old.join("settings.toml"), "fps_cap = 144\n").unwrap();
        let (prof, rt) = (t.path().join("p"), t.path().join("rt"));
        std::fs::create_dir_all(&prof).unwrap();
        let b = bring_in(&old, &prof, &rt).unwrap();
        assert!(b.settings && b.movie && b.packs == vec!["HD".to_string()]);
        assert!(rt.join("textures/packs/HD").exists() && rt.join("textures/movies/202n").exists());
        assert_eq!(
            std::fs::read_to_string(prof.join("settings.toml")).unwrap(),
            "fps_cap = 144\n"
        );
        assert!(bring_in(&t.path().join("nothing"), &prof, &rt).is_err());
        // a second time: the profile's settings are kept aside, and a link whose target is gone doesn't stop it
        std::fs::remove_dir_all(old.join("textures/packs/HD")).unwrap();
        std::fs::create_dir_all(old.join("textures/packs/SD")).unwrap();
        bring_in(&old, &prof, &rt).unwrap();
        assert!(prof.join("settings.toml.bak").is_file() && rt.join("textures/packs/SD").exists());
    }
}
