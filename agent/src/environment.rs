//! The environment runner: runs a script as a transient systemd unit inside the environment.
//!
//! Every environment command runs over pinned SSH. A legacy desktop descriptor is not an endpoint.

use std::future::Future;
use std::io;
use std::pin::Pin;
use std::process::Stdio;
use std::sync::Arc;
use std::time::Duration;

use tokio::io::AsyncWriteExt;
use tokio::sync::watch;

use crate::backend::Reason;
use crate::host::{Payload, RunContext};
use crate::journal::{State, Tracked, UnitHandle};
use crate::state::{EnvironmentDescriptor, StateDir, SystemdScope, Transport, write_atomic};

const POLL_INTERVAL: Duration = Duration::from_millis(500);
/// Time given to journald to store a script's last lines after the script exits.
const JOURNAL_SETTLE: Duration = Duration::from_millis(300);
const BACKOFF_START: Duration = Duration::from_millis(500);
const BACKOFF_MAX: Duration = Duration::from_secs(30);
const COMMAND_TIMEOUT: Duration = Duration::from_secs(60);

pub struct Output {
    pub status: i32,
    pub stdout: String,
    pub stderr: String,
}

pub type ExecFuture<'a> = Pin<Box<dyn Future<Output = io::Result<Output>> + Send + 'a>>;

/// Runs one command line in the environment.
pub trait Exec: Send + Sync {
    /// Runs `argv` with `stdin` as its standard input. An `Err` means the command line could not
    /// be delivered (the connection dropped), which is never a failure of the command itself.
    fn run<'a>(&'a self, argv: &'a [String], stdin: Option<&'a [u8]>) -> ExecFuture<'a>;
}

/// Builds the `Exec` for an environment descriptor. Tests pass a fake.
pub type ExecFactory =
    dyn Fn(&EnvironmentDescriptor, &StateDir) -> io::Result<Arc<dyn Exec>> + Send + Sync;

async fn run_program(argv: &[String], stdin: Option<&[u8]>) -> io::Result<Output> {
    let run = async {
        let mut command = tokio::process::Command::new(&argv[0]);
        command
            .args(&argv[1..])
            .stdin(if stdin.is_some() {
                Stdio::piped()
            } else {
                Stdio::null()
            })
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .kill_on_drop(true);
        #[cfg(windows)]
        command.creation_flags(crate::host::CREATE_NO_WINDOW);
        let mut child = command.spawn()?;
        if let (Some(bytes), Some(mut pipe)) = (stdin, child.stdin.take()) {
            pipe.write_all(bytes).await?;
        }
        let output = child.wait_with_output().await?;
        Ok(Output {
            status: output.status.code().unwrap_or(-1),
            stdout: String::from_utf8_lossy(&output.stdout).into_owned(),
            stderr: String::from_utf8_lossy(&output.stderr).into_owned(),
        })
    };
    tokio::time::timeout(COMMAND_TIMEOUT, run)
        .await
        .unwrap_or_else(|_| {
            Err(io::Error::new(
                io::ErrorKind::TimedOut,
                "the command timed out",
            ))
        })
}

/// Runs command lines through the system `ssh` program.
pub struct SshExec {
    /// The `ssh` command line up to and including `user@host`.
    prefix: Vec<String>,
}

fn shell_quote(argument: &str) -> String {
    format!("'{}'", argument.replace('\'', r"'\''"))
}

/// Returns the `known_hosts` line that pins `host_key` (such as `ssh-ed25519 AAAA…`) for `host` and `port`.
pub fn known_hosts_line(host: &str, port: u16, host_key: &str) -> String {
    if port == 22 {
        format!("{host} {host_key}\n")
    } else {
        format!("[{host}]:{port} {host_key}\n")
    }
}

impl SshExec {
    /// Writes the pinned host key into the state folder's `known_hosts` and builds the `ssh` command line.
    pub fn new(descriptor: &EnvironmentDescriptor, state_dir: &StateDir) -> io::Result<Self> {
        let missing = |field: &str| {
            io::Error::new(
                io::ErrorKind::InvalidData,
                format!("environment.json has transport ssh but no {field}"),
            )
        };
        let host = descriptor.host.as_deref().ok_or_else(|| missing("host"))?;
        let user = descriptor.user.as_deref().ok_or_else(|| missing("user"))?;
        let host_key = descriptor
            .host_key
            .as_deref()
            .ok_or_else(|| missing("host_key"))?;
        let port = descriptor.port.unwrap_or(22);
        let known_hosts = if let Some(instance) = &descriptor.linux_instance {
            // The host service owns this per-start pin. A replacement never writes to the old path.
            if instance.len() != 32 || !instance.bytes().all(|byte| byte.is_ascii_hexdigit()) {
                return Err(missing("valid Linux service identity"));
            }
            #[cfg(target_os = "linux")]
            {
                let uid = unsafe { libc::getuid() };
                std::path::PathBuf::from(format!("/run/gamer-linux-{uid}/hosts-{instance}"))
            }
            #[cfg(not(target_os = "linux"))]
            return Err(missing("Linux host"));
        } else if let Some(slot) = descriptor.slot {
            // Boot owns this pin. A new guest in the same slot must not accept a stale SSH client.
            let directory = if slot == 0 {
                state_dir.root.clone()
            } else {
                state_dir.root.join("slots").join(slot.to_string())
            };
            directory.join("vm/known_hosts")
        } else {
            let pin = state_dir.known_hosts_file();
            write_atomic(&pin, known_hosts_line(host, port, host_key).as_bytes())?;
            pin
        };

        let mut prefix = vec!["ssh".to_string(), "-p".to_string(), port.to_string()];
        if let Some(identity_file) = &descriptor.identity_file {
            prefix.extend(["-i".to_string(), identity_file.clone()]);
        }
        let mut options = vec![
            "IdentitiesOnly=yes".to_string(),
            "BatchMode=yes".to_string(),
            "StrictHostKeyChecking=yes".to_string(),
            // The quotes keep a state folder with a space in its path as one file name.
            format!("UserKnownHostsFile=\"{}\"", known_hosts.display()),
            "GlobalKnownHostsFile=/dev/null".to_string(),
            "ConnectTimeout=10".to_string(),
            "ServerAliveInterval=15".to_string(),
        ];
        // One shared connection carries the frequent status and journal commands. The Windows
        // ssh program cannot share a connection, so there every command connects anew.
        if descriptor.linux_instance.is_some() || descriptor.slot.is_some() {
            if descriptor.linux_instance.is_none() {
                options.push(format!("HostKeyAlias=gamer-{}", descriptor.boot_id));
            }
            // Ignore host SSH aliases and existing control sockets, even if the address is reused.
            prefix.extend(strings(&["-F", "/dev/null", "-S", "none"]));
        } else if cfg!(unix) {
            options.extend([
                "ControlMaster=auto".to_string(),
                "ControlPath=/tmp/gamer-arcade-agent-%C".to_string(),
                "ControlPersist=60".to_string(),
            ]);
        }
        for option in options {
            prefix.extend(["-o".to_string(), option]);
        }
        prefix.push(format!("{user}@{host}"));
        Ok(Self { prefix })
    }

