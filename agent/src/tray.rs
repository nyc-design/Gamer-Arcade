//! The `tray` subcommand: the same loop as `run`, with a tray icon, a menu that enrolls without a
//! terminal, a log file, and registration to start at login.

use std::fs;
use std::io;
use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::{Duration, Instant};

use tao::event::{Event, StartCause};
use tao::event_loop::{ControlFlow, EventLoopBuilder, EventLoopProxy};
use tray_icon::menu::{Menu, MenuEvent, MenuId, MenuItem, PredefinedMenuItem};
use tray_icon::{Icon, TrayIcon, TrayIconBuilder};

use crate::agent::{self, Status};
use crate::backend;
use crate::state::{StateDir, default_arcade_name, write_atomic, write_json_atomic};

const APP_NAME: &str = "Gamer Arcade";
/// The backend address that the enroll dialog starts with. Empty when the build did not set it.
const DEFAULT_BACKEND_URL: &str = match option_env!("GAMER_BACKEND_URL") {
    Some(url) => url,
    None => "",
};
const ICON_PNG: &[u8] = include_bytes!("../assets/icon.png");
const LAUNCH_AGENT_LABEL: &str = "com.gamer.arcade-agent";
const WINDOWS_RUN_KEY: &str = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run";
/// The autostart entry that the `.deb` package installs for every user.
const PACKAGED_AUTOSTART_ENTRY: &str = "/etc/xdg/autostart/gamer-arcade.desktop";
const STATUS_REFRESH: Duration = Duration::from_secs(1);
const ENROLLMENT_POLL: Duration = Duration::from_secs(2);
const LOOP_RETRY: Duration = Duration::from_secs(10);
/// A log file larger than this is renamed to `agent.log.old` at the next start.
const LOG_SIZE_LIMIT: u64 = 5 * 1024 * 1024;
const STATUS_LINE_LENGTH: usize = 90;

enum TrayEvent {
    /// The user chose the menu item with this id.
    Menu(MenuId),
    /// The loop ended because of Ctrl-C or SIGTERM.
    Quit,
}

/// Shows the tray icon and runs the agent's loop in the background until the user chooses Quit.
/// Scripts that still run are left running, as with `run`. Returns at once when another tray
/// already uses `state_dir`.
pub fn run(state_dir: StateDir) -> anyhow::Result<()> {
    fs::create_dir_all(&state_dir.root)?;
    let lock = fs::OpenOptions::new()
        .create(true)
        .truncate(false)
        .write(true)
        .open(state_dir.root.join("tray.lock"))?;
    if !lock_within(&lock, Duration::from_secs(5)) {
        return Ok(());
    }
    // The lock lasts until the process ends.
    std::mem::forget(lock);
    start_log(&state_dir)?;
    state_dir.migrate_enrollment().inspect_err(|error| {
        tracing::error!(%error, "cannot migrate enrollment");
    })?;
    if let Err(error) = register_autostart(&state_dir) {
        tracing::warn!(%error, "cannot register the start at login");
    }

    let runtime = tokio::runtime::Builder::new_multi_thread()
        .enable_all()
        .build()?;
    let status = Arc::new(Status::default());
    #[cfg_attr(not(target_os = "macos"), allow(unused_mut))]
    let mut event_loop = EventLoopBuilder::<TrayEvent>::with_user_event().build();
    #[cfg(target_os = "macos")]
    {
        // No Dock icon, also when the program is started outside the application bundle.
        use tao::platform::macos::{ActivationPolicy, EventLoopExtMacOS};
        event_loop.set_activation_policy(ActivationPolicy::Accessory);
    }
    let proxy = event_loop.create_proxy();
    MenuEvent::set_event_handler(Some({
        let proxy = proxy.clone();
        Arc::new(move |event: MenuEvent| {
            let _ = proxy.send_event(TrayEvent::Menu(event.id));
        })
    }));
    runtime.spawn(run_loop(state_dir.clone(), status.clone(), proxy));

    let status_item = MenuItem::new("Starting", false, None);
    let enroll_item = MenuItem::new("Enroll with a code…", true, None);
    let logs_item = MenuItem::new("Open logs", true, None);
    let quit_item = MenuItem::new("Quit", true, None);
    let menu = Menu::new();
    menu.append_items(&[
        &status_item,
        &PredefinedMenuItem::separator(),
        &enroll_item,
        &logs_item,
        &quit_item,
    ])?;

    let mut tray_icon = None;
    let mut shown_line = String::new();
    let enrolling = Arc::new(AtomicBool::new(false));
    event_loop.run(move |event, _, control_flow| {
        *control_flow = ControlFlow::WaitUntil(Instant::now() + STATUS_REFRESH);
        match event {
            Event::NewEvents(cause) => {
                // macOS allows a tray icon only after the event loop has started.
                if cause == StartCause::Init {
                    match build_tray_icon(&menu) {
                        Ok(icon) => tray_icon = Some(icon),
                        Err(error) => tracing::error!(%error, "cannot show the tray icon"),
                    }
                }
                let line: String = status
                    .line(state_dir.enrollment_file().exists())
                    .chars()
                    .take(STATUS_LINE_LENGTH)
                    .collect();
                if line != shown_line {
                    status_item.set_text(&line);
                    shown_line = line;
                }
            }
            Event::UserEvent(TrayEvent::Quit) => *control_flow = ControlFlow::Exit,
            Event::UserEvent(TrayEvent::Menu(id)) if id == *quit_item.id() => {
                tracing::info!("quitting; scripts that still run are left running");
                *control_flow = ControlFlow::Exit;
            }
            Event::UserEvent(TrayEvent::Menu(id)) if id == *logs_item.id() => {
                open_logs(state_dir.log_file());
            }
            Event::UserEvent(TrayEvent::Menu(id)) if id == *enroll_item.id() => {
                // One enroll dialog at a time.
                if !enrolling.swap(true, Ordering::SeqCst) {
                    let (state_dir, status) = (state_dir.clone(), status.clone());
                    let (runtime, enrolling) = (runtime.handle().clone(), enrolling.clone());
                    std::thread::spawn(move || {
                        enroll_from_dialogs(&state_dir, &status, &runtime);
                        enrolling.store(false, Ordering::SeqCst);
                    });
                }
            }
            // Windows keeps showing the icon of an ended program unless the icon is removed.
            Event::LoopDestroyed => drop(tray_icon.take()),
            _ => {}
        }
    })
}

