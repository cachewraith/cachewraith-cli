"""History management for CacheWraith."""

import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import List, Optional

from cachewraith.core.config import Config


@dataclass
class HistoryEntry:
    """A single history entry."""
    id: int
    timestamp: datetime
    provider: str
    prompt: str
    response: str
    files: Optional[str]
    success: bool
    execution_time: Optional[float] = None


class HistoryManager:
    """Manages command history in SQLite."""
    
    def __init__(self, config: Config):
        self.config = config
        self.db_path = config.data_dir / "history.db"
        self._init_db()
    
    def _init_db(self) -> None:
        """Initialize SQLite database."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    prompt TEXT NOT NULL,
                    response TEXT NOT NULL DEFAULT '',
                    files TEXT,
                    success BOOLEAN NOT NULL,
                    execution_time REAL
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_timestamp ON history(timestamp DESC)")
            columns = {
                row[1]
                for row in conn.execute("PRAGMA table_info(history)").fetchall()
            }
            if "response" not in columns:
                conn.execute(
                    "ALTER TABLE history ADD COLUMN response TEXT NOT NULL DEFAULT ''"
                )
            conn.commit()
    
    def add_entry(
        self,
        provider: str,
        prompt: str,
        response: str = "",
        files: Optional[List[str]] = None,
        success: bool = True,
        execution_time: Optional[float] = None,
    ) -> int:
        """Add a history entry."""
        if not self.config.history.save_to_file:
            return -1

        prompt = self._redact_text(prompt)
        response = self._redact_text(response)
        
        timestamp = datetime.now(UTC).isoformat()
        files_json = json.dumps(files) if files else None
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """INSERT INTO history (timestamp, provider, prompt, response, files, success, execution_time)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    timestamp,
                    provider,
                    prompt,
                    response,
                    files_json,
                    success,
                    execution_time,
                ),
            )
            conn.commit()
            self._cleanup_old_entries(conn)
            return cursor.lastrowid
    
    def _contains_sensitive_data(self, text: str) -> bool:
        """Check for sensitive patterns."""
        patterns = self.config.history.ignore_patterns
        text_lower = text.lower()
        return any(pattern in text_lower for pattern in patterns)

    def _redact_text(self, text: str) -> str:
        """Redact sensitive content before writing it to disk."""
        if self._contains_sensitive_data(text):
            return "[REDACTED - sensitive content]"
        return text
    
    def _cleanup_old_entries(self, conn: sqlite3.Connection) -> None:
        """Remove old entries."""
        max_entries = self.config.history.max_entries
        conn.execute("""
            DELETE FROM history WHERE id NOT IN (
                SELECT id FROM history ORDER BY timestamp DESC LIMIT ?
            )
        """, (max_entries,))
        conn.commit()
    
    def get_entries(self, limit: int = 50, offset: int = 0,
                   provider: Optional[str] = None) -> List[HistoryEntry]:
        """Get history entries."""
        with sqlite3.connect(self.db_path) as conn:
            if provider:
                cursor = conn.execute(
                    """SELECT id, timestamp, provider, prompt, response, files, success, execution_time
                       FROM history WHERE provider = ? ORDER BY timestamp DESC LIMIT ? OFFSET ?""",
                    (provider, limit, offset)
                )
            else:
                cursor = conn.execute(
                    """SELECT id, timestamp, provider, prompt, response, files, success, execution_time
                       FROM history ORDER BY timestamp DESC LIMIT ? OFFSET ?""",
                    (limit, offset)
                )
            rows = cursor.fetchall()
        
        return [
            HistoryEntry(
                id=row[0], timestamp=datetime.fromisoformat(row[1]),
                provider=row[2], prompt=row[3], response=row[4], files=row[5],
                success=bool(row[6]), execution_time=row[7],
            )
            for row in rows
        ]
    
    def search(self, query: str, limit: int = 50) -> List[HistoryEntry]:
        """Search history entries."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                """SELECT id, timestamp, provider, prompt, response, files, success, execution_time
                   FROM history
                   WHERE prompt LIKE ? OR response LIKE ?
                   ORDER BY timestamp DESC LIMIT ?""",
                (f"%{query}%", f"%{query}%", limit)
            )
            rows = cursor.fetchall()
        
        return [
            HistoryEntry(
                id=row[0], timestamp=datetime.fromisoformat(row[1]),
                provider=row[2], prompt=row[3], response=row[4], files=row[5],
                success=bool(row[6]), execution_time=row[7],
            )
            for row in rows
        ]
    
    def clear(self) -> int:
        """Clear all history."""
        with sqlite3.connect(self.db_path) as conn:
            count = conn.execute("SELECT COUNT(*) FROM history").fetchone()[0]
            conn.execute("DELETE FROM history")
            conn.execute("VACUUM")
            conn.commit()
        return count
