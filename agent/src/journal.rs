//! The journal: one small JSON file per command, which lets a restarted agent carry on.

use std::fs;
use std::io;
use std::sync::Arc;

use serde::{Deserialize, Serialize};

use crate::backend::{Backend, Finish, Marker, Reason, Sent};
use crate::state::{StateDir, read_json, write_json_atomic};
use crate::verify::{Envelope, RunsOn};

const LOG_TAIL_CHARACTERS: usize = 4000;

#[derive(Serialize, Deserialize, Clone, Copy, Debug, PartialEq)]
#[serde(rename_all = "lowercase")]
pub enum State {
    /// The command passed verification. Nothing was started yet.
    Verified,
    /// The script was started, or is about to be started under a name the agent can look up.
    Started,
    /// The script is over and `finish` holds the report. The backend has not accepted it yet.
    Exited,
    /// The backend accepted the finished report.
    Reported,
}

/// How to find a host command's process again.
#[derive(Serialize, Deserialize, Clone, Debug, PartialEq)]
pub struct HostHandle {
    pub pid: u32,
    /// Start time of the process in Unix seconds. It tells the process from a later one with the same pid.
    pub start_time: u64,
}

/// How to find an environment command's unit again.
#[derive(Serialize, Deserialize, Clone, Debug, PartialEq)]
pub struct UnitHandle {
    pub unit: String,
    pub boot_id: String,
    /// The journal cursor of the last line the agent has read. `None` before the first line.
    pub cursor: Option<String>,
    /// Folder in the environment that holds the command's script, parameters and secrets files.
    pub files_dir: String,
}

/// The journal file of one command. It never holds `secrets`.
#[derive(Serialize, Deserialize, Clone, Debug, PartialEq)]
pub struct Entry {
    pub command_id: String,
    pub session_id: Option<String>,
    pub kind: String,
    pub procedure: String,
    pub runs_on: RunsOn,
    pub state: State,
    pub host: Option<HostHandle>,
    pub unit: Option<UnitHandle>,
    /// Bytes of a host command's log file that the agent has already read.
    pub log_offset: u64,
    /// Number of marker lines read so far, which is the `sequence` of the last one.
    pub markers_seen: u64,
    pub last_sequence_sent: u64,
    pub unsent_markers: Vec<Marker>,
    pub log_tail: String,
    pub finish: Option<Finish>,
}

impl Entry {
    pub fn new(envelope: &Envelope) -> Self {
        Self {
            command_id: envelope.command_id.clone(),
            session_id: envelope.session_id.clone(),
            kind: envelope.kind.clone(),
            procedure: envelope.procedure.clone(),
            runs_on: envelope.runs_on,
            state: State::Verified,
            host: None,
            unit: None,
            log_offset: 0,
            markers_seen: 0,
            last_sequence_sent: 0,
            unsent_markers: Vec::new(),
            log_tail: String::new(),
            finish: None,
        }
    }
}

/// Parses `::<kind>:: <json object>` where the kind is `progress` or `result`.
/// Returns `None` for every other line, which is then log output.
pub fn parse_marker(line: &str) -> Option<(&'static str, serde_json::Value)> {
    for kind in ["progress", "result"] {
        let rest = line
            .strip_prefix("::")
            .and_then(|rest| rest.strip_prefix(kind))
            .and_then(|rest| rest.strip_prefix("::"));
        if let Some(rest) = rest {
            let data: serde_json::Value = serde_json::from_str(rest.trim()).ok()?;
            return data.is_object().then_some((kind, data));
        }
    }
    None
}

/// What a starting agent does with a journal entry it finds.
#[derive(Debug, PartialEq)]
pub enum Recovery {
    /// Nothing to follow. A stored report, if any, is sent at the next claim.
    Nothing,
    /// The script may still be running, so the agent follows it again.
    Follow,
    /// The script is gone and no exit was recorded, so the agent reports `lost`.
    Lost,
}

