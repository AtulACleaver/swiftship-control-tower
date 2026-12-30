import json
import os
import sqlite3
from contextlib import closing
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from .actions import local_actions
from .seed import DATA

ENDPOINT = "https://gkzoeqmaoelnxlapwvdv.supabase.co/functions/v1/replay"


def local_history(workspace, change):
    with closing(sqlite3.connect(DATA / "replays.sqlite")) as db:
        db.row_factory = sqlite3.Row
        if change.get('audit'):
            return local_actions(db, workspace, change.get('decision'))
        db.execute("CREATE TABLE IF NOT EXISTS replays (workspace TEXT, record_id TEXT, "
                   "correction TEXT, replayed_at TEXT DEFAULT CURRENT_TIMESTAMP, "
                   "PRIMARY KEY(workspace, record_id))")
        if change:
            try:
                with db:
                    db.execute("INSERT INTO replays (workspace, record_id, correction) VALUES (?,?,?)",
                               (workspace, change["record_id"], change["correction"]))
            except sqlite3.IntegrityError:
                raise ValueError("Already replayed. Refresh the queue.") from None
        rows = db.execute("SELECT record_id, correction, replayed_at FROM replays "
                          "WHERE workspace=? ORDER BY replayed_at DESC", (workspace,))
        return [dict(row) for row in rows]


def history(workspace, change):
    token = os.getenv("REPLAY_TOKEN")
    if not token and not os.getenv("VERCEL"):
        return local_history(workspace, change)
    if not token:
        raise OSError("Missing replay configuration")
    body = json.dumps(dict(workspace=workspace, **change)).encode()
    headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
    try:
        with urlopen(Request(ENDPOINT, body, headers), timeout=8) as response:
            rows = json.load(response)
            if not isinstance(rows, list):
                raise OSError("Unexpected storage response")
            return rows
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise OSError("Unreadable storage response") from error
    except HTTPError as error:
        if error.code == 409 and change.get("audit"):
            raise ValueError("This case has changed. Refresh before acting.") from error
        if error.code == 409:
            raise ValueError("Already replayed. Refresh the queue.") from error
        raise
