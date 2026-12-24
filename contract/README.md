# Arcade contract, version 1

This folder says what the Arcade Agent and the Gamer backend exchange. The backend (`nyc-design/Gamer`, Arcade API) is the authority once it implements this version. Until then this document is the proposal, and the mock in `testing/mock_backend/` is its reference behaviour.

Version 1 differs from the stubs in Gamer pull request 23 in three ways, all agreed with the user on 2026-12-14:

- A command carries a fixed procedure script and its values as separate JSON. The values are no longer written into the script text.
- The signature covers one JSON text, the envelope, exactly as the server sent it.
- An arcade enrolls with a one-time code and then calls with its own credential.

## Enrollment

```
POST /api/arcades/enroll
{"code": "K7M2-9QXD", "name": "Living room PC", "os": "windows", "arch": "x86_64", "agent_version": "0.1.0"}

200 {"arcade_id": "a1", "credential": "<opaque>", "redis_url": "rediss://…", "redis_channel": "arcade:a1"}
403 when the code is unknown, used or expired
422 when a required field is missing or has the wrong type, or the host platform is unsupported
```

All five request fields are strings. `os` is `linux`, `macos` or `windows`. `arch` is `x86_64` or `arm64` and describes the host, not the guest. Validate the request before consuming the code. A rejected request with status `422` leaves the code usable. The agent sends the code only to `/api/arcades/enroll`.

The agent stores the answer in its state folder, readable only by its own user. Every later call sends `Authorization: Bearer <credential>`. An answer of `401` means the user revoked the arcade: the agent stops asking and logs that the arcade must be enrolled again.

## Asking for work

```
POST /api/arcades/{arcade_id}/commands/claim
{"agent_version": "0.1.0"}

200 {"commands": [Command, …], "cancel_command_ids": ["c7", …]}
```

The answer lists every command the arcade holds as claimed, not only the new ones. The agent starts the commands it has not seen, keeps following the ones it is running, and reports as `lost` the ones it has no trace of having finished.

The agent calls this endpoint at four moments and never on a timer: when it starts, each time its Redis subscription is established, when a message arrives on its Redis channel, and after it has reported a command as finished.

The agent subscribes with `SUBSCRIBE` to exactly `redis_channel`. The content of a message is ignored.

### Command

```json
{
  "envelope": "{\"command_id\":\"c1\",\"arcade_id\":\"a1\", … }",
  "signature": "<base64 Ed25519 signature of the UTF-8 bytes of envelope>",
  "key_id": "test-1",
  "script": "<the whole Python file>",
  "secrets": {"webdav_token": "…"}
}
```

`envelope` is a string holding JSON. The agent verifies the signature over the string's bytes before it parses them, so no rule about JSON key order or spacing is needed. The envelope holds:

| Field | Meaning |
|---|---|
| `command_id` | Letters, digits, `-` and `_` only, at most 64 characters, because it becomes a systemd unit name. |
| `arcade_id` | Must equal the agent's own arcade. |
| `session_id` | The session the command belongs to, or `null`. Same character rule as `command_id`. |
| `kind` | `boot`, `network`, `mount`, `cache`, `configure`, `stream`, `launch`, `apply`, `action`, `stop`, `flush`, `unmount` or `shutdown`. The agent only logs it. |
| `runs_on` | `host` or `environment`. |
| `procedure` | Name and version of the script, such as `mount@1`. The agent only logs it. |
| `script_sha256` | Hex SHA-256 of the UTF-8 bytes of `script`. |
| `parameters` | A JSON object for the script. |
| `issued_at`, `expires_at` | Unix seconds. The agent may start the script until `expires_at`. A script that is already running is not affected. |

The agent refuses a command when the key is unknown, the signature fails, `arcade_id` is another arcade, the script does not hash to `script_sha256`, an ID breaks the character rule, or `expires_at` has passed. It reports a refused command as finished with reason `refused`.

`secrets` is outside the envelope and unsigned. The agent never writes it to its journal or a log. A command that the agent already started is not started again, so the agent needs `secrets` only once.

The agent's public keys are compiled in, by `key_id`. A build for testing also reads extra keys from its configuration.

## What a script gets

The agent runs `uv run --script <script file>`. It passes these environment variables:

| Variable | Value |
|---|---|
| `GAMER_COMMAND_ID`, `GAMER_SESSION_ID`, `GAMER_ARCADE_ID` | From the envelope. `GAMER_SESSION_ID` is absent when the command has no session. |
| `GAMER_PARAMETERS` | Path of a file holding the envelope's `parameters` as JSON. |
| `GAMER_SECRETS` | Path of a file holding `secrets` as JSON, readable only by the script's user. Absent when there are none. |
| `GAMER_STATE_DIR` | A folder that outlives the environment's shutdown. On the host it is the agent's state folder; in the environment it is the data disk. |

A session's mount path, rclone address and work folder are not passed by the agent. Every procedure derives them from `GAMER_SESSION_ID` and `GAMER_STATE_DIR` with the same helper (`procedures/lib`), so the agent knows nothing about sessions.

