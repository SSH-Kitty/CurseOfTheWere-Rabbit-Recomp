//! Reads an Xbox disc image (plain XISO or a full Redump dump) without extracting it, and checks that it is
//! the release this build was made from. Everything read from the file is bounds-checked: a damaged or
//! hostile image can only produce a "not an Xbox disc" answer, never a crash or a read outside the file.

use serde::Serialize;
use sha1::Sha1;
use sha2::{Digest, Sha256};
use std::fs::File;
use std::io::{Read, Seek, SeekFrom};
use std::path::Path;

const SECTOR: u64 = 2048;
const MAGIC: &[u8; 20] = b"MICROSOFT*XBOX*MEDIA";
/// Where the game partition starts: plain XISO, then Redump XGD1 / XGD2 / XGD3.
const OFFSETS: [u64; 4] = [0, 0x1830_0000, 0x0FD9_0000, 0x0208_0000];
const MAX_TABLE: u32 = 4 << 20; // a directory table larger than 4 MB isn't a real disc
const MAX_ENTRIES: usize = 200_000;
const MAX_XBE: u32 = 64 << 20;

/// The release this build is made from (NTSC-U / PAL, version 2, title KN-052).
pub const SUPPORTED_SHA256: &str = "0d301e48eaf590c9917b99bde38a049df4270ca074e5e7fe3f66f872be641ea6";
pub const SUPPORTED_SHA1: &str = "f0d1b278902adf4a825b7aa15aabc66e6cccfcf2";

#[derive(Serialize, Debug, Clone, PartialEq)]
#[serde(rename_all = "camelCase")]
pub struct CheckResult {
    /// "ok", "not_iso", "not_xbox", "other_release", "missing_files" or "read_error"
    pub kind: String,
    /// What to tell the user, in plain words.
    pub message: String,
    pub title: Option<String>,
    pub title_id: Option<String>,
    pub version: Option<u32>,
    pub sha256: Option<String>,
    pub size: u64,
    /// "XISO" or "Redump"
    pub layout: Option<String>,
}

impl CheckResult {
    fn fail(kind: &str, message: String, size: u64) -> Self {
        CheckResult {
            kind: kind.into(),
            message,
            title: None,
            title_id: None,
            version: None,
            sha256: None,
            size,
            layout: None,
        }
    }
}

struct Entry {
    name: String,
    sector: u32,
    size: u32,
    is_dir: bool,
}

struct Image {
    f: File,
    len: u64,
    part: u64,
}

impl Image {
    fn read_at(&mut self, off: u64, buf: &mut [u8]) -> std::io::Result<bool> {
        if off.checked_add(buf.len() as u64).is_none_or(|end| end > self.len) {
            return Ok(false);
        }
        self.f.seek(SeekFrom::Start(off))?;
        self.f.read_exact(buf)?;
        Ok(true)
    }

    /// Reads one directory table and returns its entries (one level, not recursive).
    fn dir(&mut self, sector: u32, size: u32) -> std::io::Result<Option<Vec<Entry>>> {
        if size == 0 {
            return Ok(Some(vec![]));
        }
        if size > MAX_TABLE {
            return Ok(None);
        }
        let mut table = vec![0u8; size as usize];
        if !self.read_at(self.part + sector as u64 * SECTOR, &mut table)? {
            return Ok(None);
        }
        let mut out = vec![];
        let mut stack = vec![0usize];
        let mut seen = std::collections::HashSet::new();
        while let Some(idx) = stack.pop() {
            let off = idx * 4;
            if !seen.insert(off) || out.len() > MAX_ENTRIES || off + 14 > table.len() {
                return Ok(None); // loops or entries past the table end: not a real directory
            }
            let left = u16::from_le_bytes([table[off], table[off + 1]]);
            let right = u16::from_le_bytes([table[off + 2], table[off + 3]]);
            let start = u32::from_le_bytes(table[off + 4..off + 8].try_into().unwrap());
            let length = u32::from_le_bytes(table[off + 8..off + 12].try_into().unwrap());
            let attr = table[off + 12];
            let nlen = table[off + 13] as usize;
            if off + 14 + nlen > table.len() || nlen == 0 {
                return Ok(None);
            }
            let name = String::from_utf8_lossy(&table[off + 14..off + 14 + nlen]).to_string();
            if name == "." || name == ".." || name.contains('/') || name.contains('\\') {
                return Ok(None);
            }
            out.push(Entry {
                name,
                sector: start,
                size: length,
                is_dir: attr & 0x10 != 0,
            });
            for child in [left, right] {
                if child != 0 && child != 0xFFFF {
                    stack.push(child as usize);
                }
            }
        }
        Ok(Some(out))
    }
}

