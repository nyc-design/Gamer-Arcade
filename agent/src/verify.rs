//! Decides whether a command from the backend may run, by the contract's refusal rules.

use std::collections::HashMap;
use std::fmt;

use base64::Engine;
use base64::engine::general_purpose::STANDARD as BASE64;
use ed25519_dalek::{Signature, VerifyingKey};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};

/// Public keys compiled into the agent, `key_id` to base64 Ed25519 public key. Empty for now.
pub const COMPILED_KEYS: &[(&str, &str)] = &[];

/// A command as the claim endpoint sends it. It has no `Debug`, so `secrets` cannot be logged by accident.
#[derive(Deserialize, Clone)]
pub struct Command {
    pub envelope: String,
    pub signature: String,
    pub key_id: String,
    pub script: String,
    #[serde(default)]
    pub secrets: Option<serde_json::Value>,
}

#[derive(Serialize, Deserialize, Clone, Copy, Debug, PartialEq)]
#[serde(rename_all = "lowercase")]
pub enum RunsOn {
    Host,
    Environment,
}

/// The signed part of a command.
#[derive(Deserialize, Clone, Debug)]
pub struct Envelope {
    pub command_id: String,
    pub arcade_id: String,
    pub session_id: Option<String>,
    pub kind: String,
    pub runs_on: RunsOn,
    pub procedure: String,
    pub script_sha256: String,
    pub parameters: serde_json::Map<String, serde_json::Value>,
    pub expires_at: u64,
}

#[derive(Debug, PartialEq)]
pub enum Refusal {
    UnknownKey,
    BadSignature,
    MalformedEnvelope,
    WrongArcade,
    ScriptHashMismatch,
    BadId,
    Expired,
}

impl fmt::Display for Refusal {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(match self {
            Refusal::UnknownKey => "refused: the key_id is unknown",
            Refusal::BadSignature => "refused: the signature does not match the envelope",
            Refusal::MalformedEnvelope => "refused: the envelope is not a valid version 1 envelope",
            Refusal::WrongArcade => "refused: the command is for another arcade",
            Refusal::ScriptHashMismatch => "refused: the script does not hash to script_sha256",
            Refusal::BadId => "refused: command_id or session_id breaks the character rule",
            Refusal::Expired => "refused: expires_at has passed",
        })
    }
}

/// True for 1 to 64 characters out of letters, digits, `-` and `_`.
pub fn valid_id(id: &str) -> bool {
    (1..=64).contains(&id.len())
        && id
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || byte == b'-' || byte == b'_')
}

/// Decodes `key_id` to base64 public key pairs. Entries that do not decode are skipped.
pub fn decode_keys<'a>(
    pairs: impl IntoIterator<Item = (&'a str, &'a str)>,
) -> HashMap<String, VerifyingKey> {
    let mut keys = HashMap::new();
    for (key_id, encoded) in pairs {
        let decoded = BASE64
            .decode(encoded)
            .ok()
            .and_then(|bytes| <[u8; 32]>::try_from(bytes).ok())
            .and_then(|bytes| VerifyingKey::from_bytes(&bytes).ok());
        match decoded {
            Some(key) => {
                keys.insert(key_id.to_string(), key);
            }
            None => tracing::warn!(key_id, "ignoring a public key that does not decode"),
        }
    }
    keys
}

/// Returns the envelope when the command may start, otherwise the first refusal rule it breaks.
/// `keys` are the trusted public keys by `key_id`. `own_arcade_id` is the agent's arcade.
/// `now` is the current time in Unix seconds and is compared with `expires_at`.
pub fn verify(
    command: &Command,
    keys: &HashMap<String, VerifyingKey>,
    own_arcade_id: &str,
    now: u64,
) -> Result<Envelope, Refusal> {
    let key = keys.get(&command.key_id).ok_or(Refusal::UnknownKey)?;
    let signature = BASE64
        .decode(&command.signature)
        .ok()
        .and_then(|bytes| Signature::from_slice(&bytes).ok())
        .ok_or(Refusal::BadSignature)?;
    // The signature covers the envelope text exactly as sent, so it is checked before parsing.
    key.verify_strict(command.envelope.as_bytes(), &signature)
        .map_err(|_| Refusal::BadSignature)?;
    let envelope: Envelope =
        serde_json::from_str(&command.envelope).map_err(|_| Refusal::MalformedEnvelope)?;
    if envelope.arcade_id != own_arcade_id {
        return Err(Refusal::WrongArcade);
    }
    let script_hash = hex::encode(Sha256::digest(command.script.as_bytes()));
    if !script_hash.eq_ignore_ascii_case(&envelope.script_sha256) {
        return Err(Refusal::ScriptHashMismatch);
    }
    if !valid_id(&envelope.command_id) || !envelope.session_id.as_deref().is_none_or(valid_id) {
        return Err(Refusal::BadId);
    }
    if now > envelope.expires_at {
        return Err(Refusal::Expired);
    }
    Ok(envelope)
}

