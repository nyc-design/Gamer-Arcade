# Arcade Agent

`gamer-arcade-agent` runs on an arcade. It claims signed commands from the Gamer backend, runs each command's script, and reports marker lines and the result. [`contract/README.md`](../contract/README.md) is the specification. The agent knows commands, signatures, two ways of running a script and marker lines, and nothing about what a script does.

## Use

```
gamer-arcade-agent [--state-dir <folder>] enroll --backend <url> --code <code> [--name <name>]
gamer-arcade-agent [--state-dir <folder>] run
gamer-arcade-agent [--state-dir <folder>] tray
```

`run` is the headless form for a server. `tray` exists in a build with the cargo feature `tray`, and such a build runs `tray` when no subcommand is given.

## Tray

`tray` runs the same loop as `run` in the background and shows a tray icon. The menu has a status line (Not enrolled, Offline, Online, Running a session, or Error with the reason), "Enroll with a code…", "Open logs" and "Quit". Quit leaves running scripts running, as stopping `run` does.

"Enroll with a code…" asks for the code and the backend address in a small window: `osascript` on macOS, a PowerShell input box on Windows, `zenity` or `kdialog` on Linux. The address field starts with the value that the environment variable `GAMER_BACKEND_URL` had when the agent was compiled. Enrolling an arcade that is already enrolled restarts the agent.

The tray writes its log to `agent.log` in the state folder, and renames a log above 5 MB to `agent.log.old` at the next start. It registers itself to start at login the first time it runs from a new place; [`hosts/README.md`](../hosts/README.md) says how on each OS. The file `tray.lock` keeps a second tray from running on the same state folder.

On Linux the feature needs GTK 3 and the Ayatana AppIndicator library: `sudo apt install libgtk-3-dev libayatana-appindicator3-dev` to build. On Windows a build with the feature has no console window, so its `enroll` and `run` print nothing; use the build without the feature in a terminal.

The Mac tray icon was seen on an earlier build. Verify the [current agent](../docs/arcade-status.md), menus, dialogs and start at login on each desktop before claiming support.

## Packages

`packaging/package.sh <platform>` builds the installers from a release build with `--features tray` into `dist/`. The workflow `.github/workflows/agent.yml` runs it for a tag `agent-v<version>` and uploads the results to the release beside the plain binaries. A manual run of the workflow keeps them as artifacts instead.

| Platform | Package |
|---|---|
| macOS arm64 | `.dmg` with `Gamer Arcade.app`, signed ad hoc and not notarised. |
| Windows x86-64 | `-setup.exe`, an NSIS installer for the current user (`packaging/installer.nsi`). |
| Linux x86-64 and arm64 | `.deb` (Ubuntu 24.04 or newer) and `.AppImage`. The AppImage carries the AppIndicator libraries and expects GTK 3 on the host. |

Each package puts a pinned `uv` beside the agent; `package.sh` checks the download against the `.sha256` file of the uv release. The agent uses a `uv` beside its own executable before the one on `PATH`, unless `config.json` names one. The plain binaries for Linux and Windows are built without the `tray` feature; the plain macOS binary has it.

Known limits: the Windows installer cannot replace the agent while the agent or one of its scripts runs. Whether a script outlives Quit of the AppImage is untested, because the script's supervisor is a program inside the AppImage's mount.

The state folder defaults to `~/.local/state/gamer-arcade-agent` on Linux, `~/Library/Application Support/gamer-arcade-agent` on a Mac and `%LOCALAPPDATA%\gamer-arcade-agent` on Windows. It holds:

| Path | Content |
|---|---|
| `enrollment.json` | The enrollment response and the backend URL, readable only by the owner. |
| `config.json` | Optional. `{"uv": "<program>", "test_keys": {"<key_id>": "<base64 Ed25519 public key>"}}`. |
| `agent.log`, `tray.lock`, `autostart-registered` | Written by `tray`: the log, the lock against a second tray, and the program path registered to start at login. |
| `environment.json` | Boot writes a [session map or legacy descriptor](../contract/README.md#running-in-the-environment). The agent reads `slot`, `stream_port`, `systemd` (`system` or `user`, default `system`) and `state_dir` (default `/var/lib/gamer`). |
| `commands/<command_id>.json` | The journal, one file per command. |
| `work/<command_id>/` | A host command's script, parameters, secrets, output log and exit code. |

On upgrade, `run`, `tray` and `enroll` move `enrolment.json` to `enrollment.json` without requesting another code. If both names exist, the agent uses `enrollment.json` and leaves the old file alone. Migration requires a filesystem that supports hard links. If the old file is invalid or the link fails, the agent stops before contacting the backend and preserves the old file. To roll back, stop the agent and restore the current credential under the old filename before starting the older binary.

`test_keys` is read only when the cargo feature `test-keys` is on, which is the default for now because no key is compiled in. Build a release with `--no-default-features`.

A host script runs under a supervisor process, which is the agent binary itself with the hidden subcommand `supervise`. The supervisor records the script's exit code in a file, so an agent that restarts while the script runs still learns the exit code. When systemd runs the agent, set `KillMode=process` in the agent's unit, or stopping the agent also kills the running scripts.

## Tests

```
cargo fmt --check && cargo clippy --all-targets -- -D warnings && cargo test
cargo clippy --all-targets --features tray -- -D warnings && cargo test --features tray --lib
```

The tests in `tests/agent.rs` start the real binary against a fake backend and a real Redis. They need `python3`, and either Docker or `GAMER_TEST_REDIS_URL`. They start the container `gamer-arcade-agent-test-redis` once and leave it running; `docker rm -f gamer-arcade-agent-test-redis` removes it.

Linux uses the same SSH runner as the VMs. The [administrator-installed service](../docs/runtime-architecture.md#linux-endpoint) owns the isolated instance. The agent must not run as root or execute environment commands on the host. Its `linux-key` is separate from the VM key. Legacy `local` descriptors no longer start commands.

The ignored `environment_commands_run_as_real_systemd_units` test needs a disposable, active Linux endpoint. Use the descriptor from the built boot procedure. The test runs signed commands against the isolated user manager, restarts the agent, cancels a unit and removes another one to test loss reporting.

```
GAMER_ARCADE_AGENT_BIN=<agent> GAMER_TEST_ENDPOINT=<environment.json> <test binary> --ignored environment
```