/// Tries for `limit` to take the lock on `file`. A tray that restarts itself waits here for the
/// old process to end. Returns false when another process still holds the lock after `limit`.
fn lock_within(file: &fs::File, limit: Duration) -> bool {
    let deadline = Instant::now() + limit;
    loop {
        if file.try_lock().is_ok() {
            return true;
        }
        if Instant::now() >= deadline {
            return false;
        }
        std::thread::sleep(Duration::from_millis(250));
    }
}

/// Sends the log lines to `agent.log` in the state folder, where "Open logs" finds them.
fn start_log(state_dir: &StateDir) -> io::Result<()> {
    let path = state_dir.log_file();
    if fs::metadata(&path).is_ok_and(|metadata| metadata.len() > LOG_SIZE_LIMIT) {
        let _ = fs::rename(&path, path.with_extension("log.old"));
    }
    let file = fs::OpenOptions::new()
        .create(true)
        .append(true)
        .open(path)?;
    tracing_subscriber::fmt()
        .with_ansi(false)
        .with_writer(std::sync::Mutex::new(file))
        .init();
    Ok(())
}

fn build_tray_icon(menu: &Menu) -> anyhow::Result<TrayIcon> {
    let mut reader = png::Decoder::new(io::Cursor::new(ICON_PNG)).read_info()?;
    let mut pixels = vec![0; reader.output_buffer_size().unwrap_or_default()];
    let frame = reader.next_frame(&mut pixels)?;
    let icon = Icon::from_rgba(pixels, frame.width, frame.height)?;
    Ok(TrayIconBuilder::new()
        .with_menu(Box::new(menu.clone()))
        .with_tooltip(APP_NAME)
        .with_icon(icon)
        .build()?)
}

/// Runs the agent's loop as soon as the arcade is enrolled, and tries again after a failed start.
/// Sends `TrayEvent::Quit` when the loop ends because of Ctrl-C or SIGTERM.
async fn run_loop(state_dir: StateDir, status: Arc<Status>, proxy: EventLoopProxy<TrayEvent>) {
    loop {
        if !state_dir.enrollment_file().exists() {
            tokio::time::sleep(ENROLLMENT_POLL).await;
            continue;
        }
        match agent::run_with_status(state_dir.clone(), status.clone()).await {
            Ok(()) => {
                let _ = proxy.send_event(TrayEvent::Quit);
                return;
            }
            Err(error) => {
                let error = format!("{error:#}");
                tracing::error!(error, "the agent's loop cannot start");
                status.set_error(Some(error));
                tokio::time::sleep(LOOP_RETRY).await;
            }
        }
    }
}

