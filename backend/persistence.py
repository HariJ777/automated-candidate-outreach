"""Small persistence boundary. The workflow remains testable with no database; production uses PostgreSQL."""
import json
from datetime import datetime, timezone
class StateStore:
    def __init__(self, url: str):
        from sqlalchemy import create_engine, text
        self.engine = create_engine(url, pool_pre_ping=True)
        self._text = text
        with self.engine.begin() as conn:
            conn.execute(self._text("""
                CREATE TABLE IF NOT EXISTS workflow_state (
                    candidate_id TEXT PRIMARY KEY,
                    payload JSONB NOT NULL,
                    updated_at TIMESTAMPTZ NOT NULL
                )
            """.replace("JSONB", "JSON" if url.startswith("sqlite") else "JSONB")))

    def save(self, candidate_id: str, payload: dict) -> None:
        encoded = json.dumps(payload, default=str)
        with self.engine.begin() as conn:
            if self.engine.dialect.name == "sqlite":
                conn.execute(self._text("INSERT INTO workflow_state(candidate_id,payload,updated_at) VALUES (:id,:payload,:updated) ON CONFLICT(candidate_id) DO UPDATE SET payload=:payload, updated_at=:updated"), {"id": candidate_id, "payload": encoded, "updated": datetime.now(timezone.utc)})
            else:
                conn.execute(self._text("INSERT INTO workflow_state(candidate_id,payload,updated_at) VALUES (:id,CAST(:payload AS JSONB),:updated) ON CONFLICT(candidate_id) DO UPDATE SET payload=EXCLUDED.payload, updated_at=EXCLUDED.updated_at"), {"id": candidate_id, "payload": encoded, "updated": datetime.now(timezone.utc)})
