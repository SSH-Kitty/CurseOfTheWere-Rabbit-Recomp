//! Profiles: each one keeps its own saves (`hdd/`) and its own game settings (`settings.toml`).
//! A profile named "Wererabbit" is created on first start, and the last profile can never be removed.

use crate::paths::write_atomic;
use serde::{Deserialize, Serialize};
use std::path::{Path, PathBuf};
use std::sync::{Mutex, MutexGuard};
use std::time::{SystemTime, UNIX_EPOCH};

/// profile.json and index.json are read, changed and written back; this keeps two of those (the game's exit thread
/// adding play time while the player renames, say) from losing one another's change.
fn lock() -> MutexGuard<'static, ()> {
    static LOCK: Mutex<()> = Mutex::new(());
    LOCK.lock().unwrap_or_else(|e| e.into_inner())
}

pub const DEFAULT_NAME: &str = "Wererabbit";

#[derive(Serialize, Deserialize, Clone, Debug)]
#[serde(rename_all = "camelCase")]
pub struct ProfileInfo {
    #[serde(default)]
    pub id: String,
    pub name: String,
    /// Unix time in milliseconds.
    pub created: u64,
    #[serde(default)]
    pub last_played: Option<u64>,
    #[serde(default)]
    pub minutes: u64,
}

#[derive(Serialize, Deserialize, Default)]
struct Index {
    active: String,
    order: Vec<String>,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ProfileList {
    pub active: String,
    pub profiles: Vec<ProfileInfo>,
}

fn now_ms() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_millis() as u64)
        .unwrap_or(0)
}

fn root(data: &Path) -> PathBuf {
    data.join("profiles")
}

/// Profile ids are made by the launcher (lowercase hex), so anything else is refused before it touches a path.
pub fn valid_id(id: &str) -> bool {
    (6..=16).contains(&id.len()) && id.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

pub fn dir(data: &Path, id: &str) -> Result<PathBuf, String> {
    if !valid_id(id) {
        return Err("That profile doesn't exist.".into());
    }
    Ok(root(data).join(id))
}

/// Checks a profile name and returns it trimmed, or a message saying what's wrong with it.
pub fn clean_name(name: &str) -> Result<String, String> {
    let n = name.trim();
    if n.is_empty() {
        return Err("Give the profile a name.".into());
    }
    if n.chars().count() > 32 {
        return Err("Profile names can be up to 32 characters long.".into());
    }
    if n.chars().any(|c| c.is_control() || "\\/:*?\"<>|".contains(c)) || n.contains("..") {
        return Err("Names can't contain \\ / : * ? \" < > | or two dots in a row.".into());
    }
    Ok(n.to_string())
}

fn new_id(data: &Path) -> String {
    let mut seed = now_ms() ^ ((std::process::id() as u64) << 20);
    loop {
        // splitmix64: plenty for unique folder names
        seed = seed.wrapping_add(0x9E3779B97F4A7C15);
        let mut z = seed;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D049BB133111EB);
        let id = format!("{:010x}", (z ^ (z >> 31)) & 0xff_ffff_ffff);
        if !root(data).join(&id).exists() {
            return id;
        }
    }
}

fn read_index(data: &Path) -> Index {
    std::fs::read(root(data).join("index.json"))
        .ok()
        .and_then(|b| serde_json::from_slice(&b).ok())
        .unwrap_or_default()
}

fn write_index(data: &Path, idx: &Index) -> Result<(), String> {
    write_atomic(
        &root(data).join("index.json"),
        &serde_json::to_vec_pretty(idx).unwrap_or_default(),
    )
}

fn read_info(data: &Path, id: &str) -> Option<ProfileInfo> {
    let mut p: ProfileInfo =
        serde_json::from_slice(&std::fs::read(dir(data, id).ok()?.join("profile.json")).ok()?).ok()?;
    p.id = id.to_string();
    Some(p)
}

fn write_info(data: &Path, p: &ProfileInfo) -> Result<(), String> {
    write_atomic(
        &dir(data, &p.id)?.join("profile.json"),
        &serde_json::to_vec_pretty(p).unwrap_or_default(),
    )
}

/// Lists the profiles in their saved order. Folders that went missing are dropped, and profile folders that
/// aren't in the list yet are added at the end. On first start the default profile is created.
pub fn list(data: &Path) -> Result<ProfileList, String> {
    let _g = lock();
    list_inner(data)
}