/// Asks for the enrollment code and the backend address, enrolls, and stores the enrollment.
/// `run_loop` starts the loop when the enrollment file appears. A failure becomes the status line.
fn enroll_from_dialogs(state_dir: &StateDir, status: &Status, runtime: &tokio::runtime::Handle) {
    let Some(code) = ask("Enrollment code shown by the Gamer app:", "") else {
        return;
    };
    let Some(backend_url) = ask("Address of the Gamer backend:", DEFAULT_BACKEND_URL) else {
        return;
    };
    let was_enrolled = state_dir.enrollment_file().exists();
    let stored = runtime
        .block_on(backend::enroll(&backend_url, &code, &default_arcade_name()))
        .and_then(|enrollment| {
            write_json_atomic(&state_dir.enrollment_file(), &enrollment)?;
            Ok(enrollment.arcade_id)
        });
    match stored {
        Ok(arcade_id) => {
            tracing::info!(arcade_id, "enrolled");
            status.set_error(None);
            if was_enrolled {
                restart();
            }
        }
        Err(error) => {
            let error = format!("enrollment failed: {error:#}");
            tracing::error!(error);
            status.set_error(Some(error));
        }
    }
}

/// Starts this program again and ends this process. A loop that already runs keeps the old
/// enrollment, so a new enrollment needs a new process. Running scripts survive this as they
/// survive every restart of the agent.
fn restart() -> ! {
    let started = launch_path().and_then(|program| {
        Command::new(program)
            .args(std::env::args_os().skip(1))
            .spawn()
    });
    if let Err(error) = started {
        tracing::error!(%error, "cannot start the agent again, start it by hand");
    }
    std::process::exit(0);
}

/// Asks the user for one line of text in a small window, without a terminal. `default` is the
/// text that the field starts with. Returns `None` when the user cancels or enters nothing, and
/// when the host has no dialog program.
fn ask(prompt: &str, default: &str) -> Option<String> {
    // The texts reach osascript and PowerShell through the process environment, so that no
    // character in them is read as script.
    let mut commands = Vec::new();
    if cfg!(target_os = "macos") {
        let mut command = Command::new("osascript");
        command.args([
            "-e",
            r#"text returned of (display dialog (system attribute "GAMER_PROMPT") default answer (system attribute "GAMER_DEFAULT") with title "Gamer Arcade")"#,
        ]);
        commands.push(command);
    } else if cfg!(windows) {
        let mut command = Command::new("powershell");
        command.args([
            "-NoProfile",
            "-Command",
            "Add-Type -AssemblyName Microsoft.VisualBasic; [Microsoft.VisualBasic.Interaction]::InputBox($env:GAMER_PROMPT, 'Gamer Arcade', $env:GAMER_DEFAULT)",
        ]);
        commands.push(command);
    } else {
        let mut zenity = Command::new("zenity");
        zenity.args(["--entry", "--title", APP_NAME, "--text", prompt]);
        zenity.args(["--entry-text", default]);
        let mut kdialog = Command::new("kdialog");
        kdialog.args(["--title", APP_NAME, "--inputbox", prompt, default]);
        commands.extend([zenity, kdialog]);
    }
    for mut command in commands {
        without_console_window(&mut command);
        command
            .env("GAMER_PROMPT", prompt)
            .env("GAMER_DEFAULT", default);
        // An error here means that the program does not exist, so the next one is tried.
        let Ok(output) = command.output() else {
            continue;
        };
        let answer = String::from_utf8_lossy(&output.stdout).trim().to_string();
        return (output.status.success() && !answer.is_empty()).then_some(answer);
    }
    tracing::error!("cannot ask for the enrollment code: install zenity or kdialog");
    None
}

/// Keeps a console program from opening a console window on Windows. Does nothing elsewhere.
fn without_console_window(command: &mut Command) {
    #[cfg(windows)]
    std::os::windows::process::CommandExt::creation_flags(command, crate::host::CREATE_NO_WINDOW);
    #[cfg(not(windows))]
    let _ = command;
}

/// Opens the log file `path` in the user's text viewer.
fn open_logs(path: PathBuf) {
    let program = if cfg!(windows) {
        "notepad"
    } else if cfg!(target_os = "macos") {
        "open"
    } else {
        "xdg-open"
    };
    // The thread waits for the viewer, so that no ended child process is left unreaped.
    std::thread::spawn(move || {
        if let Err(error) = Command::new(program).arg(&path).status() {
            tracing::warn!(%error, program, "cannot open the log file");
        }
    });
}

/// Returns the program that starts the tray. That is the AppImage file when the agent runs from
/// one, because its own executable is then inside a temporary mount.
fn launch_path() -> io::Result<PathBuf> {
    match std::env::var_os("APPIMAGE") {
        Some(appimage) => Ok(appimage.into()),
        None => std::env::current_exe(),
    }
}