    fn command_line(&self, argv: &[String]) -> Vec<String> {
        let remote: Vec<String> = argv.iter().map(|argument| shell_quote(argument)).collect();
        let mut command_line = self.prefix.clone();
        command_line.push(remote.join(" "));
        command_line
    }
}

impl Exec for SshExec {
    fn run<'a>(&'a self, argv: &'a [String], stdin: Option<&'a [u8]>) -> ExecFuture<'a> {
        Box::pin(async move {
            let output = run_program(&self.command_line(argv), stdin).await?;
            // ssh itself exits with 255 when it cannot connect or the connection drops.
            if output.status == 255 {
                return Err(io::Error::new(
                    io::ErrorKind::ConnectionAborted,
                    format!("ssh failed: {}", output.stderr.trim()),
                ));
            }
            Ok(output)
        })
    }
}

/// The `ExecFactory` of the real agent.
pub fn real_exec(
    descriptor: &EnvironmentDescriptor,
    state_dir: &StateDir,
) -> io::Result<Arc<dyn Exec>> {
    Ok(match descriptor.transport {
        Transport::Ssh => Arc::new(SshExec::new(descriptor, state_dir)?),
    })
}

#[derive(Debug, PartialEq)]
pub enum UnitStatus {
    Running,
    /// The script is over. Holds its exit code, or 128 plus the signal number that ended it.
    Exited(i32),
    /// systemd does not know the unit.
    Gone,
}

/// Reads the output of `systemctl show` for the properties that `Systemd::status_argv` asks for.
pub fn parse_unit_status(show_output: &str) -> UnitStatus {
    let property = |name: &str| {
        show_output
            .lines()
            .find_map(|line| line.strip_prefix(name)?.strip_prefix('='))
            .unwrap_or("")
    };
    let active_state = property("ActiveState");
    // ExecMainCode is 0 until the main process has ended, 1 for a normal exit, more for a signal.
    let main_code = property("ExecMainCode");
    if property("LoadState") == "not-found" || (active_state == "inactive" && main_code == "0") {
        return UnitStatus::Gone;
    }
    if !matches!(active_state, "failed" | "inactive") && property("SubState") != "exited" {
        return UnitStatus::Running;
    }
    let main_status: i32 = property("ExecMainStatus").parse().unwrap_or(-1);
    UnitStatus::Exited(if main_code == "1" {
        main_status
    } else {
        128 + main_status
    })
}

/// Reads `journalctl --output=json` text. Returns the lines that the script printed and the
/// cursor of the last journal record, which is `None` when the text holds no record.
pub fn parse_journal(journal_output: &str) -> (Vec<String>, Option<String>) {
    let mut lines = Vec::new();
    let mut cursor = None;
    for record in journal_output.lines() {
        let Ok(record) = serde_json::from_str::<serde_json::Value>(record) else {
            continue;
        };
        if let Some(record_cursor) = record["__CURSOR"].as_str() {
            cursor = Some(record_cursor.to_string());
        }
        // Records that systemd itself wrote about the unit have another transport.
        if record["_TRANSPORT"] != "stdout" {
            continue;
        }
        match &record["MESSAGE"] {
            serde_json::Value::String(message) => lines.push(message.clone()),
            // journalctl prints a message that is not valid UTF-8 as a list of byte values.
            serde_json::Value::Array(bytes) => {
                let bytes: Vec<u8> = bytes
                    .iter()
                    .filter_map(|byte| byte.as_u64().map(|byte| byte as u8))
                    .collect();
                lines.push(String::from_utf8_lossy(&bytes).into_owned());
            }
            _ => {}
        }
    }
    (lines, cursor)
}

/// How long a stopped unit's processes get to end by themselves before systemd kills them.
const STOP_TIMEOUT_SECONDS: u32 = 10;

/// What `systemd-run` needs to start one command's unit.
pub struct UnitSpec {
    pub unit: String,
    pub slice: Option<String>,
    pub environment: Vec<(String, String)>,
    pub command: Vec<String>,
}

pub enum Started {
    Yes,
    AlreadyExists,
    Failed(String),
}

fn strings(arguments: &[&str]) -> Vec<String> {
    arguments
        .iter()
        .map(|argument| argument.to_string())
        .collect()
}

/// The contract's four operations on a unit, built from command lines for `exec`.
pub struct Systemd<'a> {
    pub exec: &'a dyn Exec,
    pub scope: SystemdScope,
}

