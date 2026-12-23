//! Runs the real agent binary against an in-process fake backend and a real Redis.
//!
//! Redis comes from `GAMER_TEST_REDIS_URL`, or else from a Docker container that the tests start
//! once and leave running (`docker rm -f gamer-arcade-agent-test-redis` removes it).
#![cfg(unix)]

use std::collections::HashMap;
use std::os::unix::fs::PermissionsExt;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::{Arc, Mutex, OnceLock};
use std::time::{Duration, Instant};

use axum::extract::{Path as UrlPath, State};
use axum::http::{HeaderMap, StatusCode};
use axum::routing::post;
use axum::{Json, Router};
use base64::Engine;
use base64::engine::general_purpose::STANDARD as BASE64;
use ed25519_dalek::{Signer, SigningKey};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};

const ARCADE: &str = "a1";
const CREDENTIAL: &str = "test-credential";
const SECRET: &str = "hunter2-secret";

/// What the fake backend holds and what it has received.
#[derive(Default)]
struct Fake {
    /// The commands the arcade holds as claimed. A finished report removes its command.
    commands: Vec<Value>,
    cancel: Vec<String>,
    claims: usize,
    markers: HashMap<String, Vec<Value>>,
    finished: HashMap<String, Vec<Value>>,
    /// While true, the finished endpoint answers 500.
    fail_finished: bool,
    /// While true, a finished report does not remove its command, as if the claim answer were
    /// computed before the report arrived.
    keep_listed: bool,
    /// When the key's finished report arrives, the value joins `cancel`.
    cancel_when_finished: HashMap<String, String>,
    redis_url: String,
    redis_channel: String,
}

type Shared = Arc<Mutex<Fake>>;

fn authorised(headers: &HeaderMap) -> bool {
    headers
        .get("authorization")
        .and_then(|value| value.to_str().ok())
        == Some(&format!("Bearer {CREDENTIAL}"))
}

fn holds(fake: &Fake, command_id: &str) -> bool {
    fake.commands
        .iter()
        .any(|command| command_id_of(command) == command_id)
}

fn command_id_of(command: &Value) -> String {
    let envelope: Value = serde_json::from_str(command["envelope"].as_str().unwrap()).unwrap();
    envelope["command_id"].as_str().unwrap().to_string()
}

async fn enroll(State(fake): State<Shared>, Json(body): Json<Value>) -> (StatusCode, Json<Value>) {
    let fake = fake.lock().unwrap();
    if body["code"] != "GOOD-CODE"
        || body["name"] != "Test PC"
        || body["os"] != std::env::consts::OS
        || body["arch"]
            != if cfg!(target_arch = "aarch64") {
                "arm64"
            } else {
                "x86_64"
            }
        || body["agent_version"] != env!("CARGO_PKG_VERSION")
    {
        return (StatusCode::FORBIDDEN, Json(json!({})));
    }
    let answer = json!({"arcade_id": ARCADE, "credential": CREDENTIAL,
        "redis_url": fake.redis_url, "redis_channel": fake.redis_channel});
    (StatusCode::OK, Json(answer))
}

async fn claim(
    State(fake): State<Shared>,
    UrlPath(arcade): UrlPath<String>,
    headers: HeaderMap,
) -> (StatusCode, Json<Value>) {
    if !authorised(&headers) || arcade != ARCADE {
        return (StatusCode::UNAUTHORIZED, Json(json!({})));
    }
    let mut fake = fake.lock().unwrap();
    fake.claims += 1;
    (
        StatusCode::OK,
        Json(json!({"commands": fake.commands, "cancel_command_ids": fake.cancel})),
    )
}

async fn markers(
    State(fake): State<Shared>,
    UrlPath((_, command_id)): UrlPath<(String, String)>,
    Json(body): Json<Value>,
) -> StatusCode {
    let mut fake = fake.lock().unwrap();
    if !holds(&fake, &command_id) {
        return StatusCode::NOT_FOUND;
    }
    let received = fake.markers.entry(command_id).or_default();
    received.extend(body["markers"].as_array().unwrap().iter().cloned());
    StatusCode::NO_CONTENT
}