/// Decides what a starting agent does with `entry`.
/// `exit_recorded` says whether a host command's exit file exists.
/// `process_alive` says whether the recorded host process still runs.
/// Both are ignored for an environment command, whose runner asks the environment itself.
pub fn recovery_decision(entry: &Entry, exit_recorded: bool, process_alive: bool) -> Recovery {
    match (entry.state, entry.runs_on) {
        (State::Exited | State::Reported, _) => Recovery::Nothing,
        // The agent stopped before it recorded a start, so it cannot tell whether the script ran.
        (State::Verified, _) => Recovery::Lost,
        (State::Started, RunsOn::Environment) => Recovery::Follow,
        (State::Started, RunsOn::Host) if exit_recorded || process_alive => Recovery::Follow,
        (State::Started, RunsOn::Host) => Recovery::Lost,
    }
}

/// Reads and writes journal files.
#[derive(Clone)]
pub struct Journal {
    state_dir: StateDir,
}

impl Journal {
    pub fn new(state_dir: StateDir) -> Self {
        Self { state_dir }
    }

    fn path(&self, command_id: &str) -> std::path::PathBuf {
        self.state_dir
            .journal_dir()
            .join(format!("{command_id}.json"))
    }

    pub fn save(&self, entry: &Entry) -> io::Result<()> {
        write_json_atomic(&self.path(&entry.command_id), entry)
    }

    pub fn load(&self, command_id: &str) -> Option<Entry> {
        read_json(&self.path(command_id)).ok().flatten()
    }

    pub fn load_all(&self) -> Vec<Entry> {
        let Ok(files) = fs::read_dir(self.state_dir.journal_dir()) else {
            return Vec::new();
        };
        files
            .flatten()
            .filter(|file| file.path().extension().is_some_and(|ext| ext == "json"))
            .filter_map(|file| read_json(&file.path()).ok().flatten())
            .collect()
    }

    /// Forgets a command: removes its journal file and its host work folder.
    pub fn forget(&self, command_id: &str) {
        let _ = fs::remove_file(self.path(command_id));
        let _ = fs::remove_dir_all(self.state_dir.work_dir(command_id));
    }
}

/// A journal entry together with what is needed to save it and report from it.
pub struct Tracked {
    pub entry: Entry,
    pub journal: Journal,
    pub backend: Arc<Backend>,
}

impl Tracked {
    pub fn save(&self) {
        if let Err(error) = self.journal.save(&self.entry) {
            tracing::error!(command_id = self.entry.command_id, %error, "cannot write the journal");
        }
    }

    /// Takes one line of script output: a marker gets the next sequence number, any other line joins the log tail.
    pub fn absorb_line(&mut self, line: &str) {
        match parse_marker(line) {
            Some((kind, data)) => {
                self.entry.markers_seen += 1;
                self.entry.unsent_markers.push(Marker {
                    sequence: self.entry.markers_seen,
                    kind: kind.to_string(),
                    data,
                });
            }
            None => self.append_log(line),
        }
    }

    /// Adds `line` to the log tail and keeps only the last 4,000 characters.
    pub fn append_log(&mut self, line: &str) {
        let tail = &mut self.entry.log_tail;
        tail.push_str(line);
        tail.push('\n');
        let characters = tail.chars().count();
        if characters > LOG_TAIL_CHARACTERS {
            let cut = tail
                .char_indices()
                .nth(characters - LOG_TAIL_CHARACTERS)
                .map_or(0, |(index, _)| index);
            tail.drain(..cut);
        }
    }

    /// Saves the entry, then sends the markers that the backend has not accepted yet.
    pub async fn save_and_send_markers(&mut self) {
        self.save();
        let Some(last) = self.entry.unsent_markers.last() else {
            return;
        };
        let last_sequence = last.sequence;
        let sent = self
            .backend
            .markers(&self.entry.command_id, &self.entry.unsent_markers)
            .await;
        // A 404 means the backend no longer wants these markers, so they are dropped like accepted ones.
        if sent != Sent::Failed {
            self.entry.last_sequence_sent = last_sequence;
            self.entry.unsent_markers.clear();
            self.save();
        }
    }

    /// Records that the command is over, then reports it. Returns what `report` returns.
    pub async fn finish(&mut self, reason: Reason, exit_code: Option<i32>) -> bool {
        tracing::info!(
            command_id = self.entry.command_id,
            ?reason,
            ?exit_code,
            "command finished"
        );
        self.entry.finish = Some(Finish {
            reason,
            exit_code,
            log_tail: self.entry.log_tail.clone(),
        });
        self.entry.state = State::Exited;
        self.report().await
    }