impl Systemd<'_> {
    fn with_scope(&self, program: &str) -> Vec<String> {
        match self.scope {
            SystemdScope::System => strings(&[program]),
            SystemdScope::User => strings(&[program, "--user"]),
        }
    }

    pub fn start_argv(&self, spec: &UnitSpec) -> Vec<String> {
        let mut argv = self.with_scope("systemd-run");
        argv.push(format!("--unit={}", spec.unit));
        argv.push("--quiet".to_string());
        // Keeps the unit, with its result and exit status, after the script exits.
        argv.push("--property=RemainAfterExit=yes".to_string());
        // A cancelled command ends within this time: systemd kills what ignores the request to end.
        // Its own default of 90 s left Azahar on the screen long after its session was stopped.
        argv.push(format!("--property=TimeoutStopSec={STOP_TIMEOUT_SECONDS}s"));
        if let Some(slice) = &spec.slice {
            argv.push(format!("--slice={slice}"));
        }
        for (name, value) in &spec.environment {
            argv.push(format!("--setenv={name}={value}"));
        }
        argv.push("--".to_string());
        argv.extend(spec.command.iter().cloned());
        argv
    }

    pub fn status_argv(&self, unit: &str) -> Vec<String> {
        let mut argv = self.with_scope("systemctl");
        argv.extend(strings(&[
            "show",
            unit,
            "--property=LoadState,ActiveState,SubState,ExecMainStatus,ExecMainCode",
        ]));
        argv
    }

    pub fn journal_argv(&self, unit: &str, cursor: Option<&str>) -> Vec<String> {
        let unit_option = match self.scope {
            SystemdScope::System => format!("--unit={unit}"),
            SystemdScope::User => format!("--user-unit={unit}"),
        };
        let mut argv = vec!["journalctl".to_string(), unit_option];
        argv.extend(strings(&["--output=json", "--no-pager"]));
        if let Some(cursor) = cursor {
            argv.push(format!("--after-cursor={cursor}"));
        }
        argv
    }

    fn unit_argv(&self, verb: &str, unit: &str) -> Vec<String> {
        let mut argv = self.with_scope("systemctl");
        argv.extend(strings(&[verb, unit]));
        argv
    }

    /// Runs a command line whose failure is an error of the environment, not of a script.
    async fn checked(&self, argv: &[String], stdin: Option<&[u8]>) -> io::Result<String> {
        let output = self.exec.run(argv, stdin).await?;
        if output.status != 0 {
            return Err(io::Error::other(format!(
                "{} exited with {}: {}",
                argv[0],
                output.status,
                output.stderr.trim()
            )));
        }
        Ok(output.stdout)
    }

    pub async fn boot_id(&self) -> io::Result<String> {
        let argv = strings(&["cat", "/proc/sys/kernel/random/boot_id"]);
        Ok(self.checked(&argv, None).await?.trim().to_string())
    }

    /// Returns the folder that holds one folder per command: `/run/gamer`, or
    /// `$XDG_RUNTIME_DIR/gamer` as the environment resolves it when the units run in the user manager.
    pub async fn files_root(&self) -> io::Result<String> {
        match self.scope {
            SystemdScope::System => Ok("/run/gamer".to_string()),
            SystemdScope::User => {
                let script = r#"printf %s "${XDG_RUNTIME_DIR:-/run/user/$(id -u)}""#;
                let runtime_dir = self.checked(&strings(&["sh", "-c", script]), None).await?;
                Ok(format!("{}/gamer", runtime_dir.trim()))
            }
        }
    }

    pub async fn make_dir(&self, dir: &str) -> io::Result<()> {
        let argv = strings(&["install", "-d", "-m", "700", dir]);
        self.checked(&argv, None).await.map(drop)
    }

    /// Writes `content` to `path` in the environment, readable only by its owner.
    pub async fn write_file(&self, path: &str, content: &[u8]) -> io::Result<()> {
        let argv = strings(&["install", "-m", "600", "/dev/stdin", path]);
        self.checked(&argv, Some(content)).await.map(drop)
    }

    pub async fn start(&self, spec: &UnitSpec) -> io::Result<Started> {
        let output = self.exec.run(&self.start_argv(spec), None).await?;
        Ok(if output.status == 0 {
            Started::Yes
        } else if output.stderr.contains("already") {
            Started::AlreadyExists
        } else {
            Started::Failed(output.stderr.trim().to_string())
        })
    }

    pub async fn status(&self, unit: &str) -> io::Result<UnitStatus> {
        let shown = self.checked(&self.status_argv(unit), None).await?;
        Ok(parse_unit_status(&shown))
    }

    pub async fn journal(
        &self,
        unit: &str,
        cursor: Option<&str>,
    ) -> io::Result<(Vec<String>, Option<String>)> {
        let records = self.checked(&self.journal_argv(unit, cursor), None).await?;
        Ok(parse_journal(&records))
    }

    pub async fn stop(&self, unit: &str) -> io::Result<()> {
        self.exec
            .run(&self.unit_argv("stop", unit), None)
            .await
            .map(drop)
    }

    pub async fn remove_file(&self, path: &str) -> io::Result<()> {
        let argv = strings(&["rm", "-f", "--", path]);
        self.exec.run(&argv, None).await.map(drop)
    }

    /// Removes a reported command's unit and its files from the environment.
    pub async fn remove(&self, handle: &UnitHandle) -> io::Result<()> {
        self.stop(&handle.unit).await?;
        let reset = self.unit_argv("reset-failed", &handle.unit);
        self.exec.run(&reset, None).await?;
        let argv = strings(&["rm", "-rf", "--", &handle.files_dir]);
        self.exec.run(&argv, None).await.map(drop)
    }
}

/// Removes what a reported environment command left in the environment. It tries once and only
/// when the environment that ran the command is still the running one.
pub async fn clean_up(
    state_dir: &StateDir,
    session_id: Option<&str>,
    handle: &UnitHandle,
    make_exec: &ExecFactory,
) {
    let Some(descriptor) = state_dir.environment_for(session_id) else {
        return;
    };
    if descriptor.boot_id != handle.boot_id {
        return;
    }
    if let Ok(exec) = make_exec(&descriptor, state_dir) {
        let systemd = Systemd {
            exec: &*exec,
            scope: descriptor.systemd,
        };
        if systemd.boot_id().await.as_deref().ok() != Some(handle.boot_id.as_str()) {
            return;
        }
        if let Err(error) = systemd.remove(handle).await {
            tracing::warn!(unit = handle.unit, %error, "could not remove the unit");
        }
    }
}