fn hex(b: &[u8]) -> String {
    b.iter().map(|x| format!("{x:02x}")).collect()
}

/// Title, title id and version from an XBE's certificate, when the header looks sane.
fn xbe_info(xbe: &[u8]) -> (Option<String>, Option<String>, Option<u32>) {
    let rd = |o: usize| xbe.get(o..o + 4).map(|s| u32::from_le_bytes(s.try_into().unwrap()));
    if xbe.get(0..4) != Some(b"XBEH") {
        return (None, None, None);
    }
    let (Some(base), Some(cert_addr)) = (rd(0x104), rd(0x118)) else {
        return (None, None, None);
    };
    let Some(cert) = cert_addr.checked_sub(base).map(|c| c as usize) else {
        return (None, None, None);
    };
    let id = rd(cert + 8).map(|v| {
        let pub_ = [(v >> 24) as u8, (v >> 16) as u8];
        if pub_.iter().all(|c| c.is_ascii_uppercase()) {
            format!("{}{}-{:03}", pub_[0] as char, pub_[1] as char, v & 0xffff)
        } else {
            format!("{v:08X}")
        }
    });
    let title = xbe.get(cert + 12..cert + 12 + 80).map(|raw| {
        let w: Vec<u16> = raw
            .chunks(2)
            .map(|c| u16::from_le_bytes([c[0], c[1]]))
            .take_while(|&c| c != 0)
            .collect();
        String::from_utf16_lossy(&w).trim().to_string()
    });
    (title.filter(|t| !t.is_empty()), id, rd(cert + 0xAC))
}

/// Checks a disc image. `expect` is (SHA-256, SHA-1) of the supported default.xbe.
pub fn check(path: &Path, expect: (&str, &str)) -> CheckResult {
    let name = path
        .file_name()
        .map(|n| n.to_string_lossy().to_string())
        .unwrap_or_default();
    if !name.to_lowercase().ends_with(".iso") {
        return CheckResult::fail(
            "not_iso",
            format!("{name} isn't an .iso file. Only a dump of the original Xbox disc (.iso) is accepted."),
            0,
        );
    }
    let meta = match std::fs::metadata(path) {
        Ok(m) if m.is_file() => m,
        Ok(_) => return CheckResult::fail("not_iso", format!("{name} isn't a file."), 0),
        Err(e) => return CheckResult::fail("read_error", format!("{name} can't be opened: {e}."), 0),
    };
    let len = meta.len();
    let f = match File::open(path) {
        Ok(f) => f,
        Err(e) => return CheckResult::fail("read_error", format!("{name} can't be opened: {e}."), len),
    };
    match check_open(Image { f, len, part: 0 }, &name, expect) {
        Ok(r) => r,
        Err(e) => CheckResult::fail(
            "read_error",
            format!("{name} couldn't be read to the end ({e}). The file may be damaged or still downloading."),
            len,
        ),
    }
}

