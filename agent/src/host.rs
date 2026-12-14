//! The host runner: runs a script as a process tree on the arcade's own operating system.
//!
//! The script runs under a small supervisor, which is this same program started with `supervise`.
//! The supervisor writes the script's exit code to a file, so an agent that was restarted while
//! the script ran can still learn how the script ended.

use std::ffi::OsString;
use std::fs;
use std::io::{self, Read, Seek, SeekFrom};
use std::path::{Path, PathBuf};
use std::process::Stdio;
use std::time::Duration;

use sysinfo::{Pid, ProcessRefreshKind, ProcessStatus, ProcessesToUpdate, System};
use tokio::sync::watch;

use crate::backend::Reason;
use crate::journal::{HostHandle, State, Tracked};
use crate::state::{StateDir, write_atomic};

const POLL_INTERVAL: Duration = Duration::from_millis(200);

/// What both runners need to know about the agent.
pub struct RunContext {
    pub state_dir: StateDir,
    pub arcade_id: String,
    /// Name or path of the `uv` program on the host.
    pub uv: String,
}

/// The parts of a command that are needed only to start it. They are never written to the journal.
pub struct Payload {
    pub script: String,
    /// The envelope's `parameters` as JSON text.
    pub parameters: String,
    /// `secrets` as JSON text, or `None` when the command has none.
    pub secrets: Option<String>,
}

fn exit_file(work_dir: &Path) -> PathBuf {
    work_dir.join("exit")
}

fn log_file(work_dir: &Path) -> PathBuf {
    work_dir.join("output.log")
}

fn secrets_file(work_dir: &Path) -> PathBuf {
    work_dir.join("secrets.json")
}

fn job_name(command_id: &str) -> String {
    format!("gamer-arcade-agent-{command_id}")
}

/// Returns the exit code that the supervisor recorded, or `None` while there is none.
pub fn recorded_exit_code(state_dir: &StateDir, command_id: &str) -> Option<i32> {
    fs::read_to_string(exit_file(&state_dir.work_dir(command_id)))
        .ok()?
        .trim()
        .parse()
        .ok()
}

/// Returns the start time in Unix seconds of the running process `pid`, or `None` when it is gone.
fn process_start_time(pid: u32) -> Option<u64> {
    let pid = Pid::from_u32(pid);
    let mut system = System::new().ok()?;
    system.refresh_processes_specifics(
        ProcessesToUpdate::Some(&[pid]),
        true,
        ProcessRefreshKind::nothing(),
    );
    let process = system.process(pid)?;
    (process.status() != ProcessStatus::Zombie).then(|| process.start_time())
}

/// True when the process that `handle` recorded still runs, and not a later process with the same pid.
pub fn process_alive(handle: &HostHandle) -> bool {
    process_start_time(handle.pid)
        .is_some_and(|start_time| start_time.abs_diff(handle.start_time) <= 1)
}

/// Ends the script's process tree. It is called only when the backend cancels the command: a
/// script that exits, and an agent that exits, leave every process the script started alone.
/// A process that the script put into its own session is outside the group and survives.
#[cfg(unix)]
fn kill_tree(_command_id: &str, handle: &HostHandle) {
    if process_alive(handle) {
        // The supervisor leads its own process group, so the negative pid addresses the whole tree.
        unsafe { libc::kill(-(handle.pid as libc::pid_t), libc::SIGKILL) };
    }
}

#[cfg(windows)]
mod job {
    use windows_sys::Win32::Foundation::CloseHandle;
    use windows_sys::Win32::System::JobObjects::{
        AssignProcessToJobObject, CreateJobObjectW, JOB_OBJECT_LIMIT_BREAKAWAY_OK,
        JOBOBJECT_EXTENDED_LIMIT_INFORMATION, JobObjectExtendedLimitInformation, OpenJobObjectW,
        SetInformationJobObject, TerminateJobObject,
    };
    use windows_sys::Win32::System::Threading::GetCurrentProcess;

    const JOB_OBJECT_TERMINATE: u32 = 0x0008;

    fn wide(name: &str) -> Vec<u16> {
        name.encode_utf16().chain(std::iter::once(0)).collect()
    }

    /// Puts the calling process, and so every process it starts, into the named job object.
    /// The job allows breakaway, so a script can start a process that outlives it (the boot
    /// procedure starts the virtual machine that way). The job does not end its processes when
    /// its handle closes; only `terminate` ends them.
    /// The handle is left open on purpose: the job must exist for as long as the supervisor runs.
    pub fn join(name: &str) {
        unsafe {
            let job = CreateJobObjectW(std::ptr::null(), wide(name).as_ptr());
            if job.is_null() {
                return;
            }
            let mut limits: JOBOBJECT_EXTENDED_LIMIT_INFORMATION = std::mem::zeroed();
            limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_BREAKAWAY_OK;
            SetInformationJobObject(
                job,
                JobObjectExtendedLimitInformation,
                std::ptr::from_ref(&limits).cast(),
                size_of::<JOBOBJECT_EXTENDED_LIMIT_INFORMATION>() as u32,
            );
            AssignProcessToJobObject(job, GetCurrentProcess());
        }
    }

