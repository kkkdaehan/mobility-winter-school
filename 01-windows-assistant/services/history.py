"""완료된 문답만 로컬에 보관한다. 연결은 UI 스레드에서만 사용한다."""
import json
import sqlite3
from datetime import datetime
from pathlib import Path

DATABASE = Path(__file__).resolve().parents[1] / "database" / "chat_history.db"
ERRORS = (OSError, sqlite3.Error, ValueError, TypeError, KeyError, IndexError)
SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY, conversation_id INTEGER NOT NULL
        REFERENCES conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK(role IN ('user','assistant')), content TEXT NOT NULL,
    assistant TEXT CHECK(assistant IN ('a','b')), provider TEXT, model TEXT,
    latency_ms INTEGER, usage TEXT, route TEXT, sources TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS by_conversation ON messages(conversation_id,id);
"""
COLUMNS = ("role", "content", "assistant", "provider", "model", "latency_ms",
           "usage", "route", "sources", "created_at")


def now():
    return datetime.now().isoformat(timespec="microseconds")


def title_for(question):
    return " ".join(question.split())[:30] or "새 대화"


def completed_pair(question, code, route, reply, started):
    meta = dict(assistant=code.lower(), route=route, provider=reply.provider,
                model=reply.model, sources=[])
    return [dict(meta, role="user", content=question, created_at=started,
                 latency_ms=None, usage=None),
            dict(meta, role="assistant", content=reply.text, created_at=now(),
                 latency_ms=reply.latency_ms, usage=reply.usage)]


class History:
    def __init__(self, path=DATABASE):
        self.notice = ""
        if path != ":memory:":
            path = Path(path)
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists():
                self.notice = "새 기록 파일을 만들었어요."
        self.db = sqlite3.connect(path, timeout=0.4)
        self.db.row_factory = sqlite3.Row
        try:
            self.db.execute("PRAGMA foreign_keys = ON")
            if self.db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ValueError
            self.db.executescript(SCHEMA)
            self.db.execute("SELECT " + ",".join(COLUMNS) + " FROM messages LIMIT 0")
            self.db.execute("SELECT id,title,created_at,updated_at FROM conversations LIMIT 0")
        except ERRORS:
            self.db.close()
            raise

    def save(self, cid, turns):
        """직전 저장분과 현재 대화가 일치할 때만 새 문답을 한 트랜잭션에 추가한다."""
        if not turns or len(turns) % 2:
            raise ValueError
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if cid is None:
                first = turns[0]
                cid = self.db.execute(
                    "INSERT INTO conversations(title,created_at,updated_at) VALUES(?,?,?)",
                    (title_for(first["content"]), first["created_at"], now())).lastrowid
            existing = self.db.execute(
                "SELECT COUNT(*) FROM messages WHERE conversation_id=?", (cid,)).fetchone()[0]
            if existing > len(turns) or existing % 2:
                raise ValueError
            if existing:
                last = self.db.execute(
                    "SELECT created_at FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT 1",
                    (cid,)).fetchone()[0]
                if last != turns[existing-1]["created_at"]:
                    raise ValueError
            if existing == len(turns):
                return cid
            for turn in turns[existing:]:
                row = {k: turn[k] for k in COLUMNS}
                for key in ("usage", "sources"):
                    if row[key] is not None:
                        row[key] = json.dumps(row[key], ensure_ascii=False)
                self.db.execute("""
                    INSERT INTO messages(conversation_id,role,content,assistant,provider,
                                         model,latency_ms,usage,route,sources,created_at)
                    VALUES(:cid,:role,:content,:assistant,:provider,:model,:latency_ms,
                           :usage,:route,:sources,:created_at)
                """, dict(row, cid=cid))
            self.db.execute("UPDATE conversations SET updated_at=? WHERE id=?", (now(), cid))
        return cid

    def search(self, query=""):
        return self.db.execute("""
            SELECT c.id,c.title,c.updated_at,group_concat(DISTINCT m.assistant) AS badges
              FROM conversations c JOIN messages m ON m.conversation_id=c.id
             WHERE ?='' OR instr(lower(c.title),lower(?))>0 OR EXISTS (
                   SELECT 1 FROM messages x WHERE x.conversation_id=c.id
                     AND instr(lower(x.content),lower(?))>0)
             GROUP BY c.id ORDER BY c.updated_at DESC,c.id DESC
        """, (query, query, query)).fetchall()

    def load(self, cid):
        rows = self.db.execute("SELECT * FROM messages WHERE conversation_id=? ORDER BY id", (cid,))
        turns = []
        for row in rows:
            item = {k: row[k] for k in COLUMNS}
            for k in ("usage", "sources"):
                item[k] = json.loads(item[k]) if item[k] is not None else None
            expected = "assistant" if len(turns) % 2 else "user"
            if (item["role"] != expected or item["assistant"] not in ("a", "b")
                    or not isinstance(item["content"], str)
                    or item["route"] != "router_" + item["assistant"]
                    or not isinstance(item["latency_ms"], (int, type(None)))
                    or not isinstance(item["usage"], (int, type(None)))
                    or not isinstance(item["sources"], list)):
                raise ValueError
            turns.append(item)
        if not turns or len(turns) % 2:
            raise ValueError
        return turns

    def rename(self, cid, title):
        if not title.strip():
            raise ValueError
        with self.db:
            self.db.execute("UPDATE conversations SET title=?,updated_at=? WHERE id=?",
                            (title.strip()[:80], now(), cid))

    def delete(self, cid):
        with self.db:
            self.db.execute("DELETE FROM conversations WHERE id=?", (cid,))

    def close(self):
        self.db.close()
