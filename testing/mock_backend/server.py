# /// script
# requires-python = ">=3.12"
# dependencies = ["fastapi>=0.115", "uvicorn>=0.30", "redis>=5", "cryptography>=43"]
# ///
"""Mock of the Gamer backend's Arcade Route, following contract/README.md.

    uv run testing/mock_backend/server.py --redis redis://127.0.0.1:6379 --port 8780

Commands are queued through /admin, signed with the test key in testing/keys/, and released in
dependency order. Test control:

    POST /admin/codes                    {"arcade_id": "a1"} -> {"code": …}   an enrollment code
    POST /admin/commands                 {"arcade_id", "kind", "runs_on", "procedure", "parameters",
                                          "secrets", "session_id", "depends_on": [command ids],
                                          "script": optional text instead of procedures/dist/<procedure>.py,
                                          "expires_in": seconds, "command_id": optional}
    GET  /admin/commands/{command_id}    the command's record: status, markers, finished report
    POST /admin/commands/{command_id}/cancel
    POST /admin/nudge/{arcade_id}
    POST /admin/faults                   {"drop_claim_responses": n, "fail_reports": n, "revoked": [arcade ids]}
    GET  /admin/online/{arcade_id}       whether the arcade's agent is subscribed
"""

import argparse
import base64
import hashlib
import json
import secrets as random_tokens
import time
from pathlib import Path
from typing import Literal

import redis.asyncio as redis_client
import uvicorn
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel

arguments = argparse.ArgumentParser()
arguments.add_argument("--redis", default="redis://127.0.0.1:6379")
arguments.add_argument("--agent-redis", default=None, help="the Redis URL handed to agents, when they reach Redis by another address")
arguments.add_argument("--host", default="127.0.0.1")
arguments.add_argument("--port", type=int, default=8780)
options = arguments.parse_args()

repository = Path(__file__).resolve().parents[2]
key_seed = base64.b64decode((repository / "testing/keys/test-1.seed").read_text().strip())
signing_key = Ed25519PrivateKey.from_private_bytes(key_seed)
redis = redis_client.from_url(options.redis)

application = FastAPI()
codes: dict[str, str] = {}  # enrollment code -> arcade ID
credentials: dict[str, str] = {}  # arcade ID -> credential
commands: dict[str, dict] = {}
faults = {"drop_claim_responses": 0, "fail_reports": 0, "revoked": []}


def channel(arcade_id: str) -> str:
    return f"arcade:{arcade_id}"


async def nudge(arcade_id: str) -> None:
    await redis.publish(channel(arcade_id), "work")


def check_credential(arcade_id: str, request: Request) -> None:
    if arcade_id in faults["revoked"] or request.headers.get("authorization") != f"Bearer {credentials.get(arcade_id)}":
        raise HTTPException(401)


def release_ready(arcade_id: str) -> bool:
    """Moves each queued command of the arcade whose dependencies all succeeded to "released". Returns whether any moved."""
    released = False
    for command in commands.values():
        if command["arcade_id"] == arcade_id and command["status"] == "queued" and all(commands[other]["status"] == "succeeded" for other in command["depends_on"]):
            command["status"] = "released"
            released = True
    return released


def signed(command: dict) -> dict:
    envelope = json.dumps(
        {
            "command_id": command["command_id"], "arcade_id": command["arcade_id"], "session_id": command["session_id"],
            "kind": command["kind"], "runs_on": command["runs_on"], "procedure": command["procedure"],
            "script_sha256": hashlib.sha256(command["script"].encode()).hexdigest(), "parameters": command["parameters"],
            "issued_at": int(time.time()), "expires_at": int(time.time()) + command["expires_in"],
        }
    )
    return {
        "envelope": envelope, "signature": base64.b64encode(signing_key.sign(envelope.encode())).decode(),
        "key_id": "test-1", "script": command["script"], "secrets": command["secrets"],
    }


class EnrollArcadeRequest(BaseModel):
    code: str
    name: str
    os: Literal["windows", "macos", "linux"]
    arch: Literal["x86_64", "arm64"]
    agent_version: str


# The frozen matrix agents use the old path and Rust's architecture name.
class FrozenEnrollRequest(EnrollArcadeRequest):
    arch: Literal["x86_64", "aarch64"]


@application.post("/api/arcades/enrol", include_in_schema=False)
async def enroll_frozen(body: FrozenEnrollRequest):
    return await enroll(body)