/// Starts an environment command, or follows one that was started earlier, until it is over.
/// `payload` is needed only for an entry in state `Verified`. `cancel` turns true when the backend
/// cancels the command. A dropped connection is retried with a growing pause and never ends the
/// command. Returns true when the finished report was delivered.
pub async fn run_environment(
    context: &RunContext,
    tracked: &mut Tracked,
    payload: Option<&Payload>,
    cancel: &mut watch::Receiver<bool>,
    make_exec: &ExecFactory,
) -> bool {
    let mut backoff = BACKOFF_START;
    // Stays true until `systemd-run` has answered, also across dropped connections.
    let mut start_pending = tracked.entry.state == State::Verified;
    loop {
        let attempt = attempt(
            context,
            tracked,
            payload,
            cancel,
            make_exec,
            &mut start_pending,
            &mut backoff,
        );
        match attempt.await {
            Ok(reported) => return reported,
            Err(error) => {
                tracing::warn!(command_id = tracked.entry.command_id, %error, "environment not reachable, trying again");
                tokio::time::sleep(backoff).await;
                backoff = (backoff * 2).min(BACKOFF_MAX);
            }
        }
    }
}

async fn refuse(tracked: &mut Tracked, why: &str) -> bool {
    tracked.append_log(why);
    tracked.finish(Reason::Refused, None).await
}

/// One pass of `run_environment` over one connection. An `Err` means the connection dropped.
async fn attempt(
    context: &RunContext,
    tracked: &mut Tracked,
    payload: Option<&Payload>,
    cancel: &mut watch::Receiver<bool>,
    make_exec: &ExecFactory,
    start_pending: &mut bool,
    backoff: &mut Duration,
) -> io::Result<bool> {
    let verified = tracked.entry.state == State::Verified;
    let Some(descriptor) = context
        .state_dir
        .environment_for(tracked.entry.session_id.as_deref())
    else {
        return Ok(if verified {
            refuse(tracked, "refused: the environment is not running").await
        } else {
            tracked.finish(Reason::Lost, None).await
        });
    };
    let recorded_boot_id = tracked.entry.unit.as_ref().map(|unit| unit.boot_id.clone());
    if recorded_boot_id.is_some_and(|boot_id| boot_id != descriptor.boot_id) {
        return Ok(tracked.finish(Reason::Lost, None).await);
    }
    let exec = make_exec(&descriptor, &context.state_dir)?;
    let systemd = Systemd {
        exec: &*exec,
        scope: descriptor.systemd,
    };
    let running_boot_id = systemd.boot_id().await?;
    *backoff = BACKOFF_START;
    if running_boot_id != descriptor.boot_id {
        return Ok(if verified {
            refuse(
                tracked,
                "refused: environment.json describes an environment that is not the running one",
            )
            .await
        } else {
            tracked.finish(Reason::Lost, None).await
        });
    }

    let command_id = tracked.entry.command_id.clone();
    if *start_pending {
        let Some(payload) = payload else {
            return Ok(tracked.finish(Reason::Lost, None).await);
        };
        let files_dir = match &tracked.entry.unit {
            Some(unit) => unit.files_dir.clone(),
            None => format!("{}/{command_id}", systemd.files_root().await?),
        };
        let script = format!("{files_dir}/script.py");
        let parameters = format!("{files_dir}/parameters.json");
        let secrets = format!("{files_dir}/secrets.json");
        systemd.make_dir(&files_dir).await?;
        systemd
            .write_file(&script, payload.script.as_bytes())
            .await?;
        systemd
            .write_file(&parameters, payload.parameters.as_bytes())
            .await?;
        let mut environment = vec![
            ("GAMER_COMMAND_ID".to_string(), command_id.clone()),
            ("GAMER_ARCADE_ID".to_string(), context.arcade_id.clone()),
            ("GAMER_PARAMETERS".to_string(), parameters),
            ("GAMER_STATE_DIR".to_string(), descriptor.state_dir.clone()),
            // Without this, Python holds marker lines back in a buffer because its output is not a terminal.
            ("PYTHONUNBUFFERED".to_string(), "1".to_string()),
        ];
        if let Some(slot) = descriptor.slot {
            environment.push(("GAMER_VM_SLOT".to_string(), slot.to_string()));
        }
        if let Some(port) = descriptor.stream_port {
            environment.push(("GAMER_STREAM_PORT".to_string(), port.to_string()));
        }
        if let Some(session_id) = &tracked.entry.session_id {
            environment.push(("GAMER_SESSION_ID".to_string(), session_id.clone()));
        }
        if let Some(content) = &payload.secrets {
            systemd.write_file(&secrets, content.as_bytes()).await?;
            environment.push(("GAMER_SECRETS".to_string(), secrets));
        }
        let spec = UnitSpec {
            unit: format!("gamer-{command_id}.service"),
            slice: tracked
                .entry
                .session_id
                .as_ref()
                .map(|session_id| format!("gamer-{session_id}.slice")),
            environment,
            command: vec![
                "uv".to_string(),
                "run".to_string(),
                "--script".to_string(),
                script,
            ],
        };
        // The start is journalled before it happens. The unit name is fixed, so an agent that
        // stops right here finds out from systemd whether the unit exists.
        tracked.entry.unit = Some(UnitHandle {
            unit: spec.unit.clone(),
            boot_id: descriptor.boot_id.clone(),
            cursor: None,
            files_dir: files_dir.clone(),
        });
        tracked.entry.state = State::Started;
        tracked.save();
        let started = systemd.start(&spec).await?;
        *start_pending = false;
        if let Started::Failed(why) = started {
            let _ = systemd
                .exec
                .run(&strings(&["rm", "-rf", "--", &files_dir]), None)
                .await;
            return Ok(refuse(
                tracked,
                &format!("refused: systemd-run could not start the unit: {why}"),
            )
            .await);
        }
    }

    let Some(handle) = tracked.entry.unit.clone() else {
        return Ok(tracked.finish(Reason::Lost, None).await);
    };
    let secrets = format!("{}/secrets.json", handle.files_dir);
    let reason_and_exit_code = loop {
        if *cancel.borrow() {
            systemd.stop(&handle.unit).await?;
            read_journal(tracked, &systemd).await?;
            break (Reason::Cancelled, None);
        }
        let same_environment = context
            .state_dir
            .environment_for(tracked.entry.session_id.as_deref())
            .is_some_and(|descriptor| descriptor.boot_id == handle.boot_id);
        if !same_environment {
            return Ok(tracked.finish(Reason::Lost, None).await);
        }
        let status = systemd.status(&handle.unit).await?;
        if matches!(status, UnitStatus::Exited(_)) {
            tokio::time::sleep(JOURNAL_SETTLE).await;
        }
        if read_journal(tracked, &systemd).await? {
            tracked.save_and_send_markers().await;
        }
        match status {
            UnitStatus::Exited(exit_code) => break (Reason::Exited, Some(exit_code)),
            UnitStatus::Gone => break (Reason::Lost, None),
            UnitStatus::Running => {}
        }
        tokio::select! {
            _ = tokio::time::sleep(POLL_INTERVAL) => {}
            changed = cancel.changed() => {
                if changed.is_err() {
                    tokio::time::sleep(POLL_INTERVAL).await;
                }
            }
        }
    };
    let _ = systemd.remove_file(&secrets).await;
    let reported = tracked
        .finish(reason_and_exit_code.0, reason_and_exit_code.1)
        .await;
    if reported && let Err(error) = systemd.remove(&handle).await {
        tracing::warn!(unit = handle.unit, %error, "could not remove the unit");
    }
    Ok(reported)
}