fn check_open(mut img: Image, name: &str, expect: (&str, &str)) -> std::io::Result<CheckResult> {
    let len = img.len;
    let mut found = None;
    for off in OFFSETS {
        let mut m = [0u8; 20];
        if img.read_at(off + 32 * SECTOR, &mut m)? && &m == MAGIC {
            found = Some(off);
            break;
        }
    }
    let Some(part) = found else {
        return Ok(CheckResult::fail(
            "not_xbox",
            format!("{name} isn't an Xbox disc image. Use a dump of the original Xbox game disc."),
            len,
        ));
    };
    img.part = part;
    let mut vd = [0u8; 8];
    img.read_at(part + 32 * SECTOR + 20, &mut vd)?;
    let root_sector = u32::from_le_bytes(vd[0..4].try_into().unwrap());
    let root_size = u32::from_le_bytes(vd[4..8].try_into().unwrap());
    let Some(root) = img.dir(root_sector, root_size)? else {
        return Ok(CheckResult::fail(
            "not_xbox",
            format!("{name} looks like an Xbox disc, but its folders can't be read. The dump may be damaged."),
            len,
        ));
    };
    let find = |n: &str| root.iter().find(|e| e.name.eq_ignore_ascii_case(n));
    let Some(xbe) = find("default.xbe").filter(|e| !e.is_dir && e.size > 0 && e.size <= MAX_XBE) else {
        return Ok(CheckResult::fail(
            "not_xbox",
            format!("{name} is an Xbox disc but has no game program (default.xbe)."),
            len,
        ));
    };
    let mut data = vec![0u8; xbe.size as usize];
    if !img.read_at(part + xbe.sector as u64 * SECTOR, &mut data)? {
        return Ok(CheckResult::fail(
            "read_error",
            format!("{name} is cut short: the game program runs past the end of the file. The dump may be incomplete."),
            len,
        ));
    }
    let sha256 = hex(&Sha256::digest(&data));
    let sha1 = hex(&Sha1::digest(&data));
    let (title, title_id, version) = xbe_info(&data);
    let layout = Some(if part == 0 { "XISO" } else { "Redump" }.to_string());
    let base = CheckResult {
        kind: String::new(),
        message: String::new(),
        title: title.clone(),
        title_id: title_id.clone(),
        version,
        sha256: Some(sha256.clone()),
        size: len,
        layout,
    };
    if sha256 != expect.0 && sha1 != expect.1 {
        let what = match (&title, &title_id, version) {
            (Some(t), Some(id), Some(v)) => format!("{t} ({id}, version {v})"),
            (Some(t), _, _) => t.clone(),
            _ => "a different game or release".into(),
        };
        return Ok(CheckResult {
            kind: "other_release".into(),
            message: format!("This disc is {what}. Only the NTSC-U / PAL version 2 release of The Curse of the Were-Rabbit (KN-052) works with this build. Nothing was copied."),
            ..base
        });
    }
    for folder in ["resource", "movies"] {
        if !find(folder).is_some_and(|e| e.is_dir) {
            return Ok(CheckResult { kind: "missing_files".into(), message: format!("The game program is right, but the {folder} folder is missing from {name}. The dump is incomplete."), ..base });
        }
    }
    Ok(CheckResult {
        kind: "ok".into(),
        message: "The supported release: NTSC-U / PAL version 2 (KN-052).".into(),
        ..base
    })
}

#[cfg(test)]
pub mod tests {
    use super::*;
    use std::io::Write;

    /// Builds a tiny XISO: default.xbe plus the given folders in the root.
    pub fn make_iso(dir: &Path, name: &str, xbe: &[u8], folders: &[&str], part: u64) -> std::path::PathBuf {
        let mut root = vec![];
        let mut entries: Vec<(String, u32, u32, u8)> = vec![("default.xbe".into(), 40, xbe.len() as u32, 0x20)];
        for (i, f) in folders.iter().enumerate() {
            entries.push((f.to_string(), 50 + i as u32, 0, 0x10));
        }
        // a right-leaning chain: each entry's right child is the next one
        let mut offs = vec![];
        for (n, _, _, _) in &entries {
            offs.push(root.len());
            let pad = (14 + n.len() + 3) & !3;
            root.resize(root.len() + pad, 0xFF);
        }
        for (i, (n, s, l, a)) in entries.iter().enumerate() {
            let o = offs[i];
            let right = offs.get(i + 1).map(|x| (x / 4) as u16).unwrap_or(0);
            root[o..o + 2].copy_from_slice(&0u16.to_le_bytes());
            root[o + 2..o + 4].copy_from_slice(&right.to_le_bytes());
            root[o + 4..o + 8].copy_from_slice(&s.to_le_bytes());
            root[o + 8..o + 12].copy_from_slice(&l.to_le_bytes());
            root[o + 12] = *a;
            root[o + 13] = n.len() as u8;
            root[o + 14..o + 14 + n.len()].copy_from_slice(n.as_bytes());
        }
        let mut img = vec![0u8; (part + 60 * SECTOR) as usize];
        let vd = (part + 32 * SECTOR) as usize;
        img[vd..vd + 20].copy_from_slice(MAGIC);
        img[vd + 20..vd + 24].copy_from_slice(&33u32.to_le_bytes());
        img[vd + 24..vd + 28].copy_from_slice(&(root.len() as u32).to_le_bytes());
        let r = (part + 33 * SECTOR) as usize;
        img[r..r + root.len()].copy_from_slice(&root);
        let x = (part + 40 * SECTOR) as usize;
        img[x..x + xbe.len()].copy_from_slice(xbe);
        let p = dir.join(name);
        File::create(&p).unwrap().write_all(&img).unwrap();
        p
    }

