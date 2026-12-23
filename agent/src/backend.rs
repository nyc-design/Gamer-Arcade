//! HTTP calls to the Gamer backend's Arcade API.

use std::time::Duration;

use anyhow::{Context as _, bail};
use reqwest::{StatusCode, Url};
use serde::{Deserialize, Serialize};

use crate::state::Enrollment;
use crate::verify::Command;

pub const AGENT_VERSION: &str = env!("CARGO_PKG_VERSION");

/// One marker line of a script, numbered from 1 in the order the script printed them.
#[derive(Serialize, Deserialize, Clone, Debug, PartialEq)]
pub struct Marker {
    pub sequence: u64,
    pub kind: String,
    pub data: serde_json::Value,
}

#[derive(Serialize, Deserialize, Clone, Copy, Debug, PartialEq)]
#[serde(rename_all = "lowercase")]
pub enum Reason {
    Exited,
    Cancelled,
    Lost,
    Refused,
}

/// The body of a finished report.
#[derive(Serialize, Deserialize, Clone, Debug, PartialEq)]
pub struct Finish {
    pub reason: Reason,
    pub exit_code: Option<i32>,
    pub log_tail: String,
}

#[derive(Deserialize)]
pub struct ClaimAnswer {
    #[serde(default)]
    pub commands: Vec<Command>,
    #[serde(default)]
    pub cancel_command_ids: Vec<String>,
}

pub enum ClaimError {
    /// The backend answered 401: the user revoked the arcade.
    Revoked,
    Other(anyhow::Error),
}

/// What became of a markers or finished report.
#[derive(Debug, PartialEq, Clone, Copy)]
pub enum Sent {
    Accepted,
    /// The backend answered 404: it does not hold the command as claimed.
    Forgotten,
    /// Any other failure. The report stays on disk and is sent again later.
    Failed,
}

#[derive(Serialize)]
struct MarkersBody<'a> {
    markers: &'a [Marker],
}

pub struct Backend {
    http: reqwest::Client,
    base: Url,
    arcade_id: String,
    credential: String,
}

fn http_client() -> reqwest::Result<reqwest::Client> {
    reqwest::Client::builder()
        .timeout(Duration::from_secs(20))
        .build()
}

fn endpoint(base: &Url, segments: &[&str]) -> anyhow::Result<Url> {
    let mut url = base.clone();
    url.path_segments_mut()
        .map_err(|()| anyhow::anyhow!("the backend URL cannot hold a path"))?
        .pop_if_empty()
        .extend(segments);
    Ok(url)
}

/// Calls the enroll endpoint with a one-time `code` and returns what the agent must store.
pub async fn enroll(backend: &str, code: &str, name: &str) -> anyhow::Result<Enrollment> {
    #[derive(Deserialize)]
    struct Answer {
        arcade_id: String,
        credential: String,
        redis_url: String,
        redis_channel: String,
    }
    let base = Url::parse(backend).context("the backend URL is not valid")?;
    let arch = match std::env::consts::ARCH {
        "aarch64" => "arm64",
        other => other,
    };
    let body = serde_json::json!({
        "code": code, "name": name, "os": std::env::consts::OS,
        "arch": arch, "agent_version": AGENT_VERSION,
    });
    let response = http_client()?
        .post(endpoint(&base, &["api", "arcades", "enroll"])?)
        .json(&body)
        .send()
        .await?;
    if response.status() == StatusCode::FORBIDDEN {
        bail!("the backend refused the code: it is unknown, used or expired");
    }
    let answer: Answer = response.error_for_status()?.json().await?;
    Ok(Enrollment {
        backend: backend.to_string(),
        arcade_id: answer.arcade_id,
        credential: answer.credential,
        redis_url: answer.redis_url,
        redis_channel: answer.redis_channel,
    })
}

impl Backend {
    pub fn new(enrollment: &Enrollment) -> anyhow::Result<Self> {
        Ok(Self {
            http: http_client()?,
            base: Url::parse(&enrollment.backend).context("the stored backend URL is not valid")?,
            arcade_id: enrollment.arcade_id.clone(),
            credential: enrollment.credential.clone(),
        })
    }

    fn post(&self, tail: &[&str]) -> anyhow::Result<reqwest::RequestBuilder> {
        let mut segments = vec!["api", "arcades", &self.arcade_id, "commands"];
        segments.extend(tail);
        Ok(self
            .http
            .post(endpoint(&self.base, &segments)?)
            .bearer_auth(&self.credential))
    }

    pub async fn claim(&self) -> Result<ClaimAnswer, ClaimError> {
        let request = self.post(&["claim"]).map_err(ClaimError::Other)?;
        let response = request
            .json(&serde_json::json!({"agent_version": AGENT_VERSION}))
            .send()
            .await
            .map_err(|error| ClaimError::Other(error.into()))?;
        if response.status() == StatusCode::UNAUTHORIZED {
            return Err(ClaimError::Revoked);
        }
        let response = response
            .error_for_status()
            .map_err(|error| ClaimError::Other(error.into()))?;
        response
            .json()
            .await
            .map_err(|error| ClaimError::Other(error.into()))
    }

    pub async fn markers(&self, command_id: &str, markers: &[Marker]) -> Sent {
        self.report(&[command_id, "markers"], &MarkersBody { markers })
            .await
    }

    pub async fn finished(&self, command_id: &str, finish: &Finish) -> Sent {
        self.report(&[command_id, "finished"], finish).await
    }

    async fn report(&self, tail: &[&str], body: &impl Serialize) -> Sent {
        let result = match self.post(tail) {
            Ok(request) => request.json(body).send().await.map_err(Into::into),
            Err(error) => Err(error),
        };
        match result {
            Ok(response) if response.status().is_success() => Sent::Accepted,
            Ok(response) if response.status() == StatusCode::NOT_FOUND => Sent::Forgotten,
            Ok(response) => {
                tracing::warn!(status = %response.status(), report = tail.join("/"), "report not accepted");
                Sent::Failed
            }
            Err(error) => {
                tracing::warn!(%error, report = tail.join("/"), "report not sent");
                Sent::Failed
            }
        }
    }
}