/// Reads the unit's journal on from the saved cursor. Returns true when the cursor moved.
async fn read_journal(tracked: &mut Tracked, systemd: &Systemd<'_>) -> io::Result<bool> {
    let Some(handle) = tracked.entry.unit.clone() else {
        return Ok(false);
    };
    let (lines, cursor) = systemd
        .journal(&handle.unit, handle.cursor.as_deref())
        .await?;
    for line in &lines {
        tracked.absorb_line(line);
    }
    let moved = cursor.is_some();
    if let (Some(cursor), Some(unit)) = (cursor, tracked.entry.unit.as_mut()) {
        unit.cursor = Some(cursor);
    }
    Ok(moved)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::backend::Backend;
    use crate::journal::{Entry, Journal};
    use crate::state::Enrollment;
    use std::sync::Mutex;

    type Respond = dyn Fn(&[String]) -> io::Result<Output> + Send + Sync;

    /// An `Exec` that records every command line and answers from a closure.
    struct FakeExec {
        calls: Mutex<Vec<(Vec<String>, Option<String>)>>,
        respond: Box<Respond>,
    }

    impl Exec for FakeExec {
        fn run<'a>(&'a self, argv: &'a [String], stdin: Option<&'a [u8]>) -> ExecFuture<'a> {
            let stdin = stdin.map(|bytes| String::from_utf8_lossy(bytes).into_owned());
            self.calls.lock().unwrap().push((argv.to_vec(), stdin));
            Box::pin(async move { (self.respond)(argv) })
        }
    }

    fn ok(stdout: &str) -> io::Result<Output> {
        Ok(Output {
            status: 0,
            stdout: stdout.to_string(),
            stderr: String::new(),
        })
    }

    fn is(argv: &[String], program: &str, argument: &str) -> bool {
        argv[0] == program && argv.iter().any(|candidate| candidate == argument)
    }

    fn journal_record(cursor: &str, message: &str) -> String {
        serde_json::json!({"__CURSOR": cursor, "_TRANSPORT": "stdout", "MESSAGE": message})
            .to_string()
            + "\n"
    }

    const RUNNING: &str = "LoadState=loaded\nActiveState=active\nSubState=running\nExecMainStatus=0\nExecMainCode=0\n";
    const EXITED_3: &str =
        "LoadState=loaded\nActiveState=failed\nSubState=failed\nExecMainStatus=3\nExecMainCode=1\n";
    const NOT_FOUND: &str = "LoadState=not-found\nActiveState=inactive\nSubState=dead\nExecMainStatus=0\nExecMainCode=0\n";

    struct Fixture {
        _folder: tempfile::TempDir,
        context: RunContext,
        tracked: Tracked,
        payload: Payload,
        fake: Arc<FakeExec>,
        cancel: (watch::Sender<bool>, watch::Receiver<bool>),
    }

    /// Builds a verified command `c1` in session `s1` and a state folder whose `environment.json`
    /// has boot id `boot-1` and the given extra fields. `respond` answers `systemctl show` and
    /// `journalctl`; it returns `None` to get the default answer of every other command line.
    fn fixture(
        descriptor_extra: &str,
        respond: impl Fn(&[String]) -> Option<io::Result<Output>> + Send + Sync + 'static,
    ) -> Fixture {
        let folder = tempfile::tempdir().unwrap();
        let state_dir = StateDir::new(Some(folder.path().to_path_buf()));
        let descriptor =
            format!(r#"{{"boot_id": "boot-1", "transport": "ssh"{descriptor_extra}}}"#);
        std::fs::write(state_dir.environment_file(), descriptor).unwrap();
        let envelope = serde_json::from_value(serde_json::json!({
            "command_id": "c1", "arcade_id": "a1", "session_id": "s1", "kind": "mount",
            "runs_on": "environment", "procedure": "mount@1", "script_sha256": "",
            "parameters": {}, "issued_at": 0, "expires_at": 0,
        }))
        .unwrap();
        let enrollment = Enrollment {
            // Nothing listens here, so every report fails at once and stays in the journal.
            backend: "http://127.0.0.1:1".into(),
            arcade_id: "a1".into(),
            credential: "x".into(),
            redis_url: String::new(),
            redis_channel: String::new(),
        };
        let fake = Arc::new(FakeExec {
            calls: Mutex::new(Vec::new()),
            respond: Box::new(move |argv| {
                respond(argv).unwrap_or_else(|| match argv[0].as_str() {
                    "cat" => ok("boot-1\n"),
                    "sh" => ok("/run/user/1000"),
                    _ => ok(""),
                })
            }),
        });
        Fixture {
            context: RunContext {
                state_dir: state_dir.clone(),
                arcade_id: "a1".into(),
                uv: "uv".into(),
            },
            tracked: Tracked {
                entry: Entry::new(&envelope),
                journal: Journal::new(state_dir),
                backend: Arc::new(Backend::new(&enrollment).unwrap()),
            },
            payload: Payload {
                script: "print('hi')".into(),
                parameters: "{}".into(),
                secrets: Some(r#"{"webdav_token":"hunter2"}"#.into()),
            },
            fake,
            cancel: watch::channel(false),
            _folder: folder,
        }
    }

    impl Fixture {
        async fn run(&mut self, with_payload: bool) -> bool {
            let fake = self.fake.clone();
            let make_exec =
                move |_: &EnvironmentDescriptor, _: &StateDir| Ok(fake.clone() as Arc<dyn Exec>);
            let payload = with_payload.then_some(&self.payload);
            run_environment(
                &self.context,
                &mut self.tracked,
                payload,
                &mut self.cancel.1,
                &make_exec,
            )
            .await
        }

        fn calls(&self) -> Vec<(Vec<String>, Option<String>)> {
            self.fake.calls.lock().unwrap().clone()
        }

        fn reason(&self) -> Reason {
            self.tracked.entry.finish.as_ref().unwrap().reason
        }
    }

    #[test]
    fn command_lines_for_both_scopes() {
        let fake = FakeExec {
            calls: Mutex::new(Vec::new()),
            respond: Box::new(|_| ok("")),
        };
        let spec = UnitSpec {
            unit: "gamer-c1.service".into(),
            slice: Some("gamer-s1.slice".into()),
            environment: vec![("GAMER_COMMAND_ID".into(), "c1".into())],
            command: strings(&["uv", "run", "--script", "/run/gamer/c1/script.py"]),
        };
        let system = Systemd {
            exec: &fake,
            scope: SystemdScope::System,
        };
        assert_eq!(
            system.start_argv(&spec).join(" "),
            "systemd-run --unit=gamer-c1.service --quiet --property=RemainAfterExit=yes --property=TimeoutStopSec=10s --slice=gamer-s1.slice \
             --setenv=GAMER_COMMAND_ID=c1 -- uv run --script /run/gamer/c1/script.py"
        );
        assert_eq!(
            system
                .journal_argv("gamer-c1.service", Some("s=1"))
                .join(" "),
            "journalctl --unit=gamer-c1.service --output=json --no-pager --after-cursor=s=1"
        );
        assert_eq!(
            system.unit_argv("stop", "gamer-c1.service").join(" "),
            "systemctl stop gamer-c1.service"
        );

        let user = Systemd {
            exec: &fake,
            scope: SystemdScope::User,
        };
        assert!(
            user.start_argv(&spec)
                .join(" ")
                .starts_with("systemd-run --user --unit=gamer-c1.service ")
        );
        assert!(
            user.status_argv("gamer-c1.service")
                .join(" ")
                .starts_with("systemctl --user show gamer-c1.service ")
        );
        assert_eq!(
            user.journal_argv("gamer-c1.service", None).join(" "),
            "journalctl --user-unit=gamer-c1.service --output=json --no-pager"
        );
    }

    #[test]
    fn a_desktop_is_not_an_environment() {
        assert!(
            serde_json::from_str::<EnvironmentDescriptor>(
                r#"{"boot_id":"host","transport":"local"}"#
            )
            .is_err()
        );
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn linux_pin_and_connections_are_scoped_to_one_service_invocation() {
        let temporary = tempfile::tempdir().unwrap();
        let state = StateDir {
            root: temporary.path().to_owned(),
        };
        let mut descriptor: EnvironmentDescriptor = serde_json::from_str(r#"{"boot_id":"guest","transport":"ssh","host":"169.254.30.2","user":"gamer","host_key":"ssh-ed25519 AAAA","linux_instance":"0123456789abcdef0123456789abcdef"}"#).unwrap();
        let ssh = SshExec::new(&descriptor, &state).unwrap();
        assert!(
            ssh.prefix
                .iter()
                .any(|option| option.contains("/hosts-0123456789abcdef0123456789abcdef"))
        );
        assert!(ssh.prefix.windows(2).any(|pair| pair == ["-S", "none"]));
        assert!(!state.known_hosts_file().exists());
        descriptor.linux_instance = Some("../invalid".into());
        assert!(SshExec::new(&descriptor, &state).is_err());
    }

    #[test]
    fn ssh_command_line_pins_the_host_key_and_quotes_arguments() {
        let folder = tempfile::tempdir().unwrap();
        let state_dir = StateDir::new(Some(folder.path().to_path_buf()));
        let descriptor: EnvironmentDescriptor = serde_json::from_str(
            r#"{"boot_id": "b", "transport": "ssh", "host": "127.0.0.1", "port": 2224, "user": "gamer",
                "identity_file": "/keys/id", "host_key": "ssh-ed25519 AAAA", "image_version": "1", "systemd": "user"}"#,
        )
        .unwrap();
        assert_eq!(descriptor.systemd, SystemdScope::User);
        assert_eq!(descriptor.state_dir, "/var/lib/gamer");
        let ssh = SshExec::new(&descriptor, &state_dir).unwrap();
        let command_line = ssh.command_line(&strings(&["sh", "-c", "echo 'a b'"]));
        assert_eq!(
            command_line[..5],
            strings(&["ssh", "-p", "2224", "-i", "/keys/id"])
        );
        assert!(command_line.contains(&"StrictHostKeyChecking=yes".to_string()));
        assert!(command_line.contains(&format!(
            "UserKnownHostsFile=\"{}\"",
            state_dir.known_hosts_file().display()
        )));
        assert_eq!(command_line[command_line.len() - 2], "gamer@127.0.0.1");
        assert_eq!(
            command_line.last().unwrap(),
            r"'sh' '-c' 'echo '\''a b'\'''"
        );
        let known_hosts = std::fs::read_to_string(state_dir.known_hosts_file()).unwrap();
        assert_eq!(known_hosts, "[127.0.0.1]:2224 ssh-ed25519 AAAA\n");
        assert_eq!(
            known_hosts_line("guest", 22, "ssh-ed25519 AAAA"),
            "guest ssh-ed25519 AAAA\n"
        );
    }

    #[test]
    fn unit_status_and_journal_parsing() {
        assert_eq!(parse_unit_status(RUNNING), UnitStatus::Running);
        assert_eq!(parse_unit_status(EXITED_3), UnitStatus::Exited(3));
        assert_eq!(parse_unit_status(NOT_FOUND), UnitStatus::Gone);
        let kept = "LoadState=loaded\nActiveState=active\nSubState=exited\nExecMainStatus=0\nExecMainCode=1\n";
        assert_eq!(parse_unit_status(kept), UnitStatus::Exited(0));
        let killed = "LoadState=loaded\nActiveState=failed\nSubState=failed\nExecMainStatus=9\nExecMainCode=2\n";
        assert_eq!(parse_unit_status(killed), UnitStatus::Exited(137));

        let records = journal_record("s=1", "one")
            + r#"{"__CURSOR": "s=2", "_TRANSPORT": "journal", "MESSAGE": "Started gamer-c1.service"}"#
            + "\n"
            + r#"{"__CURSOR": "s=3", "_TRANSPORT": "stdout", "MESSAGE": [116, 119, 111]}"#;
        assert_eq!(
            parse_journal(&records),
            (strings(&["one", "two"]), Some("s=3".to_string()))
        );
        assert_eq!(parse_journal(""), (Vec::new(), None));
    }

    #[tokio::test]
    async fn runs_a_command_to_its_exit_across_a_dropped_connection() {
        let polls = Mutex::new(0);
        let mut fixture = fixture(
            r#", "systemd": "user", "state_dir": "/data""#,
            move |argv| {
                if is(argv, "systemctl", "show") {
                    let mut polls = polls.lock().unwrap();
                    *polls += 1;
                    return Some(match *polls {
                        1 => ok(RUNNING),
                        2 => Err(io::Error::new(
                            io::ErrorKind::ConnectionAborted,
                            "ssh failed",
                        )),
                        _ => ok(EXITED_3),
                    });
                }
                if argv[0] == "journalctl" {
                    let first = journal_record("s=1", r#"::progress:: {"percent": 40}"#)
                        + &journal_record("s=2", "working");
                    let rest = journal_record("s=3", r#"::result:: {"ok": false}"#);
                    return Some(match argv.last().unwrap().as_str() {
                        "--no-pager" => ok(&first),
                        "--after-cursor=s=2" => ok(&rest),
                        _ => ok(""),
                    });
                }
                None
            },
        );
        std::fs::write(
            fixture.context.state_dir.environment_file(),
            serde_json::json!({"sessions": {"s1": {
                "slot": 1, "stream_port": 41022, "boot_id": "boot-1", "transport": "ssh",
                "systemd": "user", "state_dir": "/data"
            }}})
            .to_string(),
        )
        .unwrap();
        assert!(
            !fixture.run(true).await,
            "the backend is unreachable, so the report stays unsent"
        );

        let entry = &fixture.tracked.entry;
        let finish = entry.finish.as_ref().unwrap();
        assert_eq!(
            (finish.reason, finish.exit_code, finish.log_tail.as_str()),
            (Reason::Exited, Some(3), "working\n")
        );
        assert_eq!(entry.state, State::Exited);
        let markers: Vec<(u64, &str)> = entry
            .unsent_markers
            .iter()
            .map(|m| (m.sequence, m.kind.as_str()))
            .collect();
        assert_eq!(markers, [(1, "progress"), (2, "result")]);
        assert_eq!(entry.unit.as_ref().unwrap().cursor.as_deref(), Some("s=3"));
        assert_eq!(entry.unit.as_ref().unwrap().boot_id, "boot-1");

        let calls = fixture.calls();
        let directory = "/run/user/1000/gamer/c1";
        let written: Vec<&(Vec<String>, Option<String>)> = calls
            .iter()
            .filter(|(argv, stdin)| argv[0] == "install" && stdin.is_some())
            .collect();
        assert_eq!(written.len(), 3);
        for (argv, _) in &written {
            assert_eq!(argv[..4], strings(&["install", "-m", "600", "/dev/stdin"]));
            assert!(argv[4].starts_with(directory));
        }
        assert_eq!(
            written[2].1.as_deref(),
            Some(r#"{"webdav_token":"hunter2"}"#)
        );
        let starts: Vec<String> = calls
            .iter()
            .filter(|(argv, _)| argv[0] == "systemd-run")
            .map(|(argv, _)| argv.join(" "))
            .collect();
        assert_eq!(
            starts.len(),
            1,
            "the unit is started once although the connection dropped later"
        );
        for expected in [
            "systemd-run --user --unit=gamer-c1.service",
            "--slice=gamer-s1.slice",
            "--setenv=GAMER_COMMAND_ID=c1",
            "--setenv=GAMER_ARCADE_ID=a1",
            "--setenv=GAMER_SESSION_ID=s1",
            "--setenv=GAMER_VM_SLOT=1",
            "--setenv=GAMER_STREAM_PORT=41022",
            "--setenv=GAMER_STATE_DIR=/data",
            "--setenv=GAMER_PARAMETERS=/run/user/1000/gamer/c1/parameters.json",
            "--setenv=GAMER_SECRETS=/run/user/1000/gamer/c1/secrets.json",
            "-- uv run --script /run/user/1000/gamer/c1/script.py",
        ] {
            assert!(
                starts[0].contains(expected),
                "{expected} is missing in {}",
                starts[0]
            );
        }
        assert!(
            calls
                .iter()
                .any(|(argv, _)| argv.join(" ") == format!("rm -f -- {directory}/secrets.json"))
        );
        let journal_file =
            std::fs::read_to_string(fixture.context.state_dir.journal_dir().join("c1.json"))
                .unwrap();
        assert!(
            !journal_file.contains("hunter2"),
            "secrets must not reach the journal"
        );
    }

    #[tokio::test]
    async fn an_existing_unit_counts_as_started_and_system_scope_uses_run_gamer() {
        let mut fixture = fixture("", |argv| {
            if argv[0] == "systemd-run" {
                return Some(Ok(Output {
                    status: 1,
                    stdout: String::new(),
                    stderr: "Failed to start transient service unit: Unit gamer-c1.service already exists.".into(),
                }));
            }
            is(argv, "systemctl", "show").then(|| ok("LoadState=loaded\nActiveState=active\nSubState=exited\nExecMainStatus=0\nExecMainCode=1\n"))
        });
        fixture.run(true).await;
        assert_eq!(
            fixture.tracked.entry.finish.as_ref().unwrap().exit_code,
            Some(0)
        );
        assert_eq!(
            fixture.tracked.entry.unit.as_ref().unwrap().files_dir,
            "/run/gamer/c1"
        );
        assert!(
            fixture
                .calls()
                .iter()
                .all(|(argv, _)| argv[0] != "sh" && !argv.contains(&"--user".to_string()))
        );
    }

    #[tokio::test]
    async fn a_unit_that_cannot_start_is_refused() {
        let mut fixture = fixture("", |argv| {
            (argv[0] == "systemd-run").then(|| {
                Ok(Output {
                    status: 1,
                    stdout: String::new(),
                    stderr: "Failed to connect to bus".into(),
                })
            })
        });
        fixture.run(true).await;
        assert_eq!(fixture.reason(), Reason::Refused);
        assert!(
            fixture
                .tracked
                .entry
                .finish
                .as_ref()
                .unwrap()
                .log_tail
                .contains("Failed to connect to bus")
        );
    }

    #[tokio::test]
    async fn a_gone_unit_and_a_changed_boot_id_are_lost() {
        let mut gone = fixture("", |argv| {
            is(argv, "systemctl", "show").then(|| ok(NOT_FOUND))
        });
        gone.run(true).await;
        assert_eq!(gone.reason(), Reason::Lost);

        // A restarted agent follows a started command without its payload.
        let mut rebooted = fixture("", |argv| {
            is(argv, "systemctl", "show").then(|| ok(RUNNING))
        });
        rebooted.tracked.entry.state = State::Started;
        rebooted.tracked.entry.unit = Some(UnitHandle {
            unit: "gamer-c1.service".into(),
            boot_id: "boot-0".into(),
            cursor: None,
            files_dir: "/run/gamer/c1".into(),
        });
        rebooted.run(false).await;
        assert_eq!(rebooted.reason(), Reason::Lost);
        assert!(
            rebooted.calls().is_empty(),
            "a changed boot_id is seen without asking the environment"
        );

        let mut shut_down = fixture("", |argv| {
            is(argv, "systemctl", "show").then(|| ok(RUNNING))
        });
        shut_down.tracked.entry.state = State::Started;
        shut_down.tracked.entry.unit = rebooted.tracked.entry.unit.clone();
        std::fs::remove_file(shut_down.context.state_dir.environment_file()).unwrap();
        shut_down.run(false).await;
        assert_eq!(shut_down.reason(), Reason::Lost);
    }

    #[test]
    fn session_routes_never_guess_or_rewrite_a_sibling_pin() {
        let fixture = fixture("", |_| None);
        let state = &fixture.context.state_dir;
        let mut entries = serde_json::json!({"sessions": {
            "one": {"slot":0, "boot_id":"first", "transport":"ssh", "port":2201},
            "One": {"slot":1, "boot_id":"second", "transport":"ssh", "port":2202,
                    "host":"127.0.0.1", "user":"gamer", "host_key":"ssh-ed25519 AAAA"},
            "pending": {"slot":2, "pid":123}
        }});
        let save = |value: &serde_json::Value| {
            std::fs::write(state.environment_file(), value.to_string()).unwrap();
        };
        save(&entries);
        assert!(state.load_environment().is_none());
        for session in ["missing", "pending"] {
            assert!(state.environment_for(Some(session)).is_none());
        }
        assert_eq!(state.environment_for(Some("one")).unwrap().port, Some(2201));
        let other = state.environment_for(Some("One")).unwrap();
        assert_eq!(other.port, Some(2202));
        let ssh = SshExec::new(&other, state).unwrap();
        let argv = ssh.command_line(&strings(&["true"]));
        assert!(argv.contains(&"HostKeyAlias=gamer-second".to_string()));
        assert!(argv.contains(&format!(
            "UserKnownHostsFile=\"{}\"",
            state.root.join("slots/1/vm/known_hosts").display()
        )));
        assert!(!state.known_hosts_file().exists());
        entries["sessions"]["one"]["slot"] = 1.into();
        save(&entries);
        assert!(state.environment_for(Some("One")).is_none());
    }

    #[tokio::test]
    async fn a_retired_session_cannot_run_or_clean_up_in_another_guest() {
        let mut fixture = fixture("", |_| None);
        let state = fixture.context.state_dir.clone();
        std::fs::write(
            state.environment_file(),
            r#"{"sessions":{"s2":{"slot":0,"boot_id":"boot-1","transport":"ssh"}}}"#,
        )
        .unwrap();
        fixture.run(true).await;
        assert_eq!(fixture.reason(), Reason::Refused);
        assert!(fixture.calls().is_empty());
        let handle = UnitHandle {
            unit: "gamer-c1.service".into(),
            boot_id: "boot-1".into(),
            cursor: None,
            files_dir: "/run/gamer/c1".into(),
        };
        clean_up(&state, Some("s1"), &handle, &|_, _| {
            panic!("unrelated guest")
        })
        .await;
    }

    #[tokio::test]
    async fn cancelling_stops_the_unit() {
        let mut fixture = fixture("", |argv| {
            is(argv, "systemctl", "show").then(|| ok(RUNNING))
        });
        let cancel = fixture.cancel.0.clone();
        tokio::spawn(async move {
            tokio::time::sleep(Duration::from_millis(700)).await;
            let _ = cancel.send(true);
        });
        fixture.run(true).await;
        assert_eq!(fixture.reason(), Reason::Cancelled);
        assert!(
            fixture
                .calls()
                .iter()
                .any(|(argv, _)| argv.join(" ") == "systemctl stop gamer-c1.service")
        );
    }
}