    fn expect_for(xbe: &[u8]) -> (String, String) {
        (hex(&Sha256::digest(xbe)), hex(&Sha1::digest(xbe)))
    }

    #[test]
    fn accepts_the_right_release_in_both_layouts() {
        let t = tempfile::tempdir().unwrap();
        let xbe = b"XBEH pretend game program".to_vec();
        let (a, b) = expect_for(&xbe);
        for (i, part) in [0u64, 0x2080000].iter().enumerate() {
            let p = make_iso(t.path(), &format!("g{i}.iso"), &xbe, &["resource", "movies"], *part);
            let r = check(&p, (&a, &b));
            assert_eq!(r.kind, "ok", "{}", r.message);
            assert_eq!(r.layout.as_deref(), Some(if *part == 0 { "XISO" } else { "Redump" }));
        }
    }

    #[test]
    fn refuses_other_cases() {
        let t = tempfile::tempdir().unwrap();
        let xbe = b"XBEH something else".to_vec();
        let p = make_iso(t.path(), "other.iso", &xbe, &["resource", "movies"], 0);
        assert_eq!(check(&p, (SUPPORTED_SHA256, SUPPORTED_SHA1)).kind, "other_release");
        let (a, b) = expect_for(&xbe);
        let p = make_iso(t.path(), "partial.iso", &xbe, &["resource"], 0);
        assert_eq!(check(&p, (&a, &b)).kind, "missing_files");
        std::fs::write(t.path().join("junk.iso"), vec![7u8; 200_000]).unwrap();
        assert_eq!(check(&t.path().join("junk.iso"), (&a, &b)).kind, "not_xbox");
        std::fs::write(t.path().join("game.zip"), b"PK").unwrap();
        assert_eq!(check(&t.path().join("game.zip"), (&a, &b)).kind, "not_iso");
        // cut short: the image ends inside the volume descriptor
        let full = std::fs::read(make_iso(t.path(), "cut.iso", &xbe, &["resource", "movies"], 0)).unwrap();
        std::fs::write(t.path().join("cut2.iso"), &full[..(33 * SECTOR) as usize]).unwrap();
        assert_ne!(check(&t.path().join("cut2.iso"), (&a, &b)).kind, "ok");
    }

    #[test]
    fn survives_garbage_tables() {
        let t = tempfile::tempdir().unwrap();
        let xbe = b"XBEH x".to_vec();
        let (a, b) = expect_for(&xbe);
        let p = make_iso(t.path(), "bad.iso", &xbe, &["resource", "movies"], 0);
        let mut img = std::fs::read(&p).unwrap();
        // point the first entry's right child at itself (a loop) and give it a huge name length
        let r = (33 * SECTOR) as usize;
        img[r + 2] = 0;
        img[r + 13] = 250;
        std::fs::write(&p, &img).unwrap();
        assert_eq!(check(&p, (&a, &b)).kind, "not_xbox");
    }
}

#[cfg(test)]
mod real {
    /// Checks a real dump: `COTWR_ISO=/path/game.iso cargo test real_iso -- --ignored --nocapture`
    #[test]
    #[ignore]
    fn real_iso() {
        let p = std::env::var("COTWR_ISO").expect("set COTWR_ISO");
        let t = std::time::Instant::now();
        let r = super::check(
            std::path::Path::new(&p),
            (super::SUPPORTED_SHA256, super::SUPPORTED_SHA1),
        );
        println!("{r:#?} in {:?}", t.elapsed());
        assert_eq!(r.kind, "ok");
    }
}