async fn finished(
    State(fake): State<Shared>,
    UrlPath((_, command_id)): UrlPath<(String, String)>,
    Json(body): Json<Value>,
) -> StatusCode {
    let mut fake = fake.lock().unwrap();
    if !holds(&fake, &command_id) {
        return StatusCode::NOT_FOUND;
    }
    if fake.fail_finished {
        return StatusCode::INTERNAL_SERVER_ERROR;
    }
    if !fake.keep_listed {
        fake.commands
            .retain(|command| command_id_of(command) != command_id);
    }
    fake.cancel.retain(|cancelled| *cancelled != command_id);
    if let Some(next) = fake.cancel_when_finished.remove(&command_id) {
        fake.cancel.push(next);
    }
    fake.finished.entry(command_id).or_default().push(body);
    StatusCode::NO_CONTENT
}

/// Returns the URL of a Redis for the tests, starting the Docker container when needed.
fn redis_url() -> &'static str {
    static URL: OnceLock<String> = OnceLock::new();
    URL.get_or_init(|| {
        if let Ok(url) = std::env::var("GAMER_TEST_REDIS_URL") {
            return url;
        }
        let name = "gamer-arcade-agent-test-redis";
        let docker = |arguments: &[&str]| {
            let output = Command::new("docker")
                .args(arguments)
                .output()
                .expect("docker is needed, or set GAMER_TEST_REDIS_URL");
            String::from_utf8_lossy(&output.stdout).trim().to_string()
        };
        if docker(&["port", name, "6379/tcp"]).is_empty() {
            docker(&[
                "run",
                "-d",
                "--rm",
                "--name",
                name,
                "-p",
                "127.0.0.1::6379",
                "redis:7-alpine",
            ]);
        }
        let deadline = Instant::now() + Duration::from_secs(60);
        loop {
            let address = docker(&["port", name, "6379/tcp"]);
            if !address.is_empty() && std::net::TcpStream::connect(&address).is_ok() {
                return format!("redis://{address}/");
            }
            assert!(
                Instant::now() < deadline,
                "the Redis container did not start; set GAMER_TEST_REDIS_URL"
            );
            std::thread::sleep(Duration::from_millis(200));
        }
    })
}

fn signing_key() -> SigningKey {
    // A key for these tests only. Its public half reaches the agent through config.json.
    SigningKey::from_bytes(&[42; 32])
}

/// Builds a signed command that expires in an hour. `session_id` is `s1`.
fn command(
    command_id: &str,
    runs_on: &str,
    script: &str,
    parameters: Value,
    secrets: Option<Value>,
) -> Value {
    let now = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_secs();
    let envelope = json!({
        "command_id": command_id, "arcade_id": ARCADE, "session_id": "s1", "kind": "action",
        "runs_on": runs_on, "procedure": "test@1",
        "script_sha256": hex::encode(Sha256::digest(script.as_bytes())),
        "parameters": parameters, "issued_at": now, "expires_at": now + 3600,
    })
    .to_string();
    let signature = BASE64.encode(signing_key().sign(envelope.as_bytes()).to_bytes());
    let mut command =
        json!({"envelope": envelope, "signature": signature, "key_id": "test-1", "script": script});
    if let Some(secrets) = secrets {
        command["secrets"] = secrets;
    }
    command
}

/// A fake backend, a state folder and at most one running agent process.
struct Harness {
    fake: Shared,
    backend_url: String,
    folder: tempfile::TempDir,
    agent: Option<Child>,
}

