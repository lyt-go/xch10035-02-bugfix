"""Durable module records; a write transaction holds its snapshot through validation."""

from contextlib import closing, contextmanager
from contextvars import ContextVar
import json
import os
from pathlib import Path
import sqlite3

from app.seed import SEED_ROWS


class Store:
    def __init__(self):
        self.path = Path(os.environ.get("WORKBENCH_DB", "runtime/workbench.sqlite3"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.active = ContextVar("workbench_transaction", default=None)
        with closing(self.connect()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS modules (name TEXT PRIMARY KEY, records TEXT NOT NULL)"
            )
            # 首测评估回执独立成表：一份回执对应一条首测申请，JSON 文档整体序列化。
            db.execute(
                "CREATE TABLE IF NOT EXISTS first_assess_applications ("
                "receipt_no TEXT PRIMARY KEY, record TEXT NOT NULL)"
            )
            db.executemany(
                "INSERT OR IGNORE INTO modules VALUES (?,?)",
                [
                    (name, json.dumps(rows, ensure_ascii=False))
                    for name, rows in SEED_ROWS.items()
                ],
            )

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    @contextmanager
    def edit(self, module):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            records = self.read(db, module)
            token = self.active.set((db, module, records))
            try:
                yield
                db.execute(
                    "UPDATE modules SET records=? WHERE name=?",
                    (json.dumps(records, ensure_ascii=False), module),
                )
            finally:
                self.active.reset(token)

    @staticmethod
    def read(db, module):
        row = db.execute(
            "SELECT records FROM modules WHERE name=?", (module,)
        ).fetchone()
        return json.loads(row[0]) if row else []

    def list_first_assess(self) -> list[dict]:
        """读取全部首测评估回执（按入库顺序）。"""
        with closing(self.connect()) as db:
            rows = db.execute(
                "SELECT record FROM first_assess_applications ORDER BY rowid"
            ).fetchall()
        return [json.loads(row[0]) for row in rows]

    def get_first_assess(self, receipt_no: str) -> dict | None:
        with closing(self.connect()) as db:
            row = db.execute(
                "SELECT record FROM first_assess_applications WHERE receipt_no=?",
                (receipt_no,),
            ).fetchone()
        return json.loads(row[0]) if row else None

    @contextmanager
    def first_assess_tx(self):
        """首测回执的串行读-改-写事务（BEGIN IMMEDIATE 防并发丢更新）。

        yield 出全部回执文档列表，调用方在列表上就地修改；退出时整体写回。
        """
        with closing(self.connect()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS first_assess_applications ("
                "receipt_no TEXT PRIMARY KEY, record TEXT NOT NULL)"
            )
            db.execute("BEGIN IMMEDIATE")
            docs = [
                json.loads(row[0])
                for row in db.execute(
                    "SELECT record FROM first_assess_applications ORDER BY rowid"
                ).fetchall()
            ]
            try:
                yield docs
                db.execute("DELETE FROM first_assess_applications")
                db.executemany(
                    "INSERT INTO first_assess_applications (receipt_no, record) VALUES (?,?)",
                    [
                        (doc["receipt_no"], json.dumps(doc, ensure_ascii=False))
                        for doc in docs
                    ],
                )
            except Exception:
                db.rollback()
                raise

    def module_names(self):
        return sorted(SEED_ROWS)

    def rows(self, module):
        active = self.active.get()
        if active:
            db, current, records = active
            return records if module == current else self.read(db, module)
        with closing(self.connect()) as db:
            return self.read(db, module)

    def find(self, module, entry_id):
        return next((row for row in self.rows(module) if row["id"] == entry_id), None)

    def overview(self):
        with closing(self.connect()) as db:
            modules = []
            for key, encoded in db.execute(
                "SELECT name, records FROM modules ORDER BY name"
            ):
                rows = json.loads(encoded)
                modules.append(
                    dict(
                        name=key,
                        created=len(rows),
                        pending=sum(bool(r.get("pending")) for r in rows),
                        abnormal=sum(bool(r.get("abnormal")) for r in rows),
                    )
                )
        cards = [{"label": "业务模块", "value": len(modules)}]
        for field, label in [
            ("created", "记录总数"),
            ("pending", "待处理"),
            ("abnormal", "异常量"),
        ]:
            cards.append({"label": label, "value": sum(row[field] for row in modules)})
        return {"cards": cards, "modules": modules}


store = Store()
