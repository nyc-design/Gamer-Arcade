//! The agent's loop: subscribe for nudges, claim commands, start runners, send stored reports.

use std::collections::{HashMap, HashSet};
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::sync::{Arc, Mutex, PoisonError};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

use anyhow::Context as _;
use ed25519_dalek::VerifyingKey;
use futures_util::StreamExt;
use tokio::sync::{mpsc, watch};

use crate::backend::{Backend, ClaimError, Finish, Reason, Sent};
use crate::environment::{self, ExecFactory};
use crate::host::{self, Payload, RunContext};
use crate::journal::{Entry, Journal, Recovery, State, Tracked, recovery_decision};
use crate::state::{Enrollment, StateDir, read_json};
use crate::verify::{COMPILED_KEYS, Command, Refusal, RunsOn, decode_keys, valid_id, verify};

const RECONNECT_START: Duration = Duration::from_secs(1);
const RECONNECT_MAX: Duration = Duration::from_secs(30);
const REDIS_CONNECT_TIMEOUT: Duration = Duration::from_secs(15);
const REDIS_KEEPALIVE: Duration = Duration::from_secs(30);

enum Event {
    /// One of the contract's moments to claim has come.
    ClaimDue,
    /// A runner is over. `reported` says whether its finished report was delivered.
    RunnerDone { command_id: String, reported: bool },
}

/// What the loop is doing right now. The loop writes it and the tray shows it as one line.
#[derive(Default)]
pub struct Status {
    /// True while the Redis subscription is established.
    subscribed: AtomicBool,
    /// Number of commands that a runner follows.
    running_commands: AtomicUsize,
    error: Mutex<Option<String>>,
}

impl Status {
    /// Sets the error that the status line shows. `None` removes the error.
    pub fn set_error(&self, error: Option<String>) {
        *self.error.lock().unwrap_or_else(PoisonError::into_inner) = error;
    }

    /// Returns the status line. `enrolled` says whether the enrollment file exists.
    pub fn line(&self, enrolled: bool) -> String {
        let error = self.error.lock().unwrap_or_else(PoisonError::into_inner);
        if let Some(error) = &*error {
            format!("Error: {error}")
        } else if !enrolled {
            "Not enrolled".to_string()
        } else if self.running_commands.load(Ordering::Relaxed) > 0 {
            "Running a session".to_string()
        } else if self.subscribed.load(Ordering::Relaxed) {
            "Online".to_string()
        } else {
            "Offline".to_string()
        }
    }
}

struct Agent {
    status: Arc<Status>,
    state_dir: StateDir,
    arcade_id: String,
    journal: Journal,
    backend: Arc<Backend>,
    context: Arc<RunContext>,
    keys: HashMap<String, VerifyingKey>,
    make_exec: Arc<ExecFactory>,
    /// The commands that a runner follows right now, each with the switch that cancels it.
    active: HashMap<String, watch::Sender<bool>>,
    events: mpsc::UnboundedSender<Event>,
    /// True after a 401: the user revoked the arcade and the agent stops asking.
    revoked: bool,
}

/// Runs the agent until Ctrl-C or SIGTERM. Scripts that still run are left running.
pub async fn run(state_dir: StateDir) -> anyhow::Result<()> {
    run_with_status(state_dir, Arc::default()).await
}

