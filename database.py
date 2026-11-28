import json
import sqlite3
from contextlib import closing
from pathlib import Path

DATABASE_PATH = Path(__file__).with_name("analysis.db")


def save_analysis(role, score, missing_sections, match):
    with closing(sqlite3.connect(DATABASE_PATH)) as connection:
        with connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS analyses (
                    id INTEGER PRIMARY KEY,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    role TEXT NOT NULL,
                    score INTEGER NOT NULL,
                    missing_sections TEXT NOT NULL,
                    found_skills TEXT NOT NULL,
                    missing_skills TEXT NOT NULL
                )
            """)

            connection.execute("""
                INSERT INTO analyses (
                    role, score, missing_sections, found_skills, missing_skills
                ) VALUES (?, ?, ?, ?, ?)
            """, (
                role,
                score,
                json.dumps(missing_sections),
                json.dumps(match["found"]),
                json.dumps(match["missing"]),
            ))