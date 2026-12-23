//! The state folder: where the agent keeps its enrollment, configuration, journal and work files.

use std::collections::HashMap;
use std::fs;
use std::io::{self, Write};
use std::path::{Path, PathBuf};

use serde::de::DeserializeOwned;
use serde::{Deserialize, Serialize};

/// The answer of the enroll endpoint, plus the backend address the agent enrolled with.
#[derive(Serialize, Deserialize, Clone)]
pub struct Enrollment {
    pub backend: String,
    pub arcade_id: String,
    pub credential: String,
    pub redis_url: String,
    pub redis_channel: String,
}

/// Optional `config.json` in the state folder.
#[derive(Deserialize, Default, Clone)]
#[serde(default)]
pub struct Config {
    /// Name or path of the `uv` program for host commands. `None` means `uv` from `PATH`.
    pub uv: Option<String>,
    /// Extra public keys, `key_id` to base64 Ed25519 public key. Read only with the `test-keys` feature.
    pub test_keys: HashMap<String, String>,
}

/// `environment.json`, written by the boot procedure when the environment is ready.
#[derive(Deserialize, Clone, Debug, PartialEq)]
pub struct EnvironmentDescriptor {
    pub boot_id: String,
    /// The host storage slot belongs to one live session. Legacy descriptors omit it.
    pub slot: Option<u32>,
    /// UDP port forwarded by the host. The guest always listens on its own port.
    pub stream_port: Option<u16>,
    pub transport: Transport,
    /// The host service invocation that owns this Linux environment. VM descriptors omit it.
    pub linux_instance: Option<String>,
    pub host: Option<String>,
    pub port: Option<u16>,
    pub user: Option<String>,
    pub identity_file: Option<String>,
    pub host_key: Option<String>,
    /// Which systemd manager runs the units. `System` when the field is absent.
    #[serde(default)]
    pub systemd: SystemdScope,
    /// Value of `GAMER_STATE_DIR` inside the environment.
    #[serde(default = "default_environment_state_dir")]
    pub state_dir: String,
}

fn default_environment_state_dir() -> String {
    "/var/lib/gamer".to_string()
}

#[derive(Deserialize, Clone, Copy, Debug, PartialEq)]
#[serde(rename_all = "lowercase")]
pub enum Transport {
    Ssh,
}

#[derive(Deserialize, Clone, Copy, Debug, PartialEq, Default)]
#[serde(rename_all = "lowercase")]
pub enum SystemdScope {
    #[default]
    System,
    User,
}

/// Paths inside the state folder.
#[derive(Clone, Debug)]
pub struct StateDir {
    pub root: PathBuf,
}

impl StateDir {
    /// Uses `explicit` when given, otherwise the per-OS default folder.
    pub fn new(explicit: Option<PathBuf>) -> Self {
        Self {
            root: explicit.unwrap_or_else(default_state_dir),
        }
    }

    pub fn enrollment_file(&self) -> PathBuf {
        self.root.join("enrollment.json")
    }

    /// Moves an older agent's enrollment without replacing a newer credential.
    pub fn migrate_enrollment(&self) -> io::Result<()> {
        let current = self.enrollment_file();
        let legacy = self.root.join("enrolment.json");
        if current.try_exists()? || !legacy.try_exists()? {
            return Ok(());
        }

        // Leave unreadable state in place rather than treating the arcade as new.
        if !legacy.symlink_metadata()?.is_file() {
            return Err(io::Error::other("expected a regular enrollment file"));
        }
        serde_json::from_slice::<Enrollment>(&fs::read(&legacy)?)
            .map_err(|_| io::Error::new(io::ErrorKind::InvalidData, "invalid legacy enrollment"))?;
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            fs::set_permissions(&legacy, fs::Permissions::from_mode(0o600))?;
        }