/// Does what `run` does and keeps `status` up to date while it runs.
pub async fn run_with_status(state_dir: StateDir, status: Arc<Status>) -> anyhow::Result<()> {
    let enrollment: Enrollment = read_json(&state_dir.enrollment_file())?
        .context("this arcade is not enrolled: run the `enroll` subcommand first")?;
    let config = state_dir
        .load_config()
        .context("config.json cannot be read")?;
    #[allow(unused_mut)]
    let mut keys = decode_keys(COMPILED_KEYS.iter().copied());
    #[cfg(feature = "test-keys")]
    keys.extend(decode_keys(
        config
            .test_keys
            .iter()
            .map(|(key_id, key)| (key_id.as_str(), key.as_str())),
    ));

    let (events, mut events_receiver) = mpsc::unbounded_channel();
    let mut agent = Agent {
        arcade_id: enrollment.arcade_id.clone(),
        journal: Journal::new(state_dir.clone()),
        backend: Arc::new(Backend::new(&enrollment)?),
        context: Arc::new(RunContext {
            state_dir: state_dir.clone(),
            arcade_id: enrollment.arcade_id.clone(),
            uv: config.uv.unwrap_or_else(host::default_uv),
        }),
        keys,
        make_exec: Arc::new(environment::real_exec),
        active: HashMap::new(),
        events: events.clone(),
        revoked: false,
        state_dir,
        status: status.clone(),
    };
    status.set_error(None);
    agent.recover().await;
    agent.publish_running();
    tokio::spawn(subscribe_forever(
        enrollment.redis_url.clone(),
        enrollment.redis_channel.clone(),
        events,
        status,
    ));

    let shutdown = shutdown_signal();
    tokio::pin!(shutdown);
    // Claims run one at a time, here. Events that arrive during a claim wait in the channel and
    // together cause one more claim after it.
    let mut claim_due = true;
    loop {
        if claim_due && !agent.revoked {
            claim_due = false;
            tokio::select! {
                _ = &mut shutdown => break,
                _ = agent.claim() => {}
            }
            agent.publish_running();
        }
        tokio::select! {
            _ = &mut shutdown => break,
            Some(event) = events_receiver.recv() => claim_due |= agent.handle(event),
        }
        while let Ok(event) = events_receiver.try_recv() {
            claim_due |= agent.handle(event);
        }
        agent.publish_running();
    }
    tracing::info!("stopping; scripts that still run are followed again at the next start");
    Ok(())
}

async fn shutdown_signal() {
    #[cfg(unix)]
    {
        use tokio::signal::unix::{SignalKind, signal};
        match signal(SignalKind::terminate()) {
            Ok(mut terminate) => tokio::select! {
                _ = tokio::signal::ctrl_c() => {}
                _ = terminate.recv() => {}
            },
            Err(_) => drop(tokio::signal::ctrl_c().await),
        }
    }
    #[cfg(not(unix))]
    drop(tokio::signal::ctrl_c().await);
}

/// Keeps a subscription to `channel` and sends `ClaimDue` each time the subscription is
/// established and each time a message arrives. Reconnects with a growing pause.
async fn subscribe_forever(
    url: String,
    channel: String,
    events: mpsc::UnboundedSender<Event>,
    status: Arc<Status>,
) {
    let mut pause = RECONNECT_START;
    loop {
        let result = subscribe_once(&url, &channel, &events, &mut pause, &status).await;
        status.subscribed.store(false, Ordering::Relaxed);
        match result {
            Ok(()) => tracing::warn!("the Redis subscription ended, connecting again"),
            Err(error) => tracing::warn!(%error, "the Redis subscription failed, connecting again"),
        }
        tokio::time::sleep(pause).await;
        pause = (pause * 2).min(RECONNECT_MAX);
    }
}

async fn subscribe_once(
    url: &str,
    channel: &str,
    events: &mpsc::UnboundedSender<Event>,
    pause: &mut Duration,
    status: &Status,
) -> anyhow::Result<()> {
    let client = redis::Client::open(url)?;
    let connection = tokio::time::timeout(REDIS_CONNECT_TIMEOUT, client.get_async_pubsub())
        .await
        .context("connecting to Redis timed out")??;
    let (mut sink, mut messages) = connection.split();
    sink.subscribe(channel).await?;
    tracing::info!(channel, "subscribed");
    status.subscribed.store(true, Ordering::Relaxed);
    *pause = RECONNECT_START;
    let _ = events.send(Event::ClaimDue);
    // The ping only finds a connection that died without a word. It never causes a claim.
    let mut keepalive = tokio::time::interval(REDIS_KEEPALIVE);
    keepalive.tick().await;
    loop {
        tokio::select! {
            message = messages.next() => {
                if message.is_none() {
                    return Ok(());
                }
                let _ = events.send(Event::ClaimDue);
            }
            _ = keepalive.tick() => {
                tokio::time::timeout(REDIS_CONNECT_TIMEOUT, sink.ping::<redis::Value>())
                    .await
                    .context("Redis did not answer a ping")??;
            }
        }
    }
}

