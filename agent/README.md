# Arcade Agent

`gamer-arcade-agent` runs on an arcade. It claims signed commands from the Gamer backend, runs each command's script, and reports marker lines and the result. [`contract/README.md`](../contract/README.md) is the specification. The agent knows commands, signatures, two ways of running a script and marker lines, and nothing about what a script does.

## Use

```
gamer-arcade-agent [--state-dir <folder>] enrol --backend <url> --code <code> [--name <name>]
gamer-arcade-agent [--state-dir <folder>] run
```

The state folder defaults to `~/.local/state/gamer-arcade-agent` on Linux, `~/Library/Application Support/gamer-arcade-agent` on a Mac and `%LOCALAPPDATA%\gamer-arcade-agent` on Windows. It holds:

| Path | Content |
|---|---|
| `enrolment.json` | The enrol answer and the backend URL, readable only by the owner. |
| `config.json` | Optional. `{"uv": "<program>", "test_keys": {"<key_id>": "<base64 Ed25519 public key>"}}`. |
| `environment.json` | Written by the boot procedure. Besides the contract's fields the agent reads `systemd` (`system` or `user`, default `system`) and `state_dir` (default `/var/lib/gamer`). |
| `commands/<command_id>.json` | The journal, one file per command. |
| `work/<command_id>/` | A host command's script, parameters, secrets, output log and exit code. |

`test_keys` is read only when the cargo feature `test-keys` is on, which is the default for now because no key is compiled in. Build a release with `--no-default-features`.

A host script runs under a supervisor process, which is the agent binary itself with the hidden subcommand `supervise`. The supervisor records the script's exit code in a file, so an agent that restarts while the script runs still learns the exit code. When systemd runs the agent, set `KillMode=process` in the agent's unit, or stopping the agent also kills the running scripts.

## Tests

```
cargo fmt --check && cargo clippy --all-targets -- -D warnings && cargo test
```

The tests in `tests/agent.rs` start the real binary against a fake backend and a real Redis. They need `python3`, and either Docker or `GAMER_TEST_REDIS_URL`. They start the container `gamer-arcade-agent-test-redis` once and leave it running; `docker rm -f gamer-arcade-agent-test-redis` removes it.

One test is ignored by default, because it needs a machine that systemd booted: `environment_commands_run_as_real_systemd_units`. It runs the environment runner with `transport = local` against real units. Copy the test binary and the agent into such a machine, with a program `uv` on the units' `PATH`, and run:

```
GAMER_ARCADE_AGENT_BIN=<agent> [GAMER_TEST_SYSTEMD_SCOPE=user] <test binary> --ignored environment
```
