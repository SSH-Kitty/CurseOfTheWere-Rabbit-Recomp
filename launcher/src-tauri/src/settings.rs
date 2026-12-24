//! Reads and writes a profile's `settings.toml`, the file the game itself reads at start.
//! Only plain values are written (booleans, whole numbers, text), plus the `[keys]` table of key binds.
//! toml_edit keeps the file's layout and any keys the launcher doesn't know about.

use crate::paths::write_atomic;
use serde_json::{Map, Value};
use std::path::Path;
use toml_edit::{Array, DocumentMut, Item};

fn valid_key(k: &str) -> bool {
    (1..=40).contains(&k.len())
        && k.bytes()
            .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'_')
}

/// The profile's settings; a missing file is an empty one. A file with a mistake in it is an error, so a change
/// made in the launcher never writes over the player's own edits.
fn load(profile_dir: &Path) -> Result<DocumentMut, String> {
    match std::fs::read_to_string(profile_dir.join("settings.toml")) {
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(DocumentMut::new()),
        Err(e) => Err(format!("settings.toml can't be read: {e}")),
        Ok(text) => text.parse().map_err(|e: toml_edit::TomlError| {
            format!("settings.toml has a mistake in it, so it was left as it is. Fix it in a text editor, or use Reset in Configure.\n\n{e}")
        }),
    }
}

fn store(profile_dir: &Path, doc: &DocumentMut) -> Result<(), String> {
    write_atomic(&profile_dir.join("settings.toml"), doc.to_string().as_bytes())
}

/// Every setting in the file as JSON. Key binds come back under "keys" as lists of key names.
pub fn get(profile_dir: &Path) -> Value {
    // a file with a mistake shows as defaults; changing a setting then says what's wrong
    let doc = load(profile_dir).unwrap_or_default();
    let mut out = Map::new();
    for (k, item) in doc.iter() {
        if k == "keys" {
            let mut keys = Map::new();
            if let Some(t) = item.as_table_like() {
                for (target, v) in t.iter() {
                    let list: Vec<Value> = match v.as_value() {
                        Some(toml_edit::Value::Array(a)) => a
                            .iter()
                            .filter_map(|x| x.as_str().map(|s| Value::String(s.into())))
                            .collect(),
                        Some(toml_edit::Value::String(s)) => vec![Value::String(s.value().clone())],
                        _ => vec![],
                    };
                    keys.insert(target.to_string(), Value::Array(list));
                }
            }
            out.insert("keys".into(), Value::Object(keys));
        } else if let Some(v) = item.as_value() {
            let j = match v {
                toml_edit::Value::Boolean(b) => Value::Bool(*b.value()),
                toml_edit::Value::Integer(i) => Value::from(*i.value()),
                toml_edit::Value::String(s) => Value::String(s.value().clone()),
                toml_edit::Value::Float(f) => Value::from(*f.value()),
                _ => continue,
            };
            out.insert(k.to_string(), j);
        }
    }
    Value::Object(out)
}

/// Sets one top-level setting. Only booleans, whole numbers and short text are accepted.
pub fn set(profile_dir: &Path, key: &str, value: &Value) -> Result<(), String> {
    if !valid_key(key) || key == "keys" {
        return Err(format!("\"{key}\" isn't a setting the game knows."));
    }
    let v: toml_edit::Value = match value {
        Value::Bool(b) => (*b).into(),
        Value::Number(n) if n.is_i64() => n.as_i64().unwrap().into(),
        Value::String(s) if s.len() <= 200 && !s.chars().any(|c| c.is_control()) => s.as_str().into(),
        _ => return Err(format!("That value can't be saved for \"{key}\".")),
    };
    let mut doc = load(profile_dir)?;
    doc[key] = Item::Value(v);
    store(profile_dir, &doc)
}