    /// Sends the unsent markers and the finished report of an entry in state `Exited`.
    /// Returns true when the backend accepted the report or no longer holds the command.
    /// On 404 the command is forgotten. On any other failure the report stays in the journal.
    pub async fn report(&mut self) -> bool {
        self.save_and_send_markers().await;
        let Some(finish) = &self.entry.finish else {
            return false;
        };
        match self.backend.finished(&self.entry.command_id, finish).await {
            Sent::Accepted => {
                self.entry.state = State::Reported;
                self.save();
                true
            }
            Sent::Forgotten => {
                self.journal.forget(&self.entry.command_id);
                true
            }
            Sent::Failed => false,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_markers_and_leaves_other_lines_as_log() {
        let (kind, data) =
            parse_marker(r#"::progress:: {"stage": "caching", "percent": 40}"#).unwrap();
        assert_eq!(kind, "progress");
        assert_eq!(data["percent"], 40);
        assert_eq!(
            parse_marker(r#"::result::{"ok":true}"#).unwrap().0,
            "result"
        );
        for log_line in [
            "plain output",
            "::progress:: not json",
            "::progress:: [1, 2]",
            r#"::other:: {"a": 1}"#,
            r#" ::progress:: {"a": 1}"#,
            r#"::progress: {"a": 1}"#,
        ] {
            assert!(parse_marker(log_line).is_none(), "{log_line}");
        }
    }

    fn entry(state: State, runs_on: RunsOn) -> Entry {
        let envelope: Envelope = serde_json::from_value(serde_json::json!({
            "command_id": "c1", "arcade_id": "a1", "session_id": null, "kind": "action",
            "runs_on": runs_on, "procedure": "noop@1", "script_sha256": "", "parameters": {},
            "issued_at": 0, "expires_at": 0,
        }))
        .unwrap();
        Entry {
            state,
            ..Entry::new(&envelope)
        }
    }

    #[test]
    fn recovery_decisions() {
        use Recovery::*;
        use RunsOn::*;
        // (state, runner, exit file exists, process alive) and the expected decision.
        let cases = [
            (State::Verified, Host, false, false, Lost),
            (State::Verified, Environment, false, false, Lost),
            (State::Started, Host, false, true, Follow),
            (State::Started, Host, true, false, Follow),
            (State::Started, Host, false, false, Lost),
            (State::Started, Environment, false, false, Follow),
            (State::Exited, Host, false, false, Nothing),
            (State::Reported, Environment, false, false, Nothing),
        ];
        for (state, runs_on, exit_recorded, process_alive, expected) in cases {
            let decision = recovery_decision(&entry(state, runs_on), exit_recorded, process_alive);
            assert_eq!(
                decision, expected,
                "{state:?} {runs_on:?} {exit_recorded} {process_alive}"
            );
        }
    }

    #[test]
    fn journal_round_trip_numbers_markers_and_caps_the_log_tail() {
        let folder = tempfile::tempdir().unwrap();
        let journal = Journal::new(StateDir::new(Some(folder.path().to_path_buf())));
        let enrollment = crate::state::Enrollment {
            backend: "http://127.0.0.1:1".into(),
            arcade_id: "a1".into(),
            credential: "x".into(),
            redis_url: String::new(),
            redis_channel: String::new(),
        };
        let mut tracked = Tracked {
            entry: entry(State::Started, RunsOn::Host),
            journal: journal.clone(),
            backend: Arc::new(Backend::new(&enrollment).unwrap()),
        };
        tracked.absorb_line(r#"::progress:: {"n": 1}"#);
        tracked.absorb_line(&"é".repeat(5000));
        tracked.absorb_line(r#"::result:: {"n": 2}"#);
        tracked.save();
        let loaded = journal.load("c1").unwrap();
        assert_eq!(loaded, tracked.entry);
        let sequences: Vec<u64> = loaded.unsent_markers.iter().map(|m| m.sequence).collect();
        assert_eq!(sequences, [1, 2]);
        assert_eq!(loaded.log_tail.chars().count(), 4000);
        assert_eq!(journal.load_all().len(), 1);
        journal.forget("c1");
        assert!(journal.load("c1").is_none());
    }
}
