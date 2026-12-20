//! The shader settings of one program and the socket through which the session changes them.
//!
//! The OpenGL hook and the Vulkan layer answer the same requests on a socket in
//! `$XDG_RUNTIME_DIR/gamer-shader/`, so the `apply` procedure changes the appearance of every program
//! the same way.

use std::io::{BufRead, BufReader, Write};
use std::os::unix::net::UnixListener;
use std::path::PathBuf;
use std::sync::Mutex;
use std::time::{Duration, Instant};

/// What the control socket asks for, and what the drawing thread last did about it.
pub struct Wanted {
    pub presets: Vec<String>,
    pub parameters: Vec<(String, f32)>,
    pub enabled: bool,
    /// Raised by every change to `presets`; a `Renderer` reloads its presets when its copy differs.
    pub presets_version: u64,
    /// Raised by every change at all; `applied_version` follows it once a frame has been drawn with the change.
    pub version: u64,
    pub applied_version: u64,
    pub status: String,
}

static WANTED: Mutex<Wanted> = Mutex::new(Wanted {
    presets: Vec::new(),
    parameters: Vec::new(),
    enabled: true,
    presets_version: 0,
    version: 0,
    applied_version: 0,
    status: String::new(),
});

pub fn wanted() -> std::sync::MutexGuard<'static, Wanted> {
    WANTED
        .lock()
        .unwrap_or_else(|poisoned| poisoned.into_inner())
}

/// What `WANTED` held at the last swap, so that a draw does not take the lock.
#[derive(Default, Clone)]
pub struct Settings {
    pub version: u64,
    pub enabled: bool,
    pub presets: Vec<String>,
    pub presets_version: u64,
    pub parameters: Vec<(String, f32)>,
}

/// Returns the settings and request version for the next frame together.
pub fn current_settings() -> Settings {
    let wanted = wanted();
    Settings {
        version: wanted.version,
        enabled: wanted.enabled,
        presets: wanted.presets.clone(),
        presets_version: wanted.presets_version,
        parameters: wanted.parameters.clone(),
    }
}

/// Records that a frame was drawn with the settings of `version`, and what happened if anything did.
/// A request on the control socket waits for this before it answers.
pub fn applied(version: u64, status: Option<String>) {
    let mut wanted = wanted();
    // A second window can finish an earlier frame after the player selected a different preset.
    if version != wanted.version {
        return;
    }
    if let Some(status) = status {
        wanted.status = status;
    }
    if !wanted.enabled || wanted.presets.is_empty() || !wanted.status.is_empty() {
        wanted.applied_version = version;
    }
}

/// The size of one screen of the system in its own pixels, from `GAMER_SHADER_SOURCE_RES` (such as `256x192`).
pub fn native_size() -> Option<(u32, u32)> {
    let text = std::env::var("GAMER_SHADER_SOURCE_RES").ok()?;
    let (width, height) = text.split_once('x')?;
    Some((width.trim().parse().ok()?, height.trim().parse().ok()?))
        .filter(|&(width, height)| width > 0 && height > 0)
}

/// Opens the control socket and answers it from a thread of its own. The first preset comes from `GAMER_SHADER_PRESET`.
/// `renderer` is `opengl` or `vulkan`; it names the socket and is reported in every answer.
pub fn start_control_socket(renderer: &'static str) {
    if let Ok(preset) = std::env::var("GAMER_SHADER_PRESET") {
        let mut wanted = wanted();
        wanted.presets = vec![preset];
        wanted.presets_version = 1;
        wanted.version = 1;
    }
    let Some(runtime_directory) = std::env::var_os("XDG_RUNTIME_DIR") else {
        return;
    };
    let directory = PathBuf::from(runtime_directory).join("gamer-shader");
    let path = directory.join(format!("{renderer}-{}.sock", std::process::id()));
    let _ = std::fs::create_dir_all(&directory);
    let _ = std::fs::remove_file(&path);
    let Ok(listener) = UnixListener::bind(&path) else {
        return;
    };
    std::thread::spawn(move || {
        for connection in listener.incoming().flatten() {
            let mut line = String::new();
            if BufReader::new(&connection).read_line(&mut line).is_err() {
                continue;
            }
            let answer = answer_request(&line, renderer);
            let _ = (&connection).write_all(format!("{answer}\n").as_bytes());
        }
    });
}

