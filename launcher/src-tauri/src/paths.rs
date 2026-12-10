//! Where the launcher keeps things.
//!
//! The data folder holds the runtime, the disc image and every profile:
//! ```text
//! <data>/runtime/              our runtime, copied from the launcher package
//! <data>/assets/game.iso       the user's disc image
//! <data>/profiles/index.json   profile order and the active profile
//! <data>/profiles/<id>/        profile.json, settings.toml, hdd/, backups/
//! ```
//! The data folder itself can be moved; its location is stored in `launcher.json` in the config folder.

use serde::{Deserialize, Serialize};
use std::path::{Path, PathBuf};

/// The default data folder: `~/.local/share/cotwr-recompiled` on Linux, `%LOCALAPPDATA%\COTWR Recompiled` on Windows.
pub fn default_data_dir() -> PathBuf {
    #[cfg(windows)]
    {
        let base = std::env::var_os("LOCALAPPDATA").map(PathBuf::from).unwrap_or_else(|| PathBuf::from("."));
        base.join("COTWR Recompiled")
    }
    #[cfg(not(windows))]
    {
        let base = std::env::var_os("XDG_DATA_HOME")
            .map(PathBuf::from)
            .filter(|p| p.is_absolute())
            .or_else(|| std::env::var_os("HOME").map(|h| PathBuf::from(h).join(".local/share")))
            .unwrap_or_else(|| PathBuf::from("."));
        base.join("cotwr-recompiled")
    }
}

/// Settings that belong to the launcher itself (not to a profile), stored as JSON in the config folder.
#[derive(Serialize, Deserialize, Default, Clone)]
pub struct LauncherConfig {
    /// A data folder the user picked in setup; `None` means the default.
    #[serde(default)]
    pub data_dir: Option<PathBuf>,
}

pub fn load_config(config_dir: &Path) -> LauncherConfig {
    std::fs::read(config_dir.join("launcher.json"))
        .ok()
        .and_then(|b| serde_json::from_slice(&b).ok())
        .unwrap_or_default()
}

pub fn save_config(config_dir: &Path, cfg: &LauncherConfig) -> Result<(), String> {
    std::fs::create_dir_all(config_dir).map_err(|e| format!("The launcher's settings folder can't be created: {e}"))?;
    write_atomic(&config_dir.join("launcher.json"), &serde_json::to_vec_pretty(cfg).unwrap_or_default())
}

pub fn data_dir(cfg: &LauncherConfig) -> PathBuf {
    cfg.data_dir.clone().unwrap_or_else(default_data_dir)
}

/// Writes a file through a temporary file and a rename, so a crash never leaves half a file behind.
pub fn write_atomic(path: &Path, bytes: &[u8]) -> Result<(), String> {
    let tmp = path.with_extension("tmp");
    std::fs::write(&tmp, bytes).map_err(|e| format!("Couldn't write {}: {e}", path.display()))?;
    std::fs::rename(&tmp, path).map_err(|e| format!("Couldn't save {}: {e}", path.display()))
}
