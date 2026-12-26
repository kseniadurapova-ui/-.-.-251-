import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path


BASE = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("DB_PATH", str(BASE / "data" / "games.sqlite3")))


@contextmanager
def database():
    """Открывает базу на время запроса. При исключении изменения откатываются."""
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    games = json.loads((BASE / "games.json").read_text(encoding="utf-8"))
    with database() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS games (
                id INTEGER PRIMARY KEY,
                title TEXT NOT NULL,
                kind TEXT NOT NULL,
                min_players INTEGER NOT NULL,
                max_players INTEGER NOT NULL,
                min_minutes INTEGER NOT NULL,
                minutes INTEGER NOT NULL,
                age INTEGER NOT NULL,
                price INTEGER NOT NULL,
                description TEXT NOT NULL,
                alt TEXT NOT NULL,
                source_url TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS cart (
                user_id INTEGER NOT NULL REFERENCES users(id),
                game_id INTEGER NOT NULL REFERENCES games(id),
                quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 99),
                PRIMARY KEY (user_id, game_id)
            );
            CREATE TABLE IF NOT EXISTS feedback (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT NOT NULL,
                message TEXT NOT NULL
            );
        """)
        db.execute("BEGIN IMMEDIATE")
        if db.execute("PRAGMA user_version").fetchone()[0] == 0:
            # У старых учебных игр те же ID, поэтому их нельзя оставлять в корзинах.
            db.execute("DELETE FROM cart")
            db.execute("DELETE FROM games")
            columns = {row["name"] for row in db.execute("PRAGMA table_info(games)")}
            if "min_minutes" not in columns:
                db.execute("ALTER TABLE games ADD COLUMN min_minutes INTEGER NOT NULL DEFAULT 0")
                db.execute("ALTER TABLE games ADD COLUMN source_url TEXT NOT NULL DEFAULT ''")
                db.execute("ALTER TABLE games DROP COLUMN short")
            db.execute("PRAGMA user_version = 1")

        # На следующих запусках позиции каталога и корзины остаются в базе.
        db.executemany("""
            INSERT OR IGNORE INTO games
            (id, title, kind, min_players, max_players, min_minutes, minutes, age, price, description, alt, source_url)
            VALUES
            (:id, :title, :kind, :min_players, :max_players, :min_minutes, :minutes, :age, :price, :description, :alt, :source_url)
        """, games)
