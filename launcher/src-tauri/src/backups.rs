//! Save backups of a profile: the folders in `<profile>/backups/` (the game makes one at every start, keeping the
//! last 10, and the launcher one before every restore), and `.zip` files the player saves anywhere.
//!
//! A backup folder holds `E/` (the saves drive, as in `hdd/E`) and, when the launcher made it, `note.txt`.
//! A zip holds `manifest.json` and `E/...`.

use serde::{Deserialize, Serialize};
use std::io::{Read, Write};
use std::path::{Path, PathBuf};

const GAME: &str = "4b4e0034";
/// Far more than any real set of saves (a few hundred KB), small enough that a wrong file can't fill the disk.
const MAX_BYTES: u64 = 50 << 20;
const MAX_FILES: usize = 5000;

#[derive(Serialize)]
pub struct Backup {
    pub name: String,
    /// milliseconds since 1970
    pub when: u64,
    pub size: u64,
    pub saves: usize,
    /// why the launcher made it ("Before restore"); none for the game's own backups at start
    pub note: Option<String>,
}

#[derive(Serialize, Deserialize)]
struct Manifest {
    kind: String,
    game: String,
    version: u32,
    profile: String,
    created: u64,
}

fn now_secs() -> u64 {
    std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_secs())
        .unwrap_or(0)
}

/// `YYYY-MM-DD_HH-MM-SS`, as the game names its backups.
// ponytail: UTC, the game uses local time; only matters for which of two backups minutes apart the game prunes first
fn stamp(secs: u64) -> String {
    let (days, rest) = (secs / 86400, secs % 86400);
    // days since 1970 to a civil date (Howard Hinnant's algorithm)
    let z = days as i64 + 719468;
    let era = z.div_euclid(146097);
    let doe = z - era * 146097;
    let yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let d = doy - (153 * mp + 2) / 5 + 1;
    let m = if mp < 10 { mp + 3 } else { mp - 9 };
    let y = yoe + era * 400 + i64::from(m <= 2);
    format!(
        "{y:04}-{m:02}-{d:02}_{:02}-{:02}-{:02}",
        rest / 3600,
        rest % 3600 / 60,
        rest % 60
    )
}

fn saves(e: &Path) -> usize {
    std::fs::read_dir(e.join("UDATA").join(GAME))
        .map(|rd| rd.flatten().filter(|s| s.path().join("GAME.SAV").is_file()).count())
        .unwrap_or(0)
}

fn size(p: &Path) -> u64 {
    std::fs::read_dir(p)
        .into_iter()
        .flatten()
        .flatten()
        .map(|e| match e.file_type() {
            Ok(t) if t.is_dir() => size(&e.path()),
            Ok(t) if t.is_file() => e.metadata().map(|m| m.len()).unwrap_or(0),
            _ => 0,
        })
        .sum()
}

/// A backup folder's name as sent from the interface: one plain folder in backups/.
fn backup_dir(profile: &Path, name: &str) -> Result<PathBuf, String> {
    let dir = profile.join("backups").join(name);
    if name.is_empty() || name.contains(['/', '\\']) || name.starts_with('.') || !dir.join("E").is_dir() {
        return Err("That backup doesn't exist any more.".into());
    }
    Ok(dir)
}

pub fn list(profile: &Path) -> Vec<Backup> {
    let mut out: Vec<Backup> = std::fs::read_dir(profile.join("backups"))
        .into_iter()
        .flatten()
        .flatten()
        // a name starting with a dot is a backup still being made
        .filter(|e| !e.file_name().to_string_lossy().starts_with('.') && e.path().join("E").is_dir())
        .map(|e| {
            let p = e.path();
            let when = std::fs::metadata(&p)
                .and_then(|m| m.modified())
                .ok()
                .and_then(|t| t.duration_since(std::time::UNIX_EPOCH).ok())
                .map(|d| d.as_millis() as u64)
                .unwrap_or(0);
            let note = std::fs::read_to_string(p.join("note.txt"))
                .ok()
                .map(|s| s.trim().to_string())
                .filter(|s| !s.is_empty());
            Backup {
                name: e.file_name().to_string_lossy().to_string(),
                when,
                size: size(&p.join("E")),
                saves: saves(&p.join("E")),
                note,
            }
        })
        .collect();
    out.sort_by(|a, b| b.when.cmp(&a.when).then(b.name.cmp(&a.name)));
    out
}

