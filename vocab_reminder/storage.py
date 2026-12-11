"""Local SQLite persistence, fair deck rotation and spaced repetition."""

import csv
import json
import os
import random
import sqlite3
import time
from datetime import date, datetime, timedelta
from pathlib import Path

CSV_FIELDS = ("term", "part_of_speech", "meaning_en", "meaning_vi", "example")
RETRY_SECONDS = 10 * 60
DAY = 86400


def data_dir():
    base = Path(os.getenv("LOCALAPPDATA") or Path.home())
    path = base / "VocalReminderPoke"
    path.mkdir(parents=True, exist_ok=True)
    return path


def schedule(reps, interval, ease, correct):
    """Simplified SM-2. Returns (reps, interval_days, ease, delay_seconds)."""
    if not correct:
        return 0, 0.0, max(1.3, ease - 0.2), RETRY_SECONDS
    reps += 1
    if reps == 1:
        interval = 1.0
    elif reps == 2:
        interval = 3.0
    else:
        interval = max(interval, 1.0) * ease
    ease = min(3.0, ease + 0.05)
    return reps, interval, ease, interval * DAY


class Store:
    def __init__(self, path=None):
        self.path = Path(path) if path else data_dir() / "vocabulary.sqlite3"
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            PRAGMA foreign_keys = ON;
            CREATE TABLE IF NOT EXISTS decks (
                id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE,
                orb TEXT NOT NULL DEFAULT 'poke_ball', pokemon TEXT NOT NULL DEFAULT 'pikachu',
                queue TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS words (
                id INTEGER PRIMARY KEY, deck_id INTEGER NOT NULL REFERENCES decks(id) ON DELETE CASCADE,
                term TEXT NOT NULL, part_of_speech TEXT NOT NULL DEFAULT '',
                meaning_en TEXT NOT NULL DEFAULT '', meaning_vi TEXT NOT NULL DEFAULT '',
                example TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL,
                UNIQUE(deck_id, term)
            );
            CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY, word_id INTEGER NOT NULL REFERENCES words(id) ON DELETE CASCADE,
                reviewed_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        """)
        self.db.commit()
        self._migrate()
        if not self.decks():
            self.add_deck("Bộ từ đầu tiên", "poke_ball", "pikachu")

    # ---- schema ---------------------------------------------------------
    def _columns(self, table):
        return {row[1] for row in self.db.execute(f"PRAGMA table_info({table})")}

    def _migrate(self):
        wanted = (
            ("decks", "pokemon", "TEXT NOT NULL DEFAULT 'pikachu'"),
            ("words", "reps", "INTEGER NOT NULL DEFAULT 0"),
            ("words", "interval_days", "REAL NOT NULL DEFAULT 0"),
            ("words", "ease", "REAL NOT NULL DEFAULT 2.5"),
            ("words", "due_at", "REAL NOT NULL DEFAULT 0"),
            ("words", "shown_count", "INTEGER NOT NULL DEFAULT 0"),
            ("words", "last_shown", "REAL NOT NULL DEFAULT 0"),
            ("reviews", "correct", "INTEGER NOT NULL DEFAULT 1"),
        )
        with self.db:
            for table, column, spec in wanted:
                if column not in self._columns(table):
                    self.db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {spec}")
            legacy_orbs = {"coral": "poke_ball", "ocean": "great_ball",
                           "sunflower": "ultra_ball", "lavender": "master_ball",
                           "mint": "premier_ball", "sunset": "luxury_ball"}
            for old, new in legacy_orbs.items():
                self.db.execute("UPDATE decks SET orb=? WHERE orb=?", (new, old))
            self.db.execute("CREATE INDEX IF NOT EXISTS idx_words_deck ON words(deck_id)")
            self.db.execute("CREATE INDEX IF NOT EXISTS idx_reviews_word ON reviews(word_id)")

    # ---- decks ----------------------------------------------------------
    def decks(self):
        return self.db.execute("SELECT * FROM decks ORDER BY id").fetchall()

    def deck(self, deck_id):
        return self.db.execute("SELECT * FROM decks WHERE id=?", (deck_id,)).fetchone()

    def add_deck(self, name, orb, pokemon="pikachu"):
        with self.db:
            cur = self.db.execute("INSERT INTO decks(name,orb,pokemon,created_at) VALUES(?,?,?,?)",
                                  (name.strip(), orb, pokemon, datetime.now().isoformat()))
        return cur.lastrowid

    def update_deck(self, deck_id, name, orb, pokemon):
        with self.db:
            self.db.execute("UPDATE decks SET name=?,orb=?,pokemon=? WHERE id=?",
                            (name.strip(), orb, pokemon, deck_id))

    def delete_deck(self, deck_id):
        """Delete a deck; the last remaining deck is never removed."""
        if len(self.decks()) <= 1:
            return False
        with self.db:
            self.db.execute("DELETE FROM decks WHERE id=?", (deck_id,))
        return True

    # ---- words ----------------------------------------------------------
    def add_word(self, deck_id, term, part_of_speech, meaning_en, meaning_vi, example):
        with self.db:
            cur = self.db.execute("""INSERT INTO words(deck_id,term,part_of_speech,meaning_en,meaning_vi,example,created_at)
                                     VALUES(?,?,?,?,?,?,?)""",
                                  (deck_id, term.strip(), part_of_speech.strip(), meaning_en.strip(),
                                   meaning_vi.strip(), example.strip(), datetime.now().isoformat()))
        return cur.lastrowid

    def update_word(self, word_id, term, part_of_speech, meaning_en, meaning_vi, example):
        with self.db:
            self.db.execute("""UPDATE words SET term=?,part_of_speech=?,meaning_en=?,meaning_vi=?,example=?
                               WHERE id=?""",
                            (term.strip(), part_of_speech.strip(), meaning_en.strip(),
                             meaning_vi.strip(), example.strip(), word_id))

    def words(self, deck_id, query=""):
        query = query.strip()
        if not query:
            return self.db.execute("SELECT * FROM words WHERE deck_id=? ORDER BY id DESC", (deck_id,)).fetchall()
        like = "%" + query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        return self.db.execute("""SELECT * FROM words WHERE deck_id=? AND (
                                    term LIKE ? ESCAPE '\\' OR meaning_en LIKE ? ESCAPE '\\'
                                    OR meaning_vi LIKE ? ESCAPE '\\' OR example LIKE ? ESCAPE '\\')
                                  ORDER BY id DESC""", (deck_id, like, like, like, like)).fetchall()

    def delete_words(self, word_ids):
        with self.db:
            self.db.executemany("DELETE FROM words WHERE id=?", [(i,) for i in word_ids])

    def delete_word(self, word_id):
        self.delete_words([word_id])

    # ---- settings -------------------------------------------------------
    def settings(self, key, default=None):
        row = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set_setting(self, key, value):
        with self.db:
            self.db.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                            (key, json.dumps(value)))

    # ---- review selection ----------------------------------------------
    def due_count(self, deck_id, now=None):
        now = time.time() if now is None else now
        return self.db.execute("SELECT COUNT(*) FROM words WHERE deck_id=? AND due_at<=?",
                               (deck_id, now)).fetchone()[0]

    def next_batch(self, deck_id, count):
        """Fair rotation: every word is shown once before a new cycle starts.

        When a new cycle begins, overdue words (spaced repetition) come first.
        """
        due = {r[0]: r[1] for r in self.db.execute("SELECT id,due_at FROM words WHERE deck_id=?", (deck_id,))}
        if not due:
            return []
        count = min(count, len(due))
        row = self.db.execute("SELECT queue FROM decks WHERE id=?", (deck_id,)).fetchone()
        queue = [i for i in json.loads(row[0]) if i in due]
        selected = []
        while len(selected) < count:
            if not queue:
                queue = list(due)
                random.shuffle(queue)
                queue.sort(key=lambda i: due[i])  # stable: random order among equal due times
            picked = queue.pop(0)
            if picked not in selected:
                selected.append(picked)
        with self.db:
            self.db.execute("UPDATE decks SET queue=? WHERE id=?", (json.dumps(queue), deck_id))
        marks = ",".join("?" for _ in selected)
        rows = self.db.execute(f"SELECT * FROM words WHERE id IN ({marks})", selected).fetchall()
        by_id = {r["id"]: r for r in rows}
        return [by_id[i] for i in selected]

    def record_review(self, word_id, correct=True):
        now = time.time()
        word = self.db.execute("SELECT deck_id,reps,interval_days,ease FROM words WHERE id=?", (word_id,)).fetchone()
        with self.db:
            self.db.execute("INSERT INTO reviews(word_id,reviewed_at,correct) VALUES(?,?,?)",
                            (word_id, datetime.now().isoformat(), 1 if correct else 0))
            if word:
                reps, interval, ease, delay = schedule(word["reps"], word["interval_days"], word["ease"], correct)
                self.db.execute("UPDATE words SET reps=?,interval_days=?,ease=?,due_at=? WHERE id=?",
                                (reps, interval, ease, now + delay, word_id))
                if not correct:  # bring it back near the front of the rotation
                    q = self.db.execute("SELECT queue FROM decks WHERE id=?", (word["deck_id"],)).fetchone()
                    queue = [i for i in json.loads(q[0]) if i != word_id]
                    queue.insert(min(2, len(queue)), word_id)
                    self.db.execute("UPDATE decks SET queue=? WHERE id=?",
                                    (json.dumps(queue), word["deck_id"]))

    # ---- random on-screen words ------------------------------------------
    def mastery(self, word):
        """0.0 (brand new / forgotten) .. 1.0 (interval of 21+ days)."""
        return min(word["interval_days"] / 21.0, 1.0)

    def pick_popup_word(self, deck_id=None, rng=random, now=None, cooldown=20 * 60):
        """Weighted random word for the on-screen reminder.

        Words shown fewer times and not yet mastered are likelier; overdue words get a
        boost; anything shown within `cooldown` seconds is skipped unless nothing else is left.
        deck_id=None draws from every deck.
        """
        now = time.time() if now is None else now
        if deck_id is None:
            words = self.db.execute("SELECT * FROM words").fetchall()
        else:
            words = self.db.execute("SELECT * FROM words WHERE deck_id=?", (deck_id,)).fetchall()
        if not words:
            return None
        fresh = [w for w in words if now - w["last_shown"] >= cooldown] or words
        weights = []
        for w in fresh:
            weight = (0.2 + (1.0 - self.mastery(w))) / (1 + w["shown_count"])
            if w["reps"] > 0 and w["due_at"] <= now:
                weight *= 1.5
            weights.append(weight)
        return rng.choices(fresh, weights=weights, k=1)[0]

    def mark_shown(self, word_id):
        with self.db:
            self.db.execute("UPDATE words SET shown_count=shown_count+1,last_shown=? WHERE id=?",
                            (time.time(), word_id))

    # ---- statistics -----------------------------------------------------
    def stats(self, deck_id):
        """(total words, distinct words reviewed, total reviews, reviews today)."""
        total = self.db.execute("SELECT COUNT(*) FROM words WHERE deck_id=?", (deck_id,)).fetchone()[0]
        reviewed = self.db.execute("""SELECT COUNT(DISTINCT r.word_id) FROM reviews r
                                      JOIN words w ON w.id=r.word_id WHERE w.deck_id=?""", (deck_id,)).fetchone()[0]
        sessions = self.db.execute("""SELECT COUNT(*) FROM reviews r JOIN words w ON w.id=r.word_id
                                      WHERE w.deck_id=?""", (deck_id,)).fetchone()[0]
        today = self.db.execute("""SELECT COUNT(*) FROM reviews r JOIN words w ON w.id=r.word_id
                                   WHERE w.deck_id=? AND substr(r.reviewed_at,1,10)=?""",
                                (deck_id, date.today().isoformat())).fetchone()[0]
        return total, reviewed, sessions, today

    def detailed_stats(self, deck_id, days=7):
        """Accuracy, mastered words, due words, streak and per-day counts."""
        rows = self.db.execute("""SELECT substr(r.reviewed_at,1,10) AS d, COUNT(*) AS n, SUM(r.correct) AS ok
                                  FROM reviews r JOIN words w ON w.id=r.word_id
                                  WHERE w.deck_id=? GROUP BY d""", (deck_id,)).fetchall()
        per_day = {r["d"]: r["n"] for r in rows}
        total = sum(r["n"] for r in rows)
        correct = sum(r["ok"] or 0 for r in rows)
        today = date.today()
        last = [(today - timedelta(days=i), per_day.get((today - timedelta(days=i)).isoformat(), 0))
                for i in range(days - 1, -1, -1)]
        streak, day = 0, today
        if per_day.get(day.isoformat(), 0) == 0:
            day -= timedelta(days=1)  # today may not have started yet
        while per_day.get(day.isoformat(), 0) > 0:
            streak += 1
            day -= timedelta(days=1)
        mastered = self.db.execute("SELECT COUNT(*) FROM words WHERE deck_id=? AND interval_days>=21",
                                   (deck_id,)).fetchone()[0]
        return {"accuracy": (correct / total) if total else None, "mastered": mastered,
                "due": self.due_count(deck_id), "streak": streak, "last_days": last}

    # ---- CSV ------------------------------------------------------------
    def export_csv(self, deck_id, path):
        rows = self.db.execute("SELECT * FROM words WHERE deck_id=? ORDER BY id", (deck_id,)).fetchall()
        with open(path, "w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.writer(handle)
            writer.writerow(CSV_FIELDS)
            for row in rows:
                writer.writerow([row[f] for f in CSV_FIELDS])
        return len(rows)

    def import_csv(self, deck_id, path):
        """Import rows; returns (added, skipped). Needs 'term' and 'meaning_vi' columns."""
        added = skipped = 0
        with open(path, newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                row = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
                if not row.get("term") or not row.get("meaning_vi"):
                    skipped += 1
                    continue
                try:
                    self.add_word(deck_id, *(row.get(f, "") for f in CSV_FIELDS))
                    added += 1
                except sqlite3.IntegrityError:
                    skipped += 1
        return added, skipped

    def close(self):
        self.db.close()