impl Harness {
    /// Starts the fake backend and prepares a state folder that is already enrolled.
    /// `redis_url` is what the agent connects to, and the channel is unique to this harness.
    async fn new(redis_url: &str) -> Self {
        let folder = tempfile::tempdir().unwrap();
        let channel = format!(
            "arcade:{}",
            folder.path().file_name().unwrap().to_string_lossy()
        );
        let fake: Shared = Arc::new(Mutex::new(Fake {
            redis_url: redis_url.to_string(),
            redis_channel: channel.clone(),
            ..Fake::default()
        }));
        let router = Router::new()
            .route("/api/arcades/enroll", post(enroll))
            .route("/api/arcades/{arcade}/commands/claim", post(claim))
            .route(
                "/api/arcades/{arcade}/commands/{command}/markers",
                post(markers),
            )
            .route(
                "/api/arcades/{arcade}/commands/{command}/finished",
                post(finished),
            )
            .with_state(fake.clone());
        let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
        let backend_url = format!("http://{}", listener.local_addr().unwrap());
        tokio::spawn(async move { axum::serve(listener, router).await.unwrap() });

        let harness = Self {
            fake,
            backend_url,
            folder,
            agent: None,
        };
        // The stub runs the script with python3, so the tests do not need uv.
        let uv = harness.state_dir().join("uv-stub");
        std::fs::write(
            &uv,
            "#!/bin/sh\n# Called as: uv-stub run --script <file>\nexec python3 \"$3\"\n",
        )
        .unwrap();
        std::fs::set_permissions(&uv, std::fs::Permissions::from_mode(0o755)).unwrap();
        let public_key = BASE64.encode(signing_key().verifying_key().to_bytes());
        harness.write(
            "config.json",
            &json!({"uv": uv, "test_keys": {"test-1": public_key}}),
        );
        harness.write(
            "enrollment.json",
            &json!({"backend": harness.backend_url, "arcade_id": ARCADE,
            "credential": CREDENTIAL, "redis_url": redis_url, "redis_channel": channel}),
        );
        harness
    }

    fn state_dir(&self) -> &Path {
        self.folder.path()
    }

    fn write(&self, name: &str, value: &Value) {
        std::fs::write(self.state_dir().join(name), value.to_string()).unwrap();
    }

    fn agent_command(&self) -> Command {
        let binary = std::env::var("GAMER_ARCADE_AGENT_BIN")
            .unwrap_or_else(|_| env!("CARGO_BIN_EXE_gamer-arcade-agent").to_string());
        let mut command = Command::new(binary);
        command.arg("--state-dir").arg(self.state_dir());
        command
    }

    fn start_agent(&mut self) {
        let log = std::fs::OpenOptions::new()
            .create(true)
            .append(true)
            .open(self.state_dir().join("agent.log"))
            .unwrap();
        let child = self
            .agent_command()
            .arg("run")
            .stdin(Stdio::null())
            .stderr(log)
            .spawn()
            .unwrap();
        self.agent = Some(child);
    }

    /// Ends the agent with SIGKILL, so it gets no chance to tidy up.
    fn kill_agent(&mut self) {
        if let Some(mut agent) = self.agent.take() {
            agent.kill().unwrap();
            agent.wait().unwrap();
        }
    }

    fn fake<T>(&self, read: impl FnOnce(&mut Fake) -> T) -> T {
        read(&mut self.fake.lock().unwrap())
    }

    /// Publishes on the agent's channel and returns how many subscribers got the message.
    async fn nudge(&self) -> i64 {
        let (url, channel) = self.fake(|fake| (fake.redis_url.clone(), fake.redis_channel.clone()));
        let client = redis::Client::open(url).unwrap();
        let mut connection = client.get_multiplexed_async_connection().await.unwrap();
        redis::cmd("PUBLISH")
            .arg(channel)
            .arg("ignored")
            .query_async(&mut connection)
            .await
            .unwrap()
    }

    /// Waits until `check` returns a value. Panics with the agent's log after 30 seconds.
    async fn wait_for<T>(&self, what: &str, check: impl Fn(&mut Fake) -> Option<T>) -> T {
        let deadline = Instant::now() + Duration::from_secs(30);
        loop {
            if let Some(value) = self.fake(&check) {
                return value;
            }
            if Instant::now() > deadline {
                let log =
                    std::fs::read_to_string(self.state_dir().join("agent.log")).unwrap_or_default();
                panic!("timed out waiting for {what}\n--- agent log ---\n{log}");
            }
            tokio::time::sleep(Duration::from_millis(50)).await;
        }
    }

    async fn wait_finished(&self, command_id: &str) -> Value {
        let what = format!("the finished report of {command_id}");
        self.wait_for(&what, |fake| {
            fake.finished
                .get(command_id)
                .map(|reports| reports[0].clone())
        })
        .await
    }

    async fn wait_marker(&self, command_id: &str) -> Value {
        let what = format!("a marker of {command_id}");
        self.wait_for(&what, |fake| {
            fake.markers
                .get(command_id)
                .map(|markers| markers[0].clone())
        })
        .await
    }