        // Unlike rename, a hard link cannot overwrite a concurrent enrollment. A restart with both names uses the new one.
        fs::hard_link(&legacy, current)?;
        fs::remove_file(legacy)
    }

    pub fn config_file(&self) -> PathBuf {
        self.root.join("config.json")
    }

    pub fn environment_file(&self) -> PathBuf {
        self.root.join("environment.json")
    }

    pub fn known_hosts_file(&self) -> PathBuf {
        self.root.join("known_hosts")
    }

    /// The log of the `tray` subcommand. `run` logs to standard error instead.
    pub fn log_file(&self) -> PathBuf {
        self.root.join("agent.log")
    }

    /// Folder of the journal files, one `<command_id>.json` per command.
    pub fn journal_dir(&self) -> PathBuf {
        self.root.join("commands")
    }

    /// Folder of one host command's script, parameters, secrets, log and exit files.
    pub fn work_dir(&self, command_id: &str) -> PathBuf {
        self.root.join("work").join(command_id)
    }

    /// Returns the configuration, or the default one when `config.json` does not exist.
    pub fn load_config(&self) -> io::Result<Config> {
        Ok(read_json(&self.config_file())?.unwrap_or_default())
    }

    /// Read only a legacy, unscoped endpoint.
    pub fn load_environment(&self) -> Option<EnvironmentDescriptor> {
        self.environment_for(None)
    }

    /// Resolve the exact signed session on every lookup, including journal recovery.
    pub fn environment_for(&self, session_id: Option<&str>) -> Option<EnvironmentDescriptor> {
        let mut record: serde_json::Value = read_json(&self.environment_file()).ok()??;
        let descriptor: EnvironmentDescriptor = if record.get("sessions").is_some() {
            if record.as_object()?.len() != 1 {
                return None;
            }
            let sessions = record.get_mut("sessions")?.as_object_mut()?;
            let selected = sessions.remove(session_id?)?;
            let slot = selected.get("slot")?.as_u64()?;
            if sessions
                .values()
                .any(|other| other["slot"].as_u64() == Some(slot))
            {
                return None;
            }
            serde_json::from_value(selected).ok()?
        } else {
            let legacy: EnvironmentDescriptor = serde_json::from_value(record).ok()?;
            if legacy.slot.is_some() {
                return None;
            }
            legacy
        };
        if descriptor.linux_instance.is_some() {
            #[cfg(target_os = "linux")]
            {
                // A stopped or replaced service must invalidate the descriptor even after an agent restart.
                let uid = unsafe { libc::getuid() };
                let path = PathBuf::from(format!("/run/gamer-linux-{uid}/endpoint.json"));
                let mut active: EnvironmentDescriptor = read_json(&path).ok()??;
                active.identity_file = descriptor.identity_file.clone();
                if descriptor.slot == Some(0) {
                    active.slot = Some(0);
                }
                if active != descriptor {
                    return None;
                }
            }
            #[cfg(not(target_os = "linux"))]
            return None;
        }
        Some(descriptor)
    }
}

/// Returns the name that an arcade enrolls with when the user gives none: the host name.
pub fn default_arcade_name() -> String {
    sysinfo::System::host_name().unwrap_or_else(|_| "arcade".to_string())
}

fn default_state_dir() -> PathBuf {
    let variable = |name: &str| std::env::var_os(name).map(PathBuf::from);
    let base = if cfg!(windows) {
        variable("LOCALAPPDATA")
    } else if cfg!(target_os = "macos") {
        variable("HOME").map(|home| home.join("Library/Application Support"))
    } else {
        variable("XDG_STATE_HOME")
            .or_else(|| variable("HOME").map(|home| home.join(".local/state")))
    };
    base.unwrap_or_else(|| PathBuf::from("."))
        .join("gamer-arcade-agent")
}

/// Reads a JSON file. Returns `None` when the file does not exist.
pub fn read_json<T: DeserializeOwned>(path: &Path) -> io::Result<Option<T>> {
    match fs::read(path) {
        Ok(bytes) => serde_json::from_slice(&bytes)
            .map(Some)
            .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error)),
        Err(error) if error.kind() == io::ErrorKind::NotFound => Ok(None),
        Err(error) => Err(error),
    }
}

/// Writes `bytes` to `path` so that a crash leaves either the old file or the new one.
/// The file is readable only by its owner on Unix. On Windows it inherits the folder's access list.
pub fn write_atomic(path: &Path, bytes: &[u8]) -> io::Result<()> {
    let parent = path.parent().unwrap_or(Path::new("."));
    fs::create_dir_all(parent)?;
    let mut temporary_name = path.file_name().unwrap_or_default().to_os_string();
    temporary_name.push(".tmp");
    let temporary = parent.join(temporary_name);
    let mut options = fs::OpenOptions::new();
    options.write(true).create(true).truncate(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(0o600);
    }
    let mut file = options.open(&temporary)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    drop(file);
    fs::rename(&temporary, path)?;
    #[cfg(unix)]
    fs::File::open(parent)?.sync_all()?;
    Ok(())
}

pub fn write_json_atomic<T: Serialize>(path: &Path, value: &T) -> io::Result<()> {
    write_atomic(path, &serde_json::to_vec_pretty(value)?)
}
