use std::ffi::OsString;
use std::path::PathBuf;

use clap::{Parser, Subcommand};
use gamer_arcade_agent::state::{StateDir, write_json_atomic};
use gamer_arcade_agent::{agent, backend, host};

#[derive(Parser)]
#[command(
    version,
    about = "Runs the Gamer backend's signed commands on this arcade"
)]
struct Cli {
    /// Folder for the enrolment, the configuration and the journal. Defaults to a per-user folder.
    #[arg(long, global = true)]
    state_dir: Option<PathBuf>,
    #[command(subcommand)]
    command: CliCommand,
}

#[derive(Subcommand)]
enum CliCommand {
    /// Enrol this arcade with a one-time code and store the credential in the state folder.
    Enrol {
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

fn main() -> anyhow::Result<()> {
    let cli = Cli::parse();
    if let CliCommand::Supervise {
        exit_file,
        job,
        command,
    } = &cli.command
    {
        std::process::exit(host::supervise(exit_file, job, command));
    }
    tracing_subscriber::fmt()
        .with_writer(std::io::stderr)
        .init();
    let state_dir = StateDir::new(cli.state_dir);
    let runtime = tokio::runtime::Builder::new_multi_thread()
        .enable_all()
        .build()?;
    runtime.block_on(async {
        match cli.command {
            CliCommand::Enrol {
                backend,
                code,
                name,
            } => {
                let name = name
                    .or_else(|| sysinfo::System::host_name().ok())
                    .unwrap_or_else(|| "arcade".to_string());
                let enrolment = backend::enrol(&backend, &code, &name).await?;
                write_json_atomic(&state_dir.enrolment_file(), &enrolment)?;
                println!("enrolled as arcade {}", enrolment.arcade_id);
                Ok(())
            }
            CliCommand::Run => agent::run(state_dir).await,
            CliCommand::Supervise { .. } => Ok(()),
        }
    })
}