/// Copies the profile's current saves into a new backup folder; None when there are none to keep.
pub fn snapshot(profile: &Path, note: &str) -> Result<Option<String>, String> {
    let e = profile.join("hdd").join("E");
    if !e.is_dir() || size(&e) == 0 {
        return Ok(None);
    }
    let mut name = stamp(now_secs());
    let mut n = 1;
    while profile.join("backups").join(&name).exists() {
        n += 1;
        name = format!("{}-{n}", stamp(now_secs()));
    }
    // made under a hidden name and renamed when complete, so a copy cut short never lists as a backup
    let (tmp, dir) = (
        profile.join("backups").join(format!(".{name}")),
        profile.join("backups").join(&name),
    );
    let _ = std::fs::remove_dir_all(&tmp);
    let fail = |e: std::io::Error| format!("Couldn't back up the current saves first, so nothing was changed: {e}");
    let made = crate::profiles::copy_dir(&e, &tmp.join("E"))
        .and_then(|_| std::fs::write(tmp.join("note.txt"), note))
        .and_then(|_| std::fs::rename(&tmp, &dir));
    if let Err(err) = made {
        let _ = std::fs::remove_dir_all(&tmp);
        return Err(fail(err));
    }
    Ok(Some(name))
}

/// Puts `new_e` (a complete E folder beside hdd/) in place of the current saves, after backing those up.
pub(crate) fn swap_in(profile: &Path, new_e: &Path, note: &str) -> Result<(), String> {
    let e = profile.join("hdd").join("E");
    let old = profile.join("hdd").join("E.old");
    // E.old without E: an earlier swap was cut short between its two renames, and E.old holds the saves
    if !e.exists() && old.is_dir() {
        std::fs::rename(&old, &e).map_err(|err| format!("Couldn't recover the saves from {}: {err}", old.display()))?;
    }
    snapshot(profile, note)?;
    let _ = std::fs::remove_dir_all(&old);
    if e.exists() {
        std::fs::rename(&e, &old).map_err(|err| format!("Couldn't replace the saves: {err}"))?;
    }
    if let Err(err) = std::fs::rename(new_e, &e) {
        if old.exists() && std::fs::rename(&old, &e).is_err() {
            return Err(format!(
                "Couldn't replace the saves: {err}. Your saves are safe in {}.",
                old.display()
            ));
        }
        return Err(format!("Couldn't replace the saves: {err}"));
    }
    let _ = std::fs::remove_dir_all(&old);
    Ok(())
}

/// Restores a backup folder into the profile's saves.
pub fn restore(profile: &Path, name: &str) -> Result<(), String> {
    let src = backup_dir(profile, name)?.join("E");
    let tmp = profile.join("hdd").join("E.restore");
    let _ = std::fs::remove_dir_all(&tmp);
    if let Err(e) = crate::profiles::copy_dir(&src, &tmp) {
        let _ = std::fs::remove_dir_all(&tmp);
        return Err(format!("Couldn't read the backup: {e}"));
    }
    swap_in(profile, &tmp, "Before restore")
}

fn add_dir<W: Write + std::io::Seek>(zip: &mut zip::ZipWriter<W>, dir: &Path, prefix: &str) -> Result<(), String> {
    let opts = zip::write::SimpleFileOptions::default().compression_method(zip::CompressionMethod::Deflated);
    let mut entries: Vec<_> = std::fs::read_dir(dir).map_err(|e| e.to_string())?.flatten().collect();
    entries.sort_by_key(|e| e.file_name());
    for e in entries {
        let name = format!("{prefix}{}", e.file_name().to_string_lossy());
        let t = e.file_type().map_err(|e| e.to_string())?;
        if t.is_dir() {
            zip.add_directory(format!("{name}/"), opts).map_err(|e| e.to_string())?;
            add_dir(zip, &e.path(), &format!("{name}/"))?;
        } else if t.is_file() {
            zip.start_file(name, opts).map_err(|e| e.to_string())?;
            zip.write_all(&std::fs::read(e.path()).map_err(|e| e.to_string())?)
                .map_err(|e| e.to_string())?;
        }
    }
    Ok(())
}

/// Saves a backup folder (or, with no name, the current saves) as a zip at `dest`.
pub fn export(profile: &Path, profile_name: &str, name: Option<&str>, dest: &Path) -> Result<(), String> {
    let e = match name {
        Some(n) => backup_dir(profile, n)?.join("E"),
        None => profile.join("hdd").join("E"),
    };
    if !e.is_dir() || size(&e) == 0 {
        return Err("This profile has no saves yet, so there's nothing to back up.".into());
    }
    // a .zip only: the path comes from the interface, and the rename below replaces what's there
    if !dest.extension().is_some_and(|x| x.eq_ignore_ascii_case("zip")) {
        return Err("Backups are saved as .zip files. Pick a name ending in .zip.".into());
    }
    let tmp = dest.with_extension("zip.part");
    let r = write_zip(&e, profile_name, &tmp).and_then(|_| std::fs::rename(&tmp, dest).map_err(|e| e.to_string()));
    if r.is_err() {
        let _ = std::fs::remove_file(&tmp);
    }
    r.map_err(|e| format!("Couldn't write the backup: {e}"))
}