/// Removes settings so the game uses its own defaults for them.
pub fn reset(profile_dir: &Path, keys: &[String]) -> Result<(), String> {
    // Reset is also the way out of a file with a mistake in it: then it starts over from an empty one
    let mut doc = load(profile_dir).unwrap_or_default();
    for k in keys {
        if valid_key(k) {
            doc.remove(k);
        }
    }
    store(profile_dir, &doc)
}

/// Sets the key binds for one action (for example "move_up" = ["W"]). An empty list clears it.
pub fn set_keys(profile_dir: &Path, target: &str, keys: &[String]) -> Result<(), String> {
    if !valid_key(target)
        || keys.len() > 8
        || keys
            .iter()
            .any(|k| k.is_empty() || k.len() > 16 || !k.chars().all(|c| c.is_ascii_alphanumeric()))
    {
        return Err("That key bind can't be saved.".into());
    }
    let mut doc = load(profile_dir)?;
    if !doc.contains_table("keys") {
        // keys = { ... } written inline by hand becomes a normal table, keeping its binds
        let kept = doc
            .get_mut("keys")
            .and_then(Item::as_inline_table_mut)
            .map(std::mem::take);
        doc["keys"] = Item::Table(kept.map(toml_edit::InlineTable::into_table).unwrap_or_default());
    }
    let mut arr = Array::new();
    for k in keys {
        arr.push(k.as_str());
    }
    doc["keys"][target] = toml_edit::value(arr);
    store(profile_dir, &doc)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn round_trip_keeps_unknown_keys() {
        let t = tempfile::tempdir().unwrap();
        let d = t.path();
        std::fs::write(
            d.join("settings.toml"),
            "# my notes\nfuture_option = \"kept\"\nvsync = true\n",
        )
        .unwrap();
        set(d, "vsync", &Value::Bool(false)).unwrap();
        set(d, "fps_cap", &Value::from(144)).unwrap();
        set(d, "display_mode", &Value::from("windowed")).unwrap();
        set_keys(d, "move_up", &["W".into(), "Up".into()]).unwrap();
        let text = std::fs::read_to_string(d.join("settings.toml")).unwrap();
        assert!(text.contains("# my notes") && text.contains("future_option"));
        let v = get(d);
        assert_eq!(v["vsync"], Value::Bool(false));
        assert_eq!(v["fps_cap"], Value::from(144));
        assert_eq!(v["keys"]["move_up"][1], Value::from("Up"));
        reset(d, &["fps_cap".into()]).unwrap();
        assert!(get(d).get("fps_cap").is_none());
    }

    #[test]
    fn refuses_bad_input() {
        let t = tempfile::tempdir().unwrap();
        assert!(set(t.path(), "../x", &Value::Bool(true)).is_err());
        assert!(set(t.path(), "vsync", &Value::Array(vec![])).is_err());
        assert!(set(t.path(), "join_ip", &Value::from("a\nb")).is_err());
        assert!(set_keys(t.path(), "a", &["Enter; rm".into()]).is_err());
    }

    #[test]
    fn a_broken_file_is_never_overwritten() {
        let t = tempfile::tempdir().unwrap();
        let broken = "vsync = true\nwidth = = 3\n";
        std::fs::write(t.path().join("settings.toml"), broken).unwrap();
        assert!(set(t.path(), "vsync", &Value::Bool(false)).is_err());
        assert!(set_keys(t.path(), "jump", &["Space".into()]).is_err());
        assert_eq!(std::fs::read_to_string(t.path().join("settings.toml")).unwrap(), broken);
        assert!(get(t.path()).as_object().unwrap().is_empty(), "shown as defaults");
        std::fs::write(t.path().join("settings.toml"), "keys = { jump = [\"Space\"] }\n").unwrap();
        set_keys(t.path(), "fire", &["F".into()]).unwrap();
        let v = get(t.path());
        assert_eq!(
            (v["keys"]["jump"][0].as_str(), v["keys"]["fire"][0].as_str()),
            (Some("Space"), Some("F"))
        );
    }
}