    fn marker_sequences(&self, command_id: &str) -> Vec<u64> {
        let mut sequences: Vec<u64> = self
            .fake(|fake| fake.markers.get(command_id).cloned().unwrap_or_default())
            .iter()
            .map(|marker| marker["sequence"].as_u64().unwrap())
            .collect();
        sequences.sort();
        sequences.dedup();
        sequences
    }

    fn finished_count(&self, command_id: &str) -> usize {
        self.fake(|fake| fake.finished.get(command_id).map_or(0, Vec::len))
    }

    fn journal(&self, command_id: &str) -> Option<Value> {
        let text = std::fs::read_to_string(
            self.state_dir()
                .join("commands")
                .join(format!("{command_id}.json")),
        )
        .ok()?;
        serde_json::from_str(&text).ok()
    }
}

impl Drop for Harness {
    fn drop(&mut self) {
        self.kill_agent();
    }
}

/// True when the process is gone or is only an entry that waits to be collected.
fn process_ended(pid: u64) -> bool {
    let output = Command::new("ps")
        .args(["-o", "stat=", "-p", &pid.to_string()])
        .output()
        .unwrap();
    let state = String::from_utf8_lossy(&output.stdout).trim().to_string();
    state.is_empty() || state.starts_with('Z')
}

fn kill_process(pid: u64) {
    let _ = Command::new("kill")
        .args(["-KILL", &pid.to_string()])
        .status();
}

fn files_under(folder: &Path) -> Vec<PathBuf> {
    let mut files = Vec::new();
    for item in std::fs::read_dir(folder).unwrap().flatten() {
        if item.path().is_dir() {
            files.extend(files_under(&item.path()));
        } else {
            files.push(item.path());
        }
    }
    files
}

const LONG_SCRIPT: &str = r#"
import json, os, subprocess, time
child = subprocess.Popen(["sleep", "300"])
detached = subprocess.Popen(["sleep", "300"], start_new_session=True)
print("::progress:: " + json.dumps({"pid": os.getpid(), "child": child.pid, "detached": detached.pid}))
time.sleep(300)
"#;

#[tokio::test(flavor = "multi_thread")]
async fn enrolls_then_claims_on_start_and_on_nudge_but_not_on_a_timer() {
    let mut harness = Harness::new(redis_url()).await;
    std::fs::remove_file(harness.state_dir().join("enrollment.json")).unwrap();
    let enroll = |code: &str| {
        harness
            .agent_command()
            .args([
                "enroll",
                "--backend",
                &harness.backend_url,
                "--code",
                code,
                "--name",
                "Test PC",
            ])
            .stderr(Stdio::null())
            .stdout(Stdio::null())
            .status()
            .unwrap()
    };
    let enrollment_file = harness.state_dir().join("enrollment.json");
    assert!(!enroll("WRONG").success());
    assert!(!enrollment_file.exists());
    assert!(enroll("GOOD-CODE").success());
    let saved = std::fs::read(&enrollment_file).unwrap();
    assert!(!enroll("WRONG").success());
    assert!(std::fs::read(&enrollment_file).unwrap() == saved);
    assert_eq!(
        std::fs::metadata(&enrollment_file)
            .unwrap()
            .permissions()
            .mode()
            & 0o777,
        0o600
    );

    harness.start_agent();
    // One claim at start and one when the subscription is established.
    harness
        .wait_for("two claims", |fake| (fake.claims >= 2).then_some(()))
        .await;
    tokio::time::sleep(Duration::from_secs(2)).await;
    assert_eq!(
        harness.fake(|fake| fake.claims),
        2,
        "the agent must not claim on a timer"
    );
    assert_eq!(harness.nudge().await, 1, "exactly the agent is subscribed");
    harness
        .wait_for("a claim after the nudge", |fake| {
            (fake.claims >= 3).then_some(())
        })
        .await;
    tokio::time::sleep(Duration::from_millis(500)).await;
    assert_eq!(harness.fake(|fake| fake.claims), 3);
}