#[cfg(test)]
mod tests {
    use super::*;
    use ed25519_dalek::{Signer, SigningKey};

    const NOW: u64 = 1_000;

    fn signing_key() -> SigningKey {
        SigningKey::from_bytes(&[7; 32])
    }

    fn keys() -> HashMap<String, VerifyingKey> {
        HashMap::from([("test-1".to_string(), signing_key().verifying_key())])
    }

    /// Builds a signed command. `change` edits the envelope before it is signed.
    fn command(change: impl FnOnce(&mut serde_json::Value)) -> Command {
        let script = "print('hello')\n";
        let mut envelope = serde_json::json!({
            "command_id": "c1", "arcade_id": "a1", "session_id": null, "kind": "action",
            "runs_on": "host", "procedure": "noop@1",
            "script_sha256": hex::encode(Sha256::digest(script.as_bytes())),
            "parameters": {}, "issued_at": 900, "expires_at": NOW,
        });
        change(&mut envelope);
        let envelope = envelope.to_string();
        Command {
            signature: BASE64.encode(signing_key().sign(envelope.as_bytes()).to_bytes()),
            envelope,
            key_id: "test-1".to_string(),
            script: script.to_string(),
            secrets: None,
        }
    }

    fn refusal(command: &Command) -> Refusal {
        verify(command, &keys(), "a1", NOW).unwrap_err()
    }

    #[test]
    fn accepts_a_valid_command_until_expires_at() {
        let envelope = verify(&command(|_| {}), &keys(), "a1", NOW).unwrap();
        assert_eq!(envelope.command_id, "c1");
        assert_eq!(envelope.runs_on, RunsOn::Host);
    }

    #[test]
    fn refuses_unknown_key() {
        let mut command = command(|_| {});
        command.key_id = "other".to_string();
        assert_eq!(refusal(&command), Refusal::UnknownKey);
    }

    #[test]
    fn refuses_bad_signature() {
        let mut changed = command(|_| {});
        changed.envelope = changed.envelope.replace("noop@1", "noop@2");
        assert_eq!(refusal(&changed), Refusal::BadSignature);
        let mut garbage = command(|_| {});
        garbage.signature = "not base64".to_string();
        assert_eq!(refusal(&garbage), Refusal::BadSignature);
    }

    #[test]
    fn refuses_another_arcade() {
        let command = command(|envelope| envelope["arcade_id"] = "a2".into());
        assert_eq!(refusal(&command), Refusal::WrongArcade);
    }

    #[test]
    fn refuses_script_hash_mismatch() {
        let mut command = command(|_| {});
        command.script.push_str("print('more')\n");
        assert_eq!(refusal(&command), Refusal::ScriptHashMismatch);
    }

    #[test]
    fn refuses_ids_that_break_the_character_rule() {
        for bad in ["", "a/b", "a.b", "a b", &"x".repeat(65)] {
            let with_command_id = command(|envelope| envelope["command_id"] = bad.into());
            assert_eq!(
                refusal(&with_command_id),
                Refusal::BadId,
                "command_id {bad:?}"
            );
            let with_session_id = command(|envelope| envelope["session_id"] = bad.into());
            assert_eq!(
                refusal(&with_session_id),
                Refusal::BadId,
                "session_id {bad:?}"
            );
        }
        let good = command(|envelope| envelope["session_id"] = "s-1_A".into());
        assert!(verify(&good, &keys(), "a1", NOW).is_ok());
    }

    #[test]
    fn refuses_expired() {
        let expired = verify(&command(|_| {}), &keys(), "a1", NOW + 1);
        assert_eq!(expired.unwrap_err(), Refusal::Expired);
    }

    #[test]
    fn refuses_malformed_envelope() {
        let command = command(|envelope| envelope["runs_on"] = "moon".into());
        assert_eq!(refusal(&command), Refusal::MalformedEnvelope);
    }
}
