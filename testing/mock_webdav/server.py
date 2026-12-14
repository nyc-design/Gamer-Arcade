# /// script
# requires-python = ">=3.12"
# dependencies = ["starlette>=0.40", "uvicorn>=0.30"]
# ///
"""Mock of the session WebDAV, for tests of the mount, flush and unmount procedures.

Serves the folder given as --root as one session's tree, with the write rules of
docs/runtime-architecture.md: a read-only file is answered with a redirect to /storage/, writes
are accepted only under the --synced prefixes, and every other write is refused with 403.

    uv run testing/mock_webdav/server.py --root /tmp/tree --synced /users/dolphin/GC --synced /outputs

Test control, all under /admin:
    GET  /admin/log            every request so far, as JSON; DELETE clears it
    POST /admin/faults         {"offline": bool, "fail_puts": int, "put_delay_seconds": float}
"""

import argparse
import asyncio
import email.utils
import json
import shutil
from pathlib import Path
from urllib.parse import quote, unquote
from xml.sax.saxutils import escape

import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, RedirectResponse, Response
from starlette.routing import Route

arguments = argparse.ArgumentParser()
arguments.add_argument("--root", required=True, type=Path)
arguments.add_argument("--synced", action="append", default=[])
arguments.add_argument("--token", default="test-token")
arguments.add_argument("--host", default="127.0.0.1")
arguments.add_argument("--port", type=int, default=8765)
options = arguments.parse_args()

root: Path = options.root.resolve()
request_log: list[dict] = []
faults = {"offline": False, "fail_puts": 0, "put_delay_seconds": 0.0}


def local_path(url_path: str) -> Path | None:
    """Returns the file under `root` that `url_path` names, or None when the path leaves `root`."""
    candidate = (root / unquote(url_path).lstrip("/")).resolve()
    return candidate if candidate == root or root in candidate.parents else None


def is_synced(url_path: str) -> bool:
    path = "/" + unquote(url_path).strip("/")
    return any(path == prefix or path.startswith(prefix.rstrip("/") + "/") for prefix in options.synced)


def propfind_entry(path: Path) -> str:
    relative = "/" + str(path.relative_to(root)).replace("\\", "/") if path != root else "/"
    status = path.stat()
    modified = email.utils.formatdate(status.st_mtime, usegmt=True)
    if path.is_dir():
        href = quote(relative.rstrip("/") + "/")
        properties = "<D:resourcetype><D:collection/></D:resourcetype>"
    else:
        href = quote(relative)
        properties = f"<D:resourcetype/><D:getcontentlength>{status.st_size}</D:getcontentlength>"
    return (
        f"<D:response><D:href>{escape(href)}</D:href><D:propstat><D:prop>{properties}"
        f"<D:getlastmodified>{modified}</D:getlastmodified></D:prop>"
        "<D:status>HTTP/1.1 200 OK</D:status></D:propstat></D:response>"
    )


async def storage(request: Request) -> Response:
    """Stands in for the object storage that a presigned URL points at. Serves byte ranges."""
    path = local_path(request.path_params["path"])
    request_log.append({"method": "STORAGE-GET", "path": "/" + request.path_params["path"], "range": request.headers.get("range")})
    if path is None or not path.is_file():
        return Response(status_code=404)
    return FileResponse(path)


async def admin_log(request: Request) -> Response:
    if request.method == "DELETE":
        request_log.clear()
    return JSONResponse(request_log)


async def admin_faults(request: Request) -> Response:
    faults.update(await request.json())
    return JSONResponse(faults)


async def webdav(request: Request) -> Response:
    url_path = "/" + request.path_params["path"]
    entry = {"method": request.method, "path": unquote(url_path)}
    request_log.append(entry)

    def answer(status: int, **keywords) -> Response:
        entry["status"] = status
        return Response(status_code=status, **keywords)

    if faults["offline"]:
        return answer(503)
    if request.headers.get("authorization") != f"Bearer {options.token}":
        return answer(401)
    path = local_path(url_path)
    if path is None:
        return answer(403)
    method = request.method

    if method == "OPTIONS":
        return answer(200, headers={"DAV": "1", "Allow": "OPTIONS, PROPFIND, GET, HEAD, PUT, DELETE, MOVE, MKCOL"})
    if method == "PROPFIND":
        if not path.exists():
            return answer(404)
        entries = [path]
        if path.is_dir() and request.headers.get("depth", "1") != "0":
            entries += sorted(path.iterdir())
        body = '<?xml version="1.0" encoding="utf-8"?><D:multistatus xmlns:D="DAV:">' + "".join(map(propfind_entry, entries)) + "</D:multistatus>"
        return answer(207, content=body, media_type="application/xml")
    if method in ("GET", "HEAD"):
        if not path.is_file():
            return answer(404)
        if is_synced(url_path):
            entry["status"] = 200
            return FileResponse(path)
        entry["status"] = 302
        return RedirectResponse(f"/storage{quote(unquote(url_path))}", status_code=302)

    # Everything below changes the tree, which is allowed only in a synced folder.
    if not is_synced(url_path):
        return answer(403)
    if method == "PUT":
        await asyncio.sleep(faults["put_delay_seconds"])
        if faults["fail_puts"] > 0:
            faults["fail_puts"] -= 1
            async for _ in request.stream():
                pass
            return answer(500)
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_name(path.name + ".mock-partial")
        size = 0
        with partial.open("wb") as file:
            async for chunk in request.stream():
                file.write(chunk)
                size += len(chunk)
        partial.replace(path)
        entry["size"] = size
        return answer(201)
    if method == "MKCOL":
        if path.exists():
            return answer(405)
        path.mkdir(parents=True)
        return answer(201)
    if method == "DELETE":
        if not path.exists():
            return answer(404)
        shutil.rmtree(path) if path.is_dir() else path.unlink()
        return answer(204)
    if method == "MOVE":
        destination_url = "/" + request.headers["destination"].split("://", 1)[-1].split("/", 1)[-1]
        destination = local_path(destination_url)
        entry["destination"] = unquote(destination_url)
        if destination is None or not is_synced(destination_url):
            return answer(403)
        if not path.exists():
            return answer(404)
        existed = destination.exists()
        if existed and request.headers.get("overwrite", "T") == "F":
            return answer(412)
        destination.parent.mkdir(parents=True, exist_ok=True)
        if existed and destination.is_dir():
            shutil.rmtree(destination)
        path.replace(destination)
        return answer(204 if existed else 201)
    return answer(405)


dav_methods = ["OPTIONS", "PROPFIND", "GET", "HEAD", "PUT", "DELETE", "MOVE", "MKCOL"]
application = Starlette(
    routes=[
        Route("/admin/log", admin_log, methods=["GET", "DELETE"]),
        Route("/admin/faults", admin_faults, methods=["POST"]),
        Route("/storage/{path:path}", storage, methods=["GET", "HEAD"]),
        Route("/{path:path}", webdav, methods=dav_methods),
    ]
)

if __name__ == "__main__":
    print(json.dumps({"root": str(root), "synced": options.synced, "port": options.port}), flush=True)
    uvicorn.run(application, host=options.host, port=options.port, log_level="warning")