fn now_unix_seconds() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_or(0, |since_epoch| since_epoch.as_secs())
}

/// Reads `command_id` out of an envelope that is not verified yet. It is used only to look the
/// command up in the journal and to address a refusal report.
fn unverified_command_id(command: &Command) -> Option<String> {
    let envelope: serde_json::Value = serde_json::from_str(&command.envelope).ok()?;
    Some(envelope.get("command_id")?.as_str()?.to_string())
}

impl Agent {
    /// Copies the number of followed commands into the status.
    fn publish_running(&self) {
        self.status
            .running_commands
            .store(self.active.len(), Ordering::Relaxed);
    }

    /// Returns true when the event is one of the contract's moments to claim.
    fn handle(&mut self, event: Event) -> bool {
        match event {
            Event::ClaimDue => true,
            Event::RunnerDone {
                command_id,
                reported,
            } => {
                self.active.remove(&command_id);
                reported
            }
        }
    }

    fn tracked(&self, entry: Entry) -> Tracked {
        Tracked {
            entry,
            journal: self.journal.clone(),
            backend: self.backend.clone(),
        }
    }

    /// Looks at every journal entry once at start: follows scripts that may still run and
    /// reports as `lost` the ones that are gone without a recorded exit.
    async fn recover(&mut self) {
        for entry in self.journal.load_all() {
            let command_id = &entry.command_id;
            let exit_recorded = host::recorded_exit_code(&self.state_dir, command_id).is_some();
            let process_alive = entry.host.as_ref().is_some_and(host::process_alive);
            match recovery_decision(&entry, exit_recorded, process_alive) {
                Recovery::Nothing => {}
                Recovery::Follow => {
                    tracing::info!(command_id, "following a command from before the restart");
                    self.spawn_runner(entry, None);
                }
                Recovery::Lost => {
                    self.tracked(entry).finish(Reason::Lost, None).await;
                }
            }
        }
    }

    /// Starts the task that runs or follows one command until it is over.
    fn spawn_runner(&mut self, entry: Entry, payload: Option<Payload>) {
        let (cancel, mut cancelled) = watch::channel(false);
        self.active.insert(entry.command_id.clone(), cancel);
        let mut tracked = self.tracked(entry);
        let context = self.context.clone();
        let make_exec = self.make_exec.clone();
        let events = self.events.clone();
        tokio::spawn(async move {
            let payload = payload.as_ref();
            let reported = match tracked.entry.runs_on {
                RunsOn::Host => {
                    let reported =
                        host::run_host(&context, &mut tracked, payload, &mut cancelled).await;
                    if reported {
                        let _ = std::fs::remove_dir_all(
                            context.state_dir.work_dir(&tracked.entry.command_id),
                        );
                    }
                    reported
                }
                RunsOn::Environment => {
                    environment::run_environment(
                        &context,
                        &mut tracked,
                        payload,
                        &mut cancelled,
                        &*make_exec,
                    )
                    .await
                }
            };
            let _ = events.send(Event::RunnerDone {
                command_id: tracked.entry.command_id.clone(),
                reported,
            });
        });
    }

    /// Reports a command that never got a journal entry, such as a refused one. When the report
    /// fails nothing is stored: the backend lists the command again at the next claim.
    async fn report_unstarted(&self, command_id: &str, reason: Reason, log_tail: &str) {
        tracing::warn!(command_id, ?reason, log_tail, "command not started");
        let finish = Finish {
            reason,
            exit_code: None,
            log_tail: log_tail.to_string(),
        };
        if self.backend.finished(command_id, &finish).await == Sent::Accepted {
            let _ = self.events.send(Event::ClaimDue);
        }
    }

