import json
import sqlite3
from contextlib import closing
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlsplit
from uuid import UUID, uuid4

from swiftship.actions import apply_history, decision
from swiftship.dashboard import dashboard
from swiftship.ingest import ingest
from swiftship.replay import replay
from swiftship.storage import history
from swiftship.seed import DATA


def load(url, workspace, change=None):
    query = parse_qs(urlsplit(url).query)
    filters = {}
    for key in ("carrier", "tier", "kind"):
        filters[key] = query.get(key, [""])[0]

    if change is not None and not isinstance(change, dict):
        raise ValueError("Expected a JSON object.")
    action = None
    if change and "action" in change:
        action = change
        change = None

    # Rebuild a private working copy. Never change the shared baseline.
    with closing(sqlite3.connect(":memory:")) as db:
        path = DATA / "swiftship.sqlite"
        if path.exists():
            with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as baseline:
                baseline.backup(db)
        else:
            ingest(db)
        if change is not None:
            if set(change) != {"record_id", "correction"}:
                raise ValueError("Expected a record ID and correction.")
            replay(db, change["record_id"], change["correction"])
            change["correction"] = change["correction"].strip()
        # Load both histories before applying any saved corrections.
        try:
            events = history(workspace, {"audit": True})
            saved = history(workspace, change or {})
        except (OSError, sqlite3.Error):
            if change or action:
                raise
            result = dashboard(db, **filters)
            result.update(read_only=True, history=[], audit=[])
            for item in result["queue"]:
                item.update(status="Unavailable", choices=[])
            return result

        for item in saved:
            if change and item["record_id"] == change["record_id"]:
                continue
            replay(db, item["record_id"], item["correction"])
        result = dashboard(db, **filters)
        result["history"] = saved
        apply_history(result, events)
        if action:
            entry = decision(result, action)
            events = history(workspace, {"audit": True, "decision": entry})
            apply_history(result, events)
        return result


class handler(BaseHTTPRequestHandler):
    def respond(self, status, data, workspace=None):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "private, no-store")
        if workspace:
            cookie = f"swiftship={workspace}; Path=/; HttpOnly; SameSite=Strict; Max-Age=2592000"
            if self.headers.get("X-Forwarded-Proto") == "https":
                cookie += "; Secure"
            self.send_header("Set-Cookie", cookie)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        cookies = SimpleCookie(self.headers.get("Cookie", ""))
        workspace = str(uuid4())
        if "swiftship" in cookies:
            try:
                workspace = str(UUID(cookies["swiftship"].value))
            except ValueError:
                pass
        try:
            change = None
            if self.command == "POST":
                if "swiftship" not in cookies or self.headers.get_content_type() != "application/json":
                    return self.respond(400, {"error": "Refresh the page before saving."})
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 4096:
                    raise ValueError("Invalid request size.")
                change = json.loads(self.rfile.read(size))
                if change is None:
                    raise ValueError("Missing request data.")
            result = load(self.path, workspace, change)
        except ValueError as error:
            return self.respond(400, {"error": str(error)})
        except (OSError, sqlite3.Error):
            return self.respond(503, {"error": "Storage unavailable. Refresh to check saved records."})
        self.respond(200, result, workspace)

    do_POST = do_GET
