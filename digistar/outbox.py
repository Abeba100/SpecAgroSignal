import sqlite3


class Outbox:
    """Disk-backed QoS1 queue; delete only after broker PUBACK. Never silently drop."""
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("CREATE TABLE IF NOT EXISTS outbox (id INTEGER PRIMARY KEY, topic TEXT, body TEXT)")
        self.db.commit()

    def add(self, topic, body):
        self.db.execute("INSERT INTO outbox(topic,body) VALUES (?,?)", (topic, body))
        self.db.commit()

    def first(self):
        return self.db.execute("SELECT id,topic,body FROM outbox ORDER BY id LIMIT 1").fetchone()

    def ack(self, row_id):
        self.db.execute("DELETE FROM outbox WHERE id=?", (row_id,))
        self.db.commit()

    def count(self):
        return self.db.execute("SELECT count(*) FROM outbox").fetchone()[0]