A script reports through marker lines on standard output, `::<kind>:: <json object>`. The kinds are `progress` and `result`. Every other line is log output.

## Reporting

```
POST /api/arcades/{arcade_id}/commands/{command_id}/markers
{"markers": [{"sequence": 1, "kind": "progress", "data": {"stage": "caching", "percent": 40}}, …]}
204

POST /api/arcades/{arcade_id}/commands/{command_id}/finished
{"reason": "exited", "exit_code": 0, "log_tail": "…"}
204
```

`sequence` counts a command's markers from 1 in the order the script printed them. The agent may send a marker again after a restart, and the server ignores a `sequence` it already has.

`reason` is `exited`, `cancelled`, `lost` or `refused`. `exit_code` is set only for `exited`. `log_tail` is at most the last 4,000 characters of the script's output.

Both endpoints answer `404` for a command the arcade does not hold as claimed. The agent treats `404` as "already handled" and forgets the command. On any other failure the agent keeps the report on disk and sends it again at its next claim call.

## Running in the environment

For independent sessions, sign `boot`, every environment command and `shutdown` with the same case-sensitive `session_id`. Devices joining a game use that game's ID. After the last device leaves, stop the game, flush writes, unmount and shut down just that session. Do not wait for the entire arcade to become idle.

The host stores `environment.json` locally. For example, `{"sessions":{"game-a":{…},"game-b":{…}}}` maps each ID to a descriptor with a unique integer `slot`. Boot reserves the slot before publishing the SSH endpoint. The agent refuses missing, pending and ambiguous destinations. Shutdown removes only the named entry. After an unexpected exit, boot the same session to recover its disk before releasing the slot.

If boot is cancelled after SSH pinning but before publication, retry `boot` with the same session ID to finish admission or use `shutdown` to end the unused guest. Both operations verify the pinned guest identity. A live reservation without an SSH pin stays blocked because a process ID alone cannot establish identity.

VM commands receive `GAMER_VM_SLOT` and `GAMER_STREAM_PORT`. Pair a non-null `stream_address` from boot with `stream_port` (also `port` in the stream result). On [Windows](../docs/networking.md#windows-stream-access), `null` means there is no LAN endpoint. Only a client running on the arcade itself can use `127.0.0.1` and the forwarded port in that case. A caller requesting `local_stream_only: true` receives the loopback address explicitly. For a direct tailnet connection use that guest's own address and the stream result's `guest_port` instead. Linux currently admits only one session.

An unscoped boot keeps the legacy single descriptor below. It supports existing session commands but cannot coexist with the registry. An unscoped shutdown cannot stop a registered session.

```json
{"boot_id": "…", "transport": "ssh", "host": "127.0.0.1", "port": 2224, "user": "gamer",
 "identity_file": "…", "host_key": "ssh-ed25519 AAAA…", "image_version": "…"}
```

`transport` is `ssh` on all hosts. `boot_id` is the isolated environment's `/proc/sys/kernel/random/boot_id`, never the Linux host boot ID. A legacy `local` descriptor is not a running environment.

For a VM boot with a [release manifest](../docs/release-manifest.md), the descriptor records `manifest_sha256`. A request selecting a different manifest cannot reuse the running VM. A failed update does not authorize a downgrade. To roll back, the backend must send another signed boot command selecting the previous release.

On Windows, `boot` also records `first_draw_verified: true` after the [hardware graphics check](../docs/release-manifest.md#windows-first-draw-check). The agent does not interpret this field. A running Windows VM without the field must be shut down before the new boot procedure can report it ready.

A Linux descriptor also carries `linux_instance`, the system service invocation ID, and `systemd: "user"`. The agent compares the descriptor with `/run/gamer-linux-<uid>/endpoint.json` on each load. Only `identity_file` comes from the agent state folder. The service publishes a separate `hosts-<linux_instance>` pin before boot connects. A stopped or replaced instance invalidates the descriptor and cannot share a cached connection.

For a command with `runs_on` = `environment` the agent uses four operations through SSH:

1. Start the transient unit `gamer-<command_id>.service`, in slice `gamer-<session_id>.slice` when the command has a session. Starting a name that exists is refused, and the agent treats that as "already started".
2. Follow the unit's journal from a saved cursor.
3. Stop the unit, which is how a command is cancelled. The unit is started with a stop timeout of 10 seconds: a process of the command that does not end when asked is killed after that time, so a cancelled command never outlives its cancellation by more.
4. Read the unit's result and exit status. The unit is kept after its script exits (`RemainAfterExit`-style collection is off) until the agent has reported it, and the agent then removes it.

When the connection drops, the script keeps running and the agent reconnects. When `boot_id` differs from the one the agent recorded at start, or the unit is gone without a result, the agent reports the command as `lost`.

A command with `runs_on` = `environment` that arrives while `environment.json` is absent is reported as finished with reason `refused` and a log tail that says the environment is not running.