    /// Ends every process in the named job object.
    pub fn terminate(name: &str) {
        unsafe {
            let job = OpenJobObjectW(JOB_OBJECT_TERMINATE, 0, wide(name).as_ptr());
            if !job.is_null() {
                TerminateJobObject(job, 1);
                CloseHandle(job);
            }
        }
    }
}

#[cfg(windows)]
fn kill_tree(command_id: &str, _handle: &HostHandle) {
    job::terminate(&job_name(command_id));
}

/// Windows process creation flag: the child gets no console window. The tray build has no
/// console of its own, so without the flag every console program it starts would open one.
#[cfg(windows)]
pub const CREATE_NO_WINDOW: u32 = 0x0800_0000;

/// Returns the `uv` program for host commands. That is the `uv` beside the agent's own
/// executable when a package put one there, otherwise `uv` from `PATH`.
pub fn default_uv() -> String {
    std::env::current_exe()
        .ok()
        .and_then(|executable| bundled_uv(executable.parent()?))
        .map_or_else(
            || "uv".to_string(),
            |path| path.to_string_lossy().into_owned(),
        )
}

/// Returns the path of the `uv` program in `folder`, or `None` when `folder` has none.
fn bundled_uv(folder: &Path) -> Option<PathBuf> {
    let path = folder.join(if cfg!(windows) { "uv.exe" } else { "uv" });
    path.is_file().then_some(path)
}

/// Body of the hidden `supervise` subcommand. Runs `command`, waits for it, and writes its exit
/// code to `exit_file`. `job` names the Windows job object to join; it is unused on Unix.
/// Returns the exit code, which is 127 when `command` cannot be started.
pub fn supervise(exit_file: &Path, job: &str, command: &[OsString]) -> i32 {
    #[cfg(windows)]
    job::join(job);
    #[cfg(not(windows))]
    let _ = job;
    let Some((program, arguments)) = command.split_first() else {
        return 2;
    };
    let mut script = std::process::Command::new(program);
    script.args(arguments);
    #[cfg(windows)]
    std::os::windows::process::CommandExt::creation_flags(&mut script, CREATE_NO_WINDOW);
    let code = match script.status() {
        Ok(status) => exit_code_of(status),
        Err(error) => {
            eprintln!("cannot run {}: {error}", program.to_string_lossy());
            127
        }
    };
    if let Err(error) = write_atomic(exit_file, code.to_string().as_bytes()) {
        eprintln!("cannot record the exit code: {error}");
    }
    code
}

fn exit_code_of(status: std::process::ExitStatus) -> i32 {
    #[cfg(unix)]
    if let Some(signal) = std::os::unix::process::ExitStatusExt::signal(&status) {
        return 128 + signal;
    }
    status.code().unwrap_or(-1)
}

/// Writes the command's files into its work folder and starts the supervisor with the script.
fn start(context: &RunContext, tracked: &Tracked, payload: &Payload) -> io::Result<HostHandle> {
    let entry = &tracked.entry;
    let work_dir = context.state_dir.work_dir(&entry.command_id);
    fs::create_dir_all(&work_dir)?;
    let script = work_dir.join("script.py");
    let parameters = work_dir.join("parameters.json");
    write_atomic(&script, payload.script.as_bytes())?;
    write_atomic(&parameters, payload.parameters.as_bytes())?;
    let log = fs::OpenOptions::new()
        .create(true)
        .append(true)
        .open(log_file(&work_dir))?;

    let mut command = tokio::process::Command::new(std::env::current_exe()?);
    command
        .arg("supervise")
        .arg("--exit-file")
        .arg(exit_file(&work_dir))
        .args(["--job", &job_name(&entry.command_id), "--"])
        .arg(&context.uv)
        .args(["run", "--script"])
        .arg(&script)
        .current_dir(&work_dir)
        .stdin(Stdio::null())
        .stdout(log.try_clone()?)
        .stderr(log)
        .env("GAMER_COMMAND_ID", &entry.command_id)
        .env("GAMER_ARCADE_ID", &context.arcade_id)
        .env("GAMER_PARAMETERS", &parameters)
        .env("GAMER_STATE_DIR", &context.state_dir.root)
        // Without this, Python holds marker lines back in a buffer because its output is a file.
        .env("PYTHONUNBUFFERED", "1")
        .env_remove("GAMER_SESSION_ID")
        .env_remove("GAMER_SECRETS");
    if let Some(session_id) = &entry.session_id {
        command.env("GAMER_SESSION_ID", session_id);
    }
    if let Some(secrets) = &payload.secrets {
        write_atomic(&secrets_file(&work_dir), secrets.as_bytes())?;
        command.env("GAMER_SECRETS", secrets_file(&work_dir));
    }
    #[cfg(unix)]
    command.process_group(0);
    #[cfg(windows)]
    command.creation_flags(0x0000_0200 | 0x0800_0000); // CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW

    let mut child = command.spawn()?;
    let pid = child
        .id()
        .ok_or_else(|| io::Error::other("the supervisor has no pid"))?;
    let start_time = process_start_time(pid).unwrap_or(0);
    // Reap the supervisor when it exits while this agent still runs.
    tokio::spawn(async move {
        let _ = child.wait().await;
    });
    Ok(HostHandle { pid, start_time })
}