@application.post("/api/arcades/enroll")
async def enroll(body: EnrollArcadeRequest):
    arcade_id = codes.pop(body.code, None)
    if arcade_id is None:
        raise HTTPException(403)
    credentials[arcade_id] = random_tokens.token_urlsafe(24)
    return {"arcade_id": arcade_id, "credential": credentials[arcade_id], "redis_url": options.agent_redis or options.redis, "redis_channel": channel(arcade_id)}


@application.post("/api/arcades/{arcade_id}/commands/claim")
async def claim(arcade_id: str, request: Request):
    check_credential(arcade_id, request)
    held = []
    for command in commands.values():
        if command["arcade_id"] != arcade_id:
            continue
        if command["status"] == "released":
            command["status"] = "claimed"
            command["signed"] = signed(command)  # signed once, so a repeated claim returns the same bytes
        if command["status"] == "claimed":
            held.append(command)
    if faults["drop_claim_responses"] > 0:
        faults["drop_claim_responses"] -= 1
        raise HTTPException(503)
    return {"commands": [command["signed"] for command in held], "cancel_command_ids": [command["command_id"] for command in held if command["cancel_requested"]]}


def claimed_command(arcade_id: str, command_id: str, request: Request) -> dict:
    check_credential(arcade_id, request)
    command = commands.get(command_id)
    if command is None or command["arcade_id"] != arcade_id or command["status"] != "claimed":
        raise HTTPException(404)
    if faults["fail_reports"] > 0:
        faults["fail_reports"] -= 1
        raise HTTPException(503)
    return command


@application.post("/api/arcades/{arcade_id}/commands/{command_id}/markers", status_code=204)
async def markers(arcade_id: str, command_id: str, body: dict, request: Request):
    command = claimed_command(arcade_id, command_id, request)
    for marker in body["markers"]:
        if marker["sequence"] > len(command["markers"]):
            command["markers"].append(marker)
    return Response(status_code=204)


@application.post("/api/arcades/{arcade_id}/commands/{command_id}/finished", status_code=204)
async def finished(arcade_id: str, command_id: str, body: dict, request: Request):
    command = claimed_command(arcade_id, command_id, request)
    command["finished"] = body
    has_result = any(marker["kind"] == "result" for marker in command["markers"])
    if body["reason"] == "exited":
        command["status"] = "succeeded" if body.get("exit_code") == 0 and has_result else "failed"
    else:
        command["status"] = body["reason"]
    command["finished_reports"] += 1
    if release_ready(arcade_id):
        await nudge(arcade_id)
    return Response(status_code=204)


@application.post("/admin/codes")
async def admin_code(body: dict):
    code = random_tokens.token_hex(4).upper()
    codes[code] = body["arcade_id"]
    return {"code": code}


@application.post("/admin/commands")
async def admin_command(body: dict):
    command_id = body.get("command_id") or "c-" + random_tokens.token_hex(6)
    procedure = body.get("procedure", "test@1")
    script = body.get("script") or (repository / "procedures/dist" / f"{procedure.split('@')[0]}.py").read_text()
    commands[command_id] = {
        "command_id": command_id, "arcade_id": body["arcade_id"], "session_id": body.get("session_id"), "kind": body.get("kind", "action"),
        "runs_on": body.get("runs_on", "environment"), "procedure": procedure, "script": script, "parameters": body.get("parameters", {}),
        "secrets": body.get("secrets", {}), "depends_on": body.get("depends_on", []), "expires_in": body.get("expires_in", 300),
        "status": "queued", "markers": [], "finished": None, "finished_reports": 0, "cancel_requested": False,
    }
    if release_ready(body["arcade_id"]):
        await nudge(body["arcade_id"])
    return {"command_id": command_id}


@application.get("/admin/commands/{command_id}")
async def admin_read(command_id: str):
    return {key: value for key, value in commands[command_id].items() if key not in ("script", "signed", "secrets")}


@application.post("/admin/commands/{command_id}/cancel")
async def admin_cancel(command_id: str):
    commands[command_id]["cancel_requested"] = True
    await nudge(commands[command_id]["arcade_id"])
    return {}


@application.post("/admin/nudge/{arcade_id}")
async def admin_nudge(arcade_id: str):
    await nudge(arcade_id)
    return {}


@application.post("/admin/faults")
async def admin_faults(body: dict):
    faults.update(body)
    return faults


@application.get("/admin/online/{arcade_id}")
async def admin_online(arcade_id: str):
    counts = await redis.pubsub_numsub(channel(arcade_id))
    return {"online": counts[0][1] > 0}


if __name__ == "__main__":
    uvicorn.run(application, host=options.host, port=options.port, log_level="warning")