fn list_inner(data: &Path) -> Result<ProfileList, String> {
    std::fs::create_dir_all(root(data)).map_err(|e| format!("The data folder can't be written to: {e}"))?;
    let mut idx = read_index(data);
    let mut profiles: Vec<ProfileInfo> = idx.order.iter().filter_map(|id| read_info(data, id)).collect();
    if let Ok(rd) = std::fs::read_dir(root(data)) {
        for e in rd.flatten() {
            let id = e.file_name().to_string_lossy().to_string();
            if valid_id(&id) && !profiles.iter().any(|p| p.id == id) {
                if let Some(p) = read_info(data, &id) {
                    profiles.push(p);
                }
            }
        }
    }
    if profiles.is_empty() {
        profiles.push(create_profile(data, DEFAULT_NAME, None)?);
    }
    if !profiles.iter().any(|p| p.id == idx.active) {
        idx.active = profiles[0].id.clone();
    }
    let order: Vec<String> = profiles.iter().map(|p| p.id.clone()).collect();
    if order != idx.order {
        idx.order = order;
        write_index(data, &idx)?;
    }
    Ok(ProfileList {
        active: idx.active,
        profiles,
    })
}

fn create_profile(data: &Path, name: &str, copy_from: Option<&str>) -> Result<ProfileInfo, String> {
    let id = new_id(data);
    let d = root(data).join(&id);
    match copy_from {
        Some(src) => copy_dir(&dir(data, src)?, &d).map_err(|e| format!("Couldn't copy the profile: {e}"))?,
        None => {
            std::fs::create_dir_all(d.join("hdd")).map_err(|e| format!("Couldn't create the profile: {e}"))?;
            std::fs::create_dir_all(d.join("backups")).map_err(|e| format!("Couldn't create the profile: {e}"))?;
        }
    }
    let p = ProfileInfo {
        id,
        name: name.to_string(),
        created: now_ms(),
        last_played: None,
        minutes: 0,
    };
    write_info(data, &p)?;
    Ok(p)
}

fn ensure_unique(data: &Path, name: &str, except: Option<&str>) -> Result<(), String> {
    let l = list_inner(data)?;
    if l.profiles
        .iter()
        .any(|p| Some(p.id.as_str()) != except && p.name.to_lowercase() == name.to_lowercase())
    {
        return Err("There's already a profile with that name.".into());
    }
    Ok(())
}

pub fn create(data: &Path, name: &str) -> Result<ProfileInfo, String> {
    let name = clean_name(name)?;
    let _g = lock();
    ensure_unique(data, &name, None)?;
    let p = create_profile(data, &name, None)?;
    list_inner(data)?;
    Ok(p)
}

pub fn duplicate(data: &Path, id: &str, name: &str) -> Result<ProfileInfo, String> {
    let name = clean_name(name)?;
    let _g = lock();
    ensure_unique(data, &name, None)?;
    read_info(data, id).ok_or("That profile doesn't exist.")?;
    let mut p = create_profile(data, &name, Some(id))?;
    p.last_played = None;
    p.minutes = 0;
    write_info(data, &p)?;
    list_inner(data)?;
    Ok(p)
}

pub fn rename(data: &Path, id: &str, name: &str) -> Result<(), String> {
    let name = clean_name(name)?;
    let _g = lock();
    ensure_unique(data, &name, Some(id))?;
    let mut p = read_info(data, id).ok_or("That profile doesn't exist.")?;
    p.name = name;
    write_info(data, &p)
}

pub fn remove(data: &Path, id: &str) -> Result<(), String> {
    let _g = lock();
    let l = list_inner(data)?;
    if l.profiles.len() < 2 {
        return Err("There must always be at least one profile.".into());
    }
    if !l.profiles.iter().any(|p| p.id == id) {
        return Err("That profile doesn't exist.".into());
    }
    std::fs::remove_dir_all(dir(data, id)?).map_err(|e| format!("Couldn't remove the profile: {e}"))?;
    list_inner(data).map(|_| ())
}

pub fn set_active(data: &Path, id: &str) -> Result<(), String> {
    let _g = lock();
    read_info(data, id).ok_or("That profile doesn't exist.")?;
    let mut idx = read_index(data);
    idx.active = id.to_string();
    write_index(data, &idx)
}