/// Makes the tray start when the user signs in: a LaunchAgent on macOS, a value under the `Run`
/// registry key on Windows, an XDG autostart entry on Linux. The state folder records the
/// registered program, so this happens once per program path and a user who removes the
/// registration keeps it removed.
fn register_autostart(state_dir: &StateDir) -> io::Result<()> {
    let program = launch_path()?;
    let program_text = program.to_string_lossy();
    let marker = state_dir.root.join("autostart-registered");
    // A development build and a program on a mounted disk image are not where the program stays.
    if cfg!(debug_assertions)
        || (cfg!(target_os = "macos") && program.starts_with("/Volumes"))
        || fs::read_to_string(&marker).is_ok_and(|registered| registered == program_text)
    {
        return Ok(());
    }
    let home = || {
        std::env::var_os("HOME")
            .map(PathBuf::from)
            .ok_or_else(|| io::Error::other("HOME is not set"))
    };
    if cfg!(target_os = "macos") {
        let folder = home()?.join("Library/LaunchAgents");
        fs::create_dir_all(&folder)?;
        fs::write(
            folder.join(format!("{LAUNCH_AGENT_LABEL}.plist")),
            launch_agent_plist(&program_text),
        )?;
    } else if cfg!(windows) {
        let mut command = Command::new("reg");
        command.args(["add", WINDOWS_RUN_KEY, "/v", "GamerArcade", "/t", "REG_SZ"]);
        command.args(["/d", &format!("\"{program_text}\" tray"), "/f"]);
        without_console_window(&mut command);
        if !command.output()?.status.success() {
            return Err(io::Error::other("reg add failed"));
        }
    } else if !Path::new(PACKAGED_AUTOSTART_ENTRY).exists() {
        let config = match std::env::var_os("XDG_CONFIG_HOME") {
            Some(config) => PathBuf::from(config),
            None => home()?.join(".config"),
        };
        fs::create_dir_all(config.join("autostart"))?;
        fs::write(
            config.join("autostart/gamer-arcade.desktop"),
            autostart_entry(&program_text),
        )?;
    }
    write_atomic(&marker, program_text.as_bytes())
}

/// Returns the LaunchAgent that starts `program` with `tray` when the user signs in.
fn launch_agent_plist(program: &str) -> String {
    let program = program
        .replace('&', "&amp;")
        .replace('<', "&lt;")
        .replace('>', "&gt;");
    format!(
        r#"<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>{LAUNCH_AGENT_LABEL}</string>
  <key>ProgramArguments</key><array><string>{program}</string><string>tray</string></array>
  <key>RunAtLoad</key><true/>
  <!-- Start again after a crash, but not after Quit. -->
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
  <!-- Aqua: only in the signed-in desktop session, where the virtual machine can reach the GPU. -->
  <key>LimitLoadToSessionType</key><string>Aqua</string>
  <!-- Leave the scripts the agent started running when the agent stops. -->
  <key>AbandonProcessGroup</key><true/>
  <key>EnvironmentVariables</key><dict><key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string></dict>
</dict></plist>
"#
    )
}

/// Returns the XDG autostart entry that starts `program` with `tray`.
fn autostart_entry(program: &str) -> String {
    format!(
        "[Desktop Entry]\nType=Application\nName={APP_NAME}\nExec=\"{program}\" tray\nIcon=gamer-arcade\nTerminal=false\n"
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn launch_agent_keeps_scripts_and_escapes_the_program() {
        let plist = launch_agent_plist("/Applications/A&B.app/Contents/MacOS/agent");
        assert!(plist.contains("<string>/Applications/A&amp;B.app/Contents/MacOS/agent</string>"));
        assert!(plist.contains("<key>AbandonProcessGroup</key><true/>"));
        assert!(plist.contains("<key>LimitLoadToSessionType</key><string>Aqua</string>"));
    }

    #[test]
    fn autostart_entry_starts_the_tray() {
        let entry = autostart_entry("/opt/Gamer Arcade.AppImage");
        assert!(entry.contains("\nExec=\"/opt/Gamer Arcade.AppImage\" tray\n"));
    }

    #[test]
    fn the_embedded_icon_is_square_rgba() {
        let mut reader = png::Decoder::new(io::Cursor::new(ICON_PNG))
            .read_info()
            .unwrap();
        let mut pixels = vec![0; reader.output_buffer_size().unwrap()];
        let frame = reader.next_frame(&mut pixels).unwrap();
        assert_eq!(frame.width, frame.height);
        assert_eq!(pixels.len(), (frame.width * frame.height * 4) as usize);
    }
}