/// Reads the log file on from the saved offset and takes its complete lines.
/// `final_read` also takes a last line that has no line end. Returns true when it read a line.
fn read_new_lines(tracked: &mut Tracked, log_path: &Path, final_read: bool) -> bool {
    let mut bytes = Vec::new();
    let read = fs::File::open(log_path).and_then(|mut file| {
        file.seek(SeekFrom::Start(tracked.entry.log_offset))?;
        file.read_to_end(&mut bytes)
    });
    if read.is_err() {
        return false;
    }
    let complete = if final_read {
        bytes.len()
    } else {
        bytes
            .iter()
            .rposition(|byte| *byte == b'\n')
            .map_or(0, |index| index + 1)
    };
    if complete == 0 {
        return false;
    }
    for line in String::from_utf8_lossy(&bytes[..complete]).lines() {
        tracked.absorb_line(line);
    }
    tracked.entry.log_offset += complete as u64;
    true
}

/// Starts a host command, or follows one that an earlier agent process started, until it is over.
/// `payload` is needed only for an entry in state `Verified`. `cancel` turns true when the backend
/// cancels the command. Returns true when the finished report was delivered.
pub async fn run_host(
    context: &RunContext,
    tracked: &mut Tracked,
    payload: Option<&Payload>,
    cancel: &mut watch::Receiver<bool>,
) -> bool {
    if tracked.entry.state == State::Verified {
        let Some(payload) = payload else {
            return tracked.finish(Reason::Lost, None).await;
        };
        tracked.save();
        match start(context, tracked, payload) {
            Ok(handle) => {
                tracked.entry.host = Some(handle);
                tracked.entry.state = State::Started;
                tracked.save();
            }
            Err(error) => {
                tracked.append_log(&format!("the agent could not start the script: {error}"));
                return tracked.finish(Reason::Refused, None).await;
            }
        }
    }
    let Some(handle) = tracked.entry.host.clone() else {
        return tracked.finish(Reason::Lost, None).await;
    };
    let command_id = tracked.entry.command_id.clone();
    let work_dir = context.state_dir.work_dir(&command_id);
    let log_path = log_file(&work_dir);
    loop {
        if *cancel.borrow() {
            kill_tree(&command_id, &handle);
            read_new_lines(tracked, &log_path, true);
            let _ = fs::remove_file(secrets_file(&work_dir));
            return tracked.finish(Reason::Cancelled, None).await;
        }
        // The supervisor writes the exit file before it ends, so the file is read after the liveness check.
        let alive = process_alive(&handle);
        let exit_code = recorded_exit_code(&context.state_dir, &command_id);
        let over = exit_code.is_some() || !alive;
        if read_new_lines(tracked, &log_path, over) {
            tracked.save_and_send_markers().await;
        }
        if over {
            let _ = fs::remove_file(secrets_file(&work_dir));
            return match exit_code {
                Some(code) => tracked.finish(Reason::Exited, Some(code)).await,
                None => tracked.finish(Reason::Lost, None).await,
            };
        }
        tokio::select! {
            _ = tokio::time::sleep(POLL_INTERVAL) => {}
            changed = cancel.changed() => {
                if changed.is_err() {
                    tokio::time::sleep(POLL_INTERVAL).await;
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn bundled_uv_is_found_only_beside_the_executable() {
        let folder = tempfile::tempdir().unwrap();
        assert_eq!(bundled_uv(folder.path()), None);
        let uv = folder
            .path()
            .join(if cfg!(windows) { "uv.exe" } else { "uv" });
        fs::write(&uv, b"").unwrap();
        assert_eq!(bundled_uv(folder.path()), Some(uv));
    }
}
