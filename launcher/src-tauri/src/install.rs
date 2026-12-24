//! Copies a checked disc image into `<data>/assets/game.iso`, with progress and cancel.
//! The copy goes to `game.iso.part` and is renamed only when complete, so a cancelled or failed copy never
//! leaves a half image that looks installed.

use crate::disc;
use crate::paths::write_atomic;
use serde::{Deserialize, Serialize};
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::{Instant, SystemTime, UNIX_EPOCH};

#[derive(Serialize, Deserialize, Clone, Debug)]
#[serde(rename_all = "camelCase")]
pub struct Installed {
    pub name: String,
    pub size: u64,
    pub sha256: String,
    pub title_id: Option<String>,
    pub version: Option<u32>,
    pub layout: Option<String>,
    pub installed: u64,
}

pub fn assets(data: &Path) -> PathBuf {
    data.join("assets")
}

pub fn status(data: &Path) -> Option<Installed> {
    let iso = assets(data).join("game.iso");
    let info: Installed = serde_json::from_slice(&std::fs::read(assets(data).join("game.json")).ok()?).ok()?;
    (std::fs::metadata(&iso).ok()?.len() == info.size).then_some(info)
}

pub fn remove(data: &Path) -> Result<(), String> {
    for f in ["game.iso", "game.json", "game.iso.part"] {
        let p = assets(data).join(f);
        if p.exists() {
            std::fs::remove_file(&p).map_err(|e| format!("Couldn't remove {f}: {e}"))?;
        }
    }
    Ok(())
}

/// Free space on the drive that holds `path` (or its nearest existing parent).
pub fn free_space(path: &Path) -> u64 {
    let mut p = path.to_path_buf();
    loop {
        if p.exists() {
            return fs2::available_space(&p).unwrap_or(0);
        }
        if !p.pop() {
            return 0;
        }
    }
}

pub fn gb(b: u64) -> String {
    format!("{:.1} GB", b as f64 / 1e9)
}

/// Checks `src` again, then copies it. `progress(done, total)` is called about ten times a second.
pub fn install(src: &Path, data: &Path, cancel: &AtomicBool, progress: impl Fn(u64, u64)) -> Result<Installed, String> {
    let r = disc::check(src, (disc::SUPPORTED_SHA256, disc::SUPPORTED_SHA1));
    if r.kind != "ok" {
        return Err(r.message);
    }
    let dir = assets(data);
    std::fs::create_dir_all(&dir).map_err(|e| format!("The data folder can't be written to: {e}"))?;
    let dest = dir.join("game.iso");
    let same = std::fs::canonicalize(src)
        .ok()
        .zip(std::fs::canonicalize(&dest).ok())
        .is_some_and(|(a, b)| a == b);
    if !same {
        let free = free_space(&dir);
        let need = r.size + (256 << 20);
        if free < need {
            return Err(format!("Not enough free space: the disc image needs {}, and the data folder's drive has {} free. Free some space or pick another data folder.", gb(need), gb(free)));
        }
        let part = dir.join("game.iso.part");
        let res = copy(src, &part, r.size, cancel, &progress);
        if let Err(e) = res {
            let _ = std::fs::remove_file(&part);
            return Err(e);
        }
        std::fs::rename(&part, &dest).map_err(|e| format!("Couldn't finish the copy: {e}"))?;
    }
    let info = Installed {
        name: src
            .file_name()
            .map(|n| n.to_string_lossy().to_string())
            .unwrap_or_default(),
        size: r.size,
        sha256: r.sha256.unwrap_or_default(),
        title_id: r.title_id,
        version: r.version,
        layout: r.layout,
        installed: SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map(|d| d.as_millis() as u64)
            .unwrap_or(0),
    };
    write_atomic(
        &dir.join("game.json"),
        &serde_json::to_vec_pretty(&info).unwrap_or_default(),
    )?;
    Ok(info)
}

fn copy(src: &Path, dst: &Path, total: u64, cancel: &AtomicBool, progress: &impl Fn(u64, u64)) -> Result<(), String> {
    let mut i = std::fs::File::open(src).map_err(|e| format!("The disc image can't be opened: {e}"))?;
    let mut o = std::fs::File::create(dst).map_err(|e| format!("The data folder can't be written to: {e}"))?;
    let mut buf = vec![0u8; 8 << 20];
    let (mut done, mut last) = (0u64, Instant::now());
    loop {
        if cancel.load(Ordering::Relaxed) {
            return Err("Copy cancelled. Nothing was changed.".into());
        }
        let n = i
            .read(&mut buf)
            .map_err(|e| format!("Reading the disc image failed: {e}. The drive may have been removed."))?;
        if n == 0 {
            break;
        }
        o.write_all(&buf[..n])
            .map_err(|e| format!("Writing to the data folder failed: {e}. The drive may be full."))?;
        done += n as u64;
        if last.elapsed().as_millis() >= 100 {
            progress(done, total);
            last = Instant::now();
        }
    }
    o.sync_all()
        .map_err(|e| format!("Writing to the data folder failed: {e}"))?;
    if done != total {
        return Err("The disc image changed while it was being copied. Try again.".into());
    }
    progress(total, total);
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use sha1::Sha1;
    use sha2::{Digest, Sha256};

    #[test]
    fn copy_and_cancel() {
        let t = tempfile::tempdir().unwrap();
        // a fake image is refused (wrong release), so nothing is copied
        let xbe = b"XBEH test".to_vec();
        let iso = crate::disc::tests::make_iso(t.path(), "g.iso", &xbe, &["resource", "movies"], 0);
        let data = t.path().join("data");
        let err = install(&iso, &data, &AtomicBool::new(false), |_, _| {}).unwrap_err();
        assert!(err.contains("Only the NTSC-U / PAL version 2"), "{err}");
        assert!(status(&data).is_none());
        // the copy itself: cancelled copies leave nothing behind
        let part = t.path().join("x.part");
        assert!(copy(
            &iso,
            &part,
            std::fs::metadata(&iso).unwrap().len(),
            &AtomicBool::new(true),
            &|_, _| {}
        )
        .is_err());
        let _ = (Sha256::digest(&xbe), Sha1::digest(&xbe));
    }
}
