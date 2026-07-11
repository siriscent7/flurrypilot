"""Remembers (question -> working SQL) pairs; recalls similar past questions."""
import sqlite3


class Memory:
    def __init__(self, db_path: str = "flurry_memory.db"):
        self.conn = sqlite3.connect(db_path)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS memory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                question TEXT, sql TEXT
            )""")
        self.conn.commit()

    def remember(self, question: str, sql: str):
        self.conn.execute("INSERT INTO memory (question, sql) VALUES (?,?)",
                          (question, sql))
        self.conn.commit()

    def recall_similar(self, question: str, k: int = 2) -> list[tuple[str, str]]:
        """Simple keyword-overlap recall. (Upgrade path: embed + cosine via pgvector.)"""
        q_words = set(question.lower().split())
        rows = self.conn.execute("SELECT question, sql FROM memory").fetchall()
        scored = []
        for past_q, past_sql in rows:
            overlap = len(q_words & set(past_q.lower().split()))
            if overlap > 0:
                scored.append((overlap, past_q, past_sql))
        scored.sort(reverse=True)
        return [(q, s) for _, q, s in scored[:k]]

    def close(self):
        self.conn.close()