    /// Sends the stored reports, asks the backend for work, and acts on the answer.
    async fn claim(&mut self) {
        for entry in self.journal.load_all() {
            if entry.state != State::Exited || self.active.contains_key(&entry.command_id) {
                continue;
            }
            let mut tracked = self.tracked(entry);
            if tracked.report().await {
                let _ = std::fs::remove_dir_all(self.state_dir.work_dir(&tracked.entry.command_id));
                if let Some(unit) = &tracked.entry.unit {
                    environment::clean_up(
                        &self.state_dir,
                        tracked.entry.session_id.as_deref(),
                        unit,
                        &*self.make_exec,
                    )
                    .await;
                }
            }
        }

        let answer = match self.backend.claim().await {
            Ok(answer) => answer,
            Err(ClaimError::Revoked) => {
                tracing::error!(
                    "the backend answered 401: this arcade was revoked and must be enrolled again"
                );
                self.revoked = true;
                self.status
                    .set_error(Some("this arcade was revoked, enroll it again".to_string()));
                return;
            }
            Err(ClaimError::Other(error)) => {
                tracing::warn!(%error, "claim failed");
                return;
            }
        };

        let cancel_ids: HashSet<&str> = answer
            .cancel_command_ids
            .iter()
            .map(String::as_str)
            .collect();
        let mut listed = HashSet::new();
        for command in &answer.commands {
            let Some(command_id) = unverified_command_id(command) else {
                tracing::warn!("ignoring a command whose envelope has no command_id");
                continue;
            };
            listed.insert(command_id.clone());
            if !valid_id(&command_id) {
                let why = Refusal::BadId.to_string();
                self.report_unstarted(&command_id, Reason::Refused, &why)
                    .await;
                continue;
            }
            // A command that the agent has seen is never started again.
            if self.active.contains_key(&command_id) || self.journal.load(&command_id).is_some() {
                continue;
            }
            if cancel_ids.contains(command_id.as_str()) {
                self.report_unstarted(
                    &command_id,
                    Reason::Cancelled,
                    "cancelled before it started",
                )
                .await;
                continue;
            }
            let envelope = match verify(command, &self.keys, &self.arcade_id, now_unix_seconds()) {
                Ok(envelope) => envelope,
                Err(refusal) => {
                    self.report_unstarted(&command_id, Reason::Refused, &refusal.to_string())
                        .await;
                    continue;
                }
            };
            if envelope.runs_on == RunsOn::Environment
                && self
                    .state_dir
                    .environment_for(envelope.session_id.as_deref())
                    .is_none()
            {
                let why = "refused: the environment is not running";
                self.report_unstarted(&command_id, Reason::Refused, why)
                    .await;
                continue;
            }
            let entry = Entry::new(&envelope);
            if let Err(error) = self.journal.save(&entry) {
                tracing::error!(command_id, %error, "cannot write the journal, command not started");
                continue;
            }
            tracing::info!(
                command_id,
                kind = envelope.kind,
                procedure = envelope.procedure,
                runs_on = ?envelope.runs_on,
                "starting command"
            );
            let secrets = match &command.secrets {
                Some(serde_json::Value::Object(secrets)) if !secrets.is_empty() => {
                    Some(serde_json::Value::Object(secrets.clone()).to_string())
                }
                _ => None,
            };
            let payload = Payload {
                script: command.script.clone(),
                parameters: serde_json::Value::Object(envelope.parameters).to_string(),
                secrets,
            };
            self.spawn_runner(entry, Some(payload));
        }

        for command_id in &answer.cancel_command_ids {
            if let Some(cancel) = self.active.get(command_id) {
                tracing::info!(command_id, "cancelling");
                let _ = cancel.send(true);
            }
        }

        // A reported command is kept until the backend stops listing it, so that a late duplicate
        // of it is recognised.
        for entry in self.journal.load_all() {
            let command_id = &entry.command_id;
            if entry.state == State::Reported
                && !listed.contains(command_id)
                && !self.active.contains_key(command_id)
            {
                self.journal.forget(command_id);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn status_line_names_the_most_specific_state() {
        let status = Status::default();
        assert_eq!(status.line(false), "Not enrolled");
        assert_eq!(status.line(true), "Offline");
        status.subscribed.store(true, Ordering::Relaxed);
        assert_eq!(status.line(true), "Online");
        status.running_commands.store(1, Ordering::Relaxed);
        assert_eq!(status.line(true), "Running a session");
        status.set_error(Some("no disk".to_string()));
        assert_eq!(status.line(true), "Error: no disk");
        status.set_error(None);
        assert_eq!(status.line(true), "Running a session");
    }
}
