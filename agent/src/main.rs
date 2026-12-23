// The tray build has no console window on Windows. Its `enroll` and `run` therefore print nothing;
// the build without the `tray` feature is the one for a terminal.
#![cfg_attr(all(windows, feature = "tray"), windows_subsystem = "windows")]

use std::ffi::OsString;
use std::path::PathBuf;

use clap::{Parser, Subcommand};
use gamer_arcade_agent::state::{StateDir, default_arcade_name, write_json_atomic};
use gamer_arcade_agent::{agent, backend, host};

#[derive(Parser)]
#[command(
    version,
    about = "Runs the Gamer backend's signed commands on this arcade"
)]
struct Cli {
    /// Folder for the enrollment, the configuration and the journal. Defaults to a per-user folder.
    #[arg(long, global = true)]
    state_dir: Option<PathBuf>,
    /// A build with the `tray` feature runs `tray` when no subcommand is given.
    #[command(subcommand)]
    command: Option<CliCommand>,
}

#[derive(Subcommand)]
enum CliCommand {
    /// Enroll this arcade with a one-time code and store the credential in the state folder.
    #[command(alias = "enrol")]
    Enroll {
        #[arg(long)]
        backend: String,
        #[arg(long)]
        code: String,
        /// Name shown to the user. Defaults to the host name.
        #[arg(long)]
        name: Option<String>,
    },
    /// Claim and run commands until Ctrl-C or SIGTERM.
    Run,
    /// Do what `run` does behind a tray icon, with a menu to enroll and to open the logs.
    #[cfg(feature = "tray")]
    Tray,
    /// Used by the agent itself: run one script and record its exit code.
    #[command(hide = true)]
    Supervise {
        #[arg(long)]
        exit_file: PathBuf,
        #[arg(long)]
        job: String,
        #[arg(last = true)]
        command: Vec<OsString>,
    },
}

/// Returns the subcommand to run when the command line names none.
fn default_command() -> CliCommand {
    #[cfg(feature = "tray")]
    return CliCommand::Tray;
    #[cfg(not(feature = "tray"))]
    {
        use clap::CommandFactory;
        let _ = Cli::command().print_help();
        std::process::exit(2);
    }
}

fn main() -> anyhow::Result<()> {
    let cli = Cli::parse();
    let command = cli.command.unwrap_or_else(default_command);
    if let CliCommand::Supervise {
        exit_file,
        job,
        command,
    } = &command
    {
        std::process::exit(host::supervise(exit_file, job, command));
    }
    let state_dir = StateDir::new(cli.state_dir);
    #[cfg(feature = "tray")]
    if matches!(command, CliCommand::Tray) {
        return gamer_arcade_agent::tray::run(state_dir);
    }
    tracing_subscriber::fmt()
        .with_writer(std::io::stderr)
        .init();
    state_dir.migrate_enrollment()?;
    let runtime = tokio::runtime::Builder::new_multi_thread()
        .enable_all()
        .build()?;
    runtime.block_on(async {
        match command {
            CliCommand::Enroll {
                backend,
                code,
                name,
            } => {
                let name = name.unwrap_or_else(default_arcade_name);
                let enrollment = backend::enroll(&backend, &code, &name).await?;
                write_json_atomic(&state_dir.enrollment_file(), &enrollment)?;
                println!("enrolled as arcade {}", enrollment.arcade_id);
                Ok(())
            }
            CliCommand::Run => agent::run(state_dir).await,
            _ => Ok(()),
        }
    })
}