fn write_zip(e: &Path, profile_name: &str, tmp: &Path) -> Result<(), String> {
    let fail = |e: String| e;
    let mut zip = zip::ZipWriter::new(std::fs::File::create(tmp).map_err(|e| fail(e.to_string()))?);
    let m = Manifest {
        kind: "saves".into(),
        game: GAME.into(),
        version: 1,
        profile: profile_name.into(),
        created: now_secs(),
    };
    zip.start_file("manifest.json", zip::write::SimpleFileOptions::default())
        .map_err(|e| fail(e.to_string()))?;
    zip.write_all(&serde_json::to_vec_pretty(&m).unwrap_or_default())
        .map_err(|e| fail(e.to_string()))?;
    zip.add_directory("E/", zip::write::SimpleFileOptions::default())
        .map_err(|e| fail(e.to_string()))?;
    add_dir(&mut zip, e, "E/").map_err(fail)?;
    zip.finish().map(|_| ()).map_err(|e| fail(e.to_string()))
}

/// Restores the saves in a zip made by `export`. Anything else is refused before the profile is touched.
pub fn import(profile: &Path, file: &Path) -> Result<usize, String> {
    let not_ours = "That file isn't a save backup made by this launcher.";
    if std::fs::metadata(file).map(|m| m.len()).unwrap_or(u64::MAX) > MAX_BYTES {
        return Err("That file is too big to be a save backup.".into());
    }
    let mut zip = zip::ZipArchive::new(std::fs::File::open(file).map_err(|e| format!("Couldn't open the file: {e}"))?)
        .map_err(|_| not_ours.to_string())?;
    let mut text = String::new();
    zip.by_name("manifest.json")
        .map_err(|_| not_ours.to_string())?
        .take(64 << 10)
        .read_to_string(&mut text)
        .map_err(|_| not_ours.to_string())?;
    let m: Manifest = serde_json::from_str(&text).map_err(|_| not_ours.to_string())?;
    if m.kind != "saves" || m.game != GAME {
        return Err(not_ours.into());
    }
    if m.version > 1 {
        return Err("That backup was made by a newer version of the launcher. Update the launcher first.".into());
    }
    if zip.len() > MAX_FILES {
        return Err(not_ours.into());
    }
    let tmp = profile.join("hdd").join("E.restore");
    let _ = std::fs::remove_dir_all(&tmp);
    std::fs::create_dir_all(&tmp).map_err(|e| format!("Couldn't restore the saves: {e}"))?;
    let unpack = |zip: &mut zip::ZipArchive<std::fs::File>| -> Result<(), String> {
        let mut total = 0u64;
        for i in 0..zip.len() {
            let mut f = zip.by_index(i).map_err(|_| not_ours.to_string())?;
            if f.name().is_ok_and(|n| n == "manifest.json") {
                continue;
            }
            // only plain files and folders under E/
            let rel = f
                .enclosed_name()
                .and_then(|p| p.strip_prefix("E").ok().map(Path::to_path_buf))
                .ok_or(not_ours)?;
            if f.is_symlink() {
                return Err(not_ours.into());
            }
            let to = tmp.join(&rel);
            if f.is_dir() {
                std::fs::create_dir_all(&to).map_err(|e| e.to_string())?;
                continue;
            }
            std::fs::create_dir_all(to.parent().unwrap_or(&tmp)).map_err(|e| e.to_string())?;
            let mut out = std::fs::File::create(&to).map_err(|e| e.to_string())?;
            total +=
                std::io::copy(&mut (&mut f).take(MAX_BYTES + 1 - total), &mut out).map_err(|_| not_ours.to_string())?;
            if total > MAX_BYTES {
                return Err("That file is too big to be a save backup.".into());
            }
        }
        Ok(())
    };
    if let Err(e) = unpack(&mut zip) {
        let _ = std::fs::remove_dir_all(&tmp);
        return Err(e);
    }
    let n = saves(&tmp);
    swap_in(profile, &tmp, "Before restore")?;
    Ok(n)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn save(profile: &Path, slot: &str, data: &[u8]) {
        let d = profile.join("hdd/E/UDATA/4b4e0034").join(slot);
        std::fs::create_dir_all(&d).unwrap();
        std::fs::write(d.join("GAME.SAV"), data).unwrap();
    }
    fn read(profile: &Path, slot: &str) -> Vec<u8> {
        std::fs::read(profile.join("hdd/E/UDATA/4b4e0034").join(slot).join("GAME.SAV")).unwrap_or_default()
    }

    #[test]
    fn stamps() {
        assert_eq!(stamp(0), "1970-01-01_00-00-00");
        assert_eq!(stamp(1_796_000_000), "2026-11-30_00-53-20");
    }

    #[test]
    fn export_import_restore() {
        let t = tempfile::tempdir().unwrap();
        let p = t.path().join("p");
        assert!(
            export(&p, "W", None, &t.path().join("none.zip")).is_err(),
            "no saves, nothing to back up"
        );
        save(&p, "slot1", b"first");
        let zip = t.path().join("b.zip");
        export(&p, "W", None, &zip).unwrap();
        save(&p, "slot1", b"second");
        save(&p, "slot2", b"extra");
        assert_eq!(import(&p, &zip).unwrap(), 1);
        assert_eq!(read(&p, "slot1"), b"first");
        assert!(read(&p, "slot2").is_empty(), "the restore replaces, not merges");
        // what was there is kept as a backup
        let l = list(&p);
        assert_eq!(l.len(), 1);
        assert_eq!((l[0].saves, l[0].note.as_deref()), (2, Some("Before restore")));
        restore(&p, &l[0].name).unwrap();
        assert_eq!(read(&p, "slot1"), b"second");
        assert_eq!(list(&p).len(), 2);
        assert!(restore(&p, "../hdd").is_err() && restore(&p, "nope").is_err());
        assert!(!p.join("hdd/E.restore").exists() && !p.join("hdd/E.old").exists());
    }

    #[test]
    fn swap_recovers_a_cut_short_swap() {
        let t = tempfile::tempdir().unwrap();
        let p = t.path().join("p");
        save(&p, "slot1", b"mine");
        // as if the launcher stopped between moving E aside and moving the new one in
        std::fs::rename(p.join("hdd/E"), p.join("hdd/E.old")).unwrap();
        let new_e = p.join("hdd/E.restore/UDATA/4b4e0034/slot1");
        std::fs::create_dir_all(&new_e).unwrap();
        std::fs::write(new_e.join("GAME.SAV"), b"new").unwrap();
        swap_in(&p, &p.join("hdd/E.restore"), "Before restore").unwrap();
        assert_eq!(read(&p, "slot1"), b"new");
        let l = list(&p);
        assert_eq!(l.len(), 1, "the saves from E.old were kept as a backup");
        assert_eq!(
            std::fs::read(
                p.join("backups")
                    .join(&l[0].name)
                    .join("E/UDATA/4b4e0034/slot1/GAME.SAV")
            )
            .unwrap(),
            b"mine"
        );
        assert!(export(&p, "W", None, &t.path().join("x.txt")).is_err(), "only .zip");
    }

    #[test]
    fn refuses_other_zips() {
        let t = tempfile::tempdir().unwrap();
        let p = t.path().join("p");
        save(&p, "slot1", b"mine");
        let mk = |name: &str, files: &[(&str, &[u8])]| {
            let path = t.path().join(name);
            let mut z = zip::ZipWriter::new(std::fs::File::create(&path).unwrap());
            for (n, d) in files {
                z.start_file(*n, zip::write::SimpleFileOptions::default()).unwrap();
                z.write_all(d).unwrap();
            }
            z.finish().unwrap();
            path
        };
        let manifest = br#"{"kind":"saves","game":"4b4e0034","version":1,"profile":"x","created":0}"#;
        for bad in [
            mk("plain.zip", &[("E/UDATA/x", b"1")]),
            mk(
                "other.zip",
                &[(
                    "manifest.json",
                    br#"{"kind":"saves","game":"ffffffff","version":1,"profile":"x","created":0}"#,
                )],
            ),
            mk("escape.zip", &[("manifest.json", manifest), ("E/../../evil", b"1")]),
            mk("outside.zip", &[("manifest.json", manifest), ("hdd/x", b"1")]),
        ] {
            assert!(import(&p, &bad).is_err(), "{}", bad.display());
        }
        std::fs::write(t.path().join("text.zip"), "hello").unwrap();
        assert!(import(&p, &t.path().join("text.zip")).is_err());
        assert_eq!(read(&p, "slot1"), b"mine", "nothing changed");
        assert!(!t.path().join("evil").exists());
    }
}