/// Carries out one request from the control socket and returns the answer, which holds the whole state.
///
/// The requests are `load_presets` with `paths`, `set_param` with `name` and `value`,
/// `set_enabled` with `enabled`. Any other request only reports the state.
fn answer_request(line: &str, renderer: &str) -> serde_json::Value {
    let request: serde_json::Value = serde_json::from_str(line).unwrap_or_default();
    let mut error = None;
    let version = {
        let mut wanted = wanted();
        match request["cmd"].as_str().unwrap_or("") {
            "load_presets" => match request["paths"].as_array() {
                Some(paths) => {
                    wanted.presets = paths
                        .iter()
                        .filter_map(|path| path.as_str().map(str::to_string))
                        .collect();
                    wanted.parameters.clear();
                    wanted.status.clear();
                    wanted.presets_version += 1;
                    wanted.version += 1;
                }
                None => error = Some("load_presets needs paths"),
            },
            "set_param" => match (request["name"].as_str(), request["value"].as_f64()) {
                (Some(name), Some(value)) => {
                    wanted.parameters.push((name.to_string(), value as f32));
                    wanted.version += 1;
                }
                _ => error = Some("set_param needs name and value"),
            },
            "set_enabled" => match request["enabled"].as_bool() {
                Some(enabled) => {
                    wanted.enabled = enabled;
                    wanted.version += 1;
                }
                None => error = Some("set_enabled needs enabled"),
            },
            _ => {}
        }
        wanted.version
    };
    // The change is drawn by the program's own thread at its next swap, so the answer waits for that.
    let deadline = Instant::now() + Duration::from_secs(2);
    while wanted().applied_version < version && Instant::now() < deadline {
        std::thread::sleep(Duration::from_millis(5));
    }
    let wanted = wanted();
    serde_json::json!({
        "ok": error.is_none() && (!wanted.enabled || wanted.presets.is_empty() || wanted.status.starts_with("running ")),
        "error": error,
        "renderer": renderer,
        "enabled": wanted.enabled,
        "presets": wanted.presets,
        "parameters": wanted.parameters.iter().map(|(name, value)| (name.clone(), serde_json::json!(value))).collect::<serde_json::Map<_, _>>(),
        "applied": wanted.applied_version >= version,
        "status": wanted.status,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn preset_replies_follow_the_frame_that_used_the_request() {
        let initial = current_settings();
        applied(initial.version, Some("running previous".into()));
        for (preset, status, succeeds) in [
            ("unsupported", "unsupported OpenGL context: 2.1", false),
            ("missing", "error loading missing", false),
            ("scanline", "running scanline", true),
        ] {
            let previous = current_settings();
            let request = serde_json::json!({"cmd": "load_presets", "paths": [preset]});
            let reply = std::thread::spawn(move || answer_request(&request.to_string(), "test"));
            let deadline = Instant::now() + Duration::from_secs(2);
            while current_settings().version == previous.version {
                assert!(Instant::now() < deadline);
                std::thread::yield_now();
            }
            let frame = current_settings();
            assert_eq!(frame.presets, [preset]);
            applied(previous.version, Some("running previous".into()));
            applied(frame.version, None);
            assert!(wanted().status.is_empty());
            assert_eq!(wanted().applied_version, previous.version);
            applied(frame.version, Some(status.into()));
            applied(previous.version, Some("error from an older window".into()));
            let reply = reply.join().unwrap();
            assert_eq!(reply["applied"], true);
            assert_eq!(reply["ok"], succeeds);
            assert_eq!(reply["status"], status);
        }
    }
}