/// Adds play time after a session and records when it ended.
pub fn add_play_time(data: &Path, id: &str, minutes: u64) -> Result<(), String> {
    let _g = lock();
    let mut p = read_info(data, id).ok_or("That profile doesn't exist.")?;
    p.minutes = p.minutes.saturating_add(minutes);
    p.last_played = Some(now_ms());
    write_info(data, &p)
}

/// Copies a folder tree. Symlinks are not followed, so a link can't pull files from elsewhere into a profile.
pub fn copy_dir(src: &Path, dst: &Path) -> std::io::Result<()> {
    copy_tree(src, dst, false)
}

/// Copies a folder tree as it is, symlinks included (made again as links, never followed): for moving the data
/// folder, whose Wine prefixes and texture packs depend on their links.
pub fn copy_dir_keep_links(src: &Path, dst: &Path) -> std::io::Result<()> {
    copy_tree(src, dst, true)
}

fn copy_tree(src: &Path, dst: &Path, links: bool) -> std::io::Result<()> {
    std::fs::create_dir_all(dst)?;
    for e in std::fs::read_dir(src)? {
        let e = e?;
        let ft = e.file_type()?;
        let to = dst.join(e.file_name());
        if ft.is_dir() {
            copy_tree(&e.path(), &to, links)?;
        } else if ft.is_file() {
            std::fs::copy(e.path(), &to)?;
        } else if ft.is_symlink() && links {
            #[cfg(unix)]
            std::os::unix::fs::symlink(std::fs::read_link(e.path())?, &to)?;
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn names() {
        assert_eq!(clean_name("  Gromit ").unwrap(), "Gromit");
        assert!(clean_name("").is_err());
        assert!(clean_name("a/b").is_err());
        assert!(clean_name("..").is_err());
        assert!(clean_name(&"x".repeat(33)).is_err());
        assert!(clean_name("Lady Tottington").is_ok());
    }

    #[test]
    fn ids_are_checked() {
        assert!(valid_id("0a1b2c3d4e"));
        assert!(!valid_id("../etc"));
        assert!(!valid_id("ABCDEF12"));
        assert!(!valid_id("12"));
    }

    #[test]
    fn lifecycle() {
        let t = tempfile::tempdir().unwrap();
        let d = t.path();
        let l = list(d).unwrap();
        assert_eq!(l.profiles.len(), 1);
        assert_eq!(l.profiles[0].name, DEFAULT_NAME);
        let first = l.profiles[0].id.clone();
        assert!(remove(d, &first).is_err(), "the last profile can't be removed");
        let g = create(d, "Gromit").unwrap();
        assert!(create(d, "gromit").is_err(), "names are unique, ignoring case");
        std::fs::write(dir(d, &g.id).unwrap().join("hdd/save.bin"), b"cheese").unwrap();
        let copy = duplicate(d, &g.id, "Gromit 2").unwrap();
        assert_eq!(
            std::fs::read(dir(d, &copy.id).unwrap().join("hdd/save.bin")).unwrap(),
            b"cheese"
        );
        rename(d, &copy.id, "Feathers").unwrap();
        set_active(d, &copy.id).unwrap();
        assert_eq!(list(d).unwrap().active, copy.id);
        remove(d, &copy.id).unwrap();
        let l = list(d).unwrap();
        assert_eq!(l.profiles.len(), 2);
        assert!(
            l.profiles.iter().any(|p| p.id == l.active),
            "active falls back to an existing profile"
        );
        add_play_time(d, &first, 7).unwrap();
        add_play_time(d, &first, u64::MAX).unwrap();
        assert_eq!(
            read_info(d, &first).unwrap().minutes,
            u64::MAX,
            "saturates, never wraps"
        );
    }

    #[cfg(unix)]
    #[test]
    fn copies_with_and_without_links() {
        let t = tempfile::tempdir().unwrap();
        let src = t.path().join("src");
        std::fs::create_dir_all(src.join("d")).unwrap();
        std::fs::write(src.join("d/f"), b"1").unwrap();
        std::os::unix::fs::symlink("d/f", src.join("link")).unwrap();
        copy_dir(&src, &t.path().join("a")).unwrap();
        assert!(t.path().join("a/d/f").is_file() && t.path().join("a/link").symlink_metadata().is_err());
        copy_dir_keep_links(&src, &t.path().join("b")).unwrap();
        assert_eq!(std::fs::read_link(t.path().join("b/link")).unwrap(), Path::new("d/f"));
    }
}