#[tokio::test(flavor = "multi_thread")]
async fn migrates_credentials_once_and_claims_after_restart() {
    let mut harness = Harness::new(redis_url()).await;
    let current = harness.state_dir().join("enrollment.json");
    let legacy = harness.state_dir().join("enrolment.json");
    let saved = std::fs::read(&current).unwrap();
    std::fs::rename(&current, &legacy).unwrap();

    harness.start_agent();
    harness
        .wait_for("claim after migration", |fake| {
            (fake.claims >= 1).then_some(())
        })
        .await;
    harness.kill_agent();
    assert!(!legacy.exists());
    assert!(std::fs::read(&current).unwrap() == saved);
    assert_eq!(
        std::fs::metadata(&current).unwrap().permissions().mode() & 0o777,
        0o600
    );

    // A stale file must not replace the working credential, even after a process kill.
    std::fs::write(&legacy, b"stale").unwrap();
    let before = harness.fake(|fake| fake.claims);
    harness.start_agent();
    harness
        .wait_for("claim after restart", |fake| {
            (fake.claims > before).then_some(())
        })
        .await;
    assert!(std::fs::read(&current).unwrap() == saved);
    assert_eq!(std::fs::read(&legacy).unwrap(), b"stale");
}

#[test]
fn invalid_legacy_enrollment_is_not_replaced_or_disclosed() {
    let folder = tempfile::tempdir().unwrap();
    let state = gamer_arcade_agent::state::StateDir::new(Some(folder.path().to_owned()));
    let legacy = folder.path().join("enrolment.json");
    std::fs::write(&legacy, br#""private-test-value""#).unwrap();
    let error = state.migrate_enrollment().unwrap_err();
    assert_eq!(error.kind(), std::io::ErrorKind::InvalidData);
    assert!(!error.to_string().contains("private-test-value"));
    assert!(!state.enrollment_file().exists());
    assert_eq!(std::fs::read(&legacy).unwrap(), br#""private-test-value""#);
}

#[tokio::test(flavor = "multi_thread")]
async fn host_command_with_markers_runs_to_exit_and_is_reported_once() {
    let mut harness = Harness::new(redis_url()).await;
    let script = r#"
import json, os, sys
parameters = json.load(open(os.environ["GAMER_PARAMETERS"]))
secrets = json.load(open(os.environ["GAMER_SECRETS"]))
print("::progress:: " + json.dumps({"stage": parameters["stage"], "secret_length": len(secrets["webdav_token"])}))
print("ids", os.environ["GAMER_COMMAND_ID"], os.environ["GAMER_ARCADE_ID"], os.environ["GAMER_SESSION_ID"])
print("state dir", os.environ["GAMER_STATE_DIR"])
print("on stderr", file=sys.stderr)
print('::result:: {"ok": true}')
sys.exit(3)
"#;
    let secrets = json!({"webdav_token": SECRET});
    harness.fake(|fake| {
        fake.commands.push(command(
            "c1",
            "host",
            script,
            json!({"stage": "caching"}),
            Some(secrets),
        ))
    });
    harness.start_agent();

    let report = harness.wait_finished("c1").await;
    assert_eq!(report["reason"], "exited");
    assert_eq!(report["exit_code"], 3);
    let log_tail = report["log_tail"].as_str().unwrap();
    let state_dir_line = format!("state dir {}\n", harness.state_dir().display());
    for expected in ["ids c1 a1 s1", state_dir_line.as_str(), "on stderr"] {
        assert!(
            log_tail.contains(expected),
            "{expected:?} is missing in {log_tail:?}"
        );
    }
    assert!(
        !log_tail.contains("::progress::"),
        "marker lines are not log output"
    );
    let markers = harness.fake(|fake| fake.markers["c1"].clone());
    assert_eq!(
        markers,
        [
            json!({"sequence": 1, "kind": "progress", "data": {"stage": "caching", "secret_length": SECRET.len()}}),
            json!({"sequence": 2, "kind": "result", "data": {"ok": true}}),
        ]
    );

    // The report causes one more claim. Further claims must not produce a second report.
    let claims = harness.fake(|fake| fake.claims);
    harness.nudge().await;
    harness
        .wait_for("a claim after the nudge", |fake| {
            (fake.claims > claims).then_some(())
        })
        .await;
    tokio::time::sleep(Duration::from_millis(500)).await;
    assert_eq!(harness.finished_count("c1"), 1);
    assert!(
        harness.journal("c1").is_none(),
        "a reported command that is no longer listed is forgotten"
    );
    for file in files_under(harness.state_dir()) {
        let content = String::from_utf8_lossy(&std::fs::read(&file).unwrap()).into_owned();
        assert!(
            !content.contains(SECRET),
            "the secret is in {}",
            file.display()
        );
    }
}

#[tokio::test(flavor = "multi_thread")]
async fn refused_commands_are_reported_as_refused() {
    let mut harness = Harness::new(redis_url()).await;
    let mut forged = command("forged", "host", "print('never')", json!({}), None);
    forged["signature"] = BASE64.encode([0u8; 64]).into();
    let needs_environment = command(
        "needs-environment",
        "environment",
        "print('never')",
        json!({}),
        None,
    );
    harness.fake(|fake| fake.commands.extend([forged, needs_environment]));
    harness.start_agent();

    let forged = harness.wait_finished("forged").await;
    assert_eq!(
        (&forged["reason"], &forged["exit_code"]),
        (&json!("refused"), &Value::Null)
    );
    assert!(forged["log_tail"].as_str().unwrap().contains("signature"));
    let needs_environment = harness.wait_finished("needs-environment").await;
    assert_eq!(needs_environment["reason"], "refused");
    assert!(
        needs_environment["log_tail"]
            .as_str()
            .unwrap()
            .contains("the environment is not running")
    );
}

#[tokio::test(flavor = "multi_thread")]
async fn duplicate_delivery_does_not_run_a_command_twice() {
    let mut harness = Harness::new(redis_url()).await;
    let runs = harness.state_dir().join("runs.txt");
    let script = r#"
import json, os, time
with open(json.load(open(os.environ["GAMER_PARAMETERS"]))["file"], "a") as runs:
    runs.write("run\n")
time.sleep(1.5)
"#;
    harness.fake(|fake| {
        fake.keep_listed = true;
        fake.commands
            .push(command("c1", "host", script, json!({"file": runs}), None));
    });
    harness.start_agent();
    // Every nudge makes the backend deliver the claimed command again while it runs.
    for _ in 0..4 {
        tokio::time::sleep(Duration::from_millis(250)).await;
        harness.nudge().await;
    }
    assert_eq!(harness.wait_finished("c1").await["reason"], "exited");

    // The backend still lists the command after the report. It must not run again.
    let claims = harness.fake(|fake| fake.claims);
    harness.nudge().await;
    harness
        .wait_for("claims that list the reported command", |fake| {
            (fake.claims > claims).then_some(())
        })
        .await;
    tokio::time::sleep(Duration::from_secs(1)).await;
    assert_eq!(std::fs::read_to_string(&runs).unwrap(), "run\n");
    assert_eq!(harness.finished_count("c1"), 1);
}

#[tokio::test(flavor = "multi_thread")]
async fn agent_killed_while_a_host_command_runs_follows_it_after_restart() {
    let mut harness = Harness::new(redis_url()).await;
    let script = r#"
import time
print('::progress:: {"step": 1}')
print("before the restart")
time.sleep(3)
print("after the restart")
print('::result:: {"step": 2}')
"#;
    harness.fake(|fake| {
        fake.commands
            .push(command("c1", "host", script, json!({}), None))
    });
    harness.start_agent();
    harness.wait_marker("c1").await;
    harness.kill_agent();
    harness.start_agent();

    let report = harness.wait_finished("c1").await;
    assert_eq!(
        (&report["reason"], &report["exit_code"]),
        (&json!("exited"), &json!(0))
    );
    assert_eq!(
        report["log_tail"],
        "before the restart\nafter the restart\n"
    );
    assert_eq!(harness.marker_sequences("c1"), [1, 2]);
    assert_eq!(harness.finished_count("c1"), 1);
}

#[tokio::test(flavor = "multi_thread")]
async fn agent_killed_after_exit_sends_the_report_after_restart() {
    let mut harness = Harness::new(redis_url()).await;
    let script =
        "import sys\nprint('::result:: {\"done\": true}')\nprint('last words')\nsys.exit(5)\n";
    harness.fake(|fake| {
        fake.fail_finished = true;
        fake.commands
            .push(command("c1", "host", script, json!({}), None));
    });
    harness.start_agent();
    harness
        .wait_for("the exit in the journal", |_| {
            harness
                .journal("c1")
                .filter(|entry| entry["state"] == "exited")
        })
        .await;
    harness.kill_agent();
    assert_eq!(harness.finished_count("c1"), 0);

    harness.fake(|fake| fake.fail_finished = false);
    harness.start_agent();
    let report = harness.wait_finished("c1").await;
    assert_eq!(
        report,
        json!({"reason": "exited", "exit_code": 5, "log_tail": "last words\n"})
    );
    assert_eq!(harness.marker_sequences("c1"), [1]);
}

#[tokio::test(flavor = "multi_thread")]
async fn cancel_kills_the_whole_process_tree() {
    let mut harness = Harness::new(redis_url()).await;
    harness.fake(|fake| {
        fake.commands
            .push(command("c1", "host", LONG_SCRIPT, json!({}), None))
    });
    harness.start_agent();
    let marker = harness.wait_marker("c1").await;
    harness.fake(|fake| fake.cancel.push("c1".to_string()));
    harness.nudge().await;

    let report = harness.wait_finished("c1").await;
    assert_eq!(
        (&report["reason"], &report["exit_code"]),
        (&json!("cancelled"), &Value::Null)
    );
    for process in ["pid", "child"] {
        let pid = marker["data"][process].as_u64().unwrap();
        harness
            .wait_for("the script's processes to end", |_| {
                process_ended(pid).then_some(())
            })
            .await;
    }
    // A process that the script started in its own session, as the boot procedure starts the
    // virtual machine, is outside the script's process group and survives the cancellation.
    let detached = marker["data"]["detached"].as_u64().unwrap();
    assert!(
        !process_ended(detached),
        "the detached process must survive"
    );
    kill_process(detached);
}

#[tokio::test(flavor = "multi_thread")]
async fn a_host_command_that_dies_while_the_agent_is_down_is_lost() {
    let mut harness = Harness::new(redis_url()).await;
    harness.fake(|fake| {
        fake.commands
            .push(command("c1", "host", LONG_SCRIPT, json!({}), None))
    });
    harness.start_agent();
    let detached = harness.wait_marker("c1").await["data"]["detached"]
        .as_u64()
        .unwrap();
    harness.kill_agent();
    // The journal names the process group of the script. Kill it while no agent runs.
    let group = harness.journal("c1").unwrap()["host"]["pid"]
        .as_u64()
        .unwrap();
    assert!(
        Command::new("kill")
            .args(["-KILL", "--", &format!("-{group}")])
            .status()
            .unwrap()
            .success()
    );
    harness
        .wait_for("the supervisor to end", |_| {
            process_ended(group).then_some(())
        })
        .await;
    // Neither the agent's end nor the end of the script's group touches a detached process.
    assert!(
        !process_ended(detached),
        "the detached process must survive"
    );
    kill_process(detached);

    harness.start_agent();
    let report = harness.wait_finished("c1").await;
    assert_eq!(
        (&report["reason"], &report["exit_code"]),
        (&json!("lost"), &Value::Null)
    );
}

/// Run against a disposable Linux instance started by the built boot procedure. Never use a desktop.
#[tokio::test(flavor = "multi_thread")]
#[ignore]
async fn environment_commands_run_as_real_systemd_units() {
    // No Redis is needed: the claim at start and the claims after reports drive the whole test.
    let mut harness = Harness::new("redis://127.0.0.1:1/").await;
    let path = std::env::var("GAMER_TEST_ENDPOINT").expect("provide a disposable Linux descriptor");
    std::fs::copy(path, harness.state_dir().join("environment.json")).unwrap();
    let state = gamer_arcade_agent::state::StateDir {
        root: harness.state_dir().to_owned(),
    };
    let descriptor = state.load_environment().expect("inactive endpoint");
    assert!(descriptor.linux_instance.is_some());
    assert_ne!(
        descriptor.boot_id,
        std::fs::read_to_string("/proc/sys/kernel/random/boot_id")
            .unwrap()
            .trim()
    );
    let remote = gamer_arcade_agent::environment::real_exec(&descriptor, &state).unwrap();
    let systemctl = async |arguments: &[&str]| {
        let argv: Vec<String> = ["systemctl", "--user"]
            .into_iter()
            .chain(arguments.iter().copied())
            .map(String::from)
            .collect();
        remote
            .run(&argv, None)
            .await
            .unwrap()
            .stdout
            .trim()
            .to_string()
    };
    // The ids are unique per run, so units of an earlier failed run cannot be in the way.
    let run = std::process::id();
    let (quick, cancelled, lost) = (
        format!("quick-{run}"),
        format!("cancelled-{run}"),
        format!("lost-{run}"),
    );
    let quick_script = r#"
import json, os, stat, sys
secrets_file = os.environ["GAMER_SECRETS"]
secrets = json.load(open(secrets_file))
parameters = json.load(open(os.environ["GAMER_PARAMETERS"]))
print("::progress:: " + json.dumps({"stage": parameters["stage"], "secret_length": len(secrets["webdav_token"]),
    "secrets_mode": oct(stat.S_IMODE(os.stat(secrets_file).st_mode))}))
print("ids", os.environ["GAMER_COMMAND_ID"], os.environ["GAMER_ARCADE_ID"], os.environ["GAMER_SESSION_ID"], os.environ["GAMER_STATE_DIR"])
print("on stderr", file=sys.stderr)
print('::result:: {"ok": true}')
sys.exit(4)
"#;
    let long_script = "import time\nprint('::progress:: {\"started\": true}')\ntime.sleep(5)\nprint('::progress:: {\"resumed\": true}')\ntime.sleep(300)\n";
    let secrets = json!({"webdav_token": SECRET});
    harness.fake(|fake| {
        fake.commands.push(command(
            &quick,
            "environment",
            quick_script,
            json!({"stage": "mounting"}),
            Some(secrets),
        ));
        fake.commands.push(command(
            &cancelled,
            "environment",
            long_script,
            json!({}),
            None,
        ));
        fake.commands
            .push(command(&lost, "environment", long_script, json!({}), None));
        // The claim that follows the first report carries the cancellation.
        fake.cancel_when_finished
            .insert(quick.clone(), cancelled.clone());
    });
    harness.start_agent();

    let report = harness.wait_finished(&quick).await;
    assert_eq!(
        (&report["reason"], &report["exit_code"]),
        (&json!("exited"), &json!(4)),
        "{report}"
    );
    let log_tail = report["log_tail"].as_str().unwrap();
    assert!(
        log_tail.contains(&format!("ids {quick} a1 s1 /var/lib/gamer"))
            && log_tail.contains("on stderr"),
        "{log_tail}"
    );
    let markers = harness.fake(|fake| fake.markers[&quick].clone());
    assert_eq!(
        markers,
        [
            json!({"sequence": 1, "kind": "progress", "data": {"stage": "mounting", "secret_length": SECRET.len(), "secrets_mode": "0o600"}}),
            json!({"sequence": 2, "kind": "result", "data": {"ok": true}}),
        ]
    );

    let report = harness.wait_finished(&cancelled).await;
    assert_eq!(report["reason"], "cancelled", "{report}");

    // The agent removes a unit after it has reported it.
    for command_id in [&quick, &cancelled] {
        let unit = format!("gamer-{command_id}.service");
        tokio::time::timeout(Duration::from_secs(30), async {
            while systemctl(&["show", &unit, "--property=LoadState", "--value"]).await
                != "not-found"
            {
                tokio::time::sleep(Duration::from_millis(200)).await;
            }
        })
        .await
        .unwrap();
    }
    harness.wait_marker(&lost).await;
    harness.kill_agent();
    let unit = format!("gamer-{lost}.service");
    assert_eq!(
        systemctl(&["show", &unit, "--property=Slice", "--value"]).await,
        "gamer-s1.slice"
    );
    harness.start_agent();
    harness
        .wait_for("the marker after restart", |fake| {
            fake.markers[&lost]
                .iter()
                .any(|marker| marker["data"]["resumed"] == true)
                .then_some(())
        })
        .await;
    // A running observer can legitimately see the exit status during stop. Remove the unit while disconnected.
    harness.kill_agent();
    systemctl(&["stop", &unit]).await;
    systemctl(&["reset-failed", &unit]).await;
    assert_eq!(
        systemctl(&["show", &unit, "--property=LoadState", "--value"]).await,
        "not-found"
    );
    harness.start_agent();
    let report = harness.wait_finished(&lost).await;
    assert_eq!(report["reason"], "lost", "{report}");
    for file in files_under(harness.state_dir()) {
        let content = String::from_utf8_lossy(&std::fs::read(&file).unwrap()).into_owned();
        assert!(
            !content.contains(SECRET),
            "the secret is in {}",
            file.display()
        );
    }
}
