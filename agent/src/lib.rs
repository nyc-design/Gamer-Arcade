//! The Arcade Agent: claims signed commands from the Gamer backend and runs their scripts.
//! `contract/README.md` in this repository is the specification.

pub mod agent;
pub mod backend;
pub mod environment;
pub mod host;
pub mod journal;
pub mod state;
#[cfg(feature = "tray")]
pub mod tray;
pub mod verify;
