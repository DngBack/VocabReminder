import tempfile
import time
import unittest
import sqlite3
from pathlib import Path

from vocab_reminder.storage import Store


class RotationTest(unittest.TestCase):
    def test_every_word_is_seen_before_cycle_repeats(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder) / "test.sqlite3")
            deck = store.decks()[0]["id"]
            for number in range(7):
                store.add_word(deck, f"word-{number}", "noun", "", "nghĩa", "")
            first = store.next_batch(deck, 5)
            second = store.next_batch(deck, 5)
            self.assertEqual(len({word["id"] for word in first + second}), 7)
            self.assertEqual(len({word["id"] for word in first}), 5)
            self.assertEqual(len({word["id"] for word in second}), 5)
            store.record_review(first[0]["id"])
            self.assertEqual(store.stats(deck), (7, 1, 1, 1))
            store.close()

    def test_existing_deck_keeps_words_after_sprite_migration(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "old.sqlite3"
            db = sqlite3.connect(path)
            db.executescript("""
                CREATE TABLE decks(id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE,
                    orb TEXT NOT NULL, queue TEXT NOT NULL, created_at TEXT NOT NULL);
                CREATE TABLE words(id INTEGER PRIMARY KEY, deck_id INTEGER NOT NULL,
                    term TEXT NOT NULL, part_of_speech TEXT NOT NULL,
                    meaning_en TEXT NOT NULL, meaning_vi TEXT NOT NULL,
                    example TEXT NOT NULL, created_at TEXT NOT NULL,
                    UNIQUE(deck_id, term));
                INSERT INTO decks VALUES(1,'Old','coral','[]','2026-01-01');
                INSERT INTO words VALUES(1,1,'hello','','','xin chào','','2026-01-01');
            """)
            db.close()
            store = Store(path)
            self.assertEqual(store.decks()[0]["orb"], "poke_ball")
            self.assertEqual(store.decks()[0]["pokemon"], "pikachu")
            self.assertEqual(store.words(1)[0]["term"], "hello")
            store.close()

    def make_store(self, folder):
        store = Store(Path(folder) / "t.sqlite3")
        return store, store.decks()[0]["id"]

    def test_spaced_repetition_schedule(self):
        with tempfile.TemporaryDirectory() as folder:
            store, deck = self.make_store(folder)
            wid = store.add_word(deck, "a", "", "", "x", "")
            self.assertEqual(store.due_count(deck), 1)
            store.record_review(wid, True)
            row = store.words(deck)[0]
            self.assertEqual((row["reps"], row["interval_days"]), (1, 1.0))
            self.assertEqual(store.due_count(deck), 0)
            store.record_review(wid, True)
            self.assertEqual(store.words(deck)[0]["interval_days"], 3.0)
            store.record_review(wid, False)
            row = store.words(deck)[0]
            self.assertEqual(row["reps"], 0)
            self.assertLess(row["due_at"] - time.time(), 11 * 60)
            detail = store.detailed_stats(deck)
            self.assertAlmostEqual(detail["accuracy"], 2 / 3)
            self.assertEqual(detail["streak"], 1)
            store.close()

    def test_overdue_words_come_first_in_new_cycle(self):
        with tempfile.TemporaryDirectory() as folder:
            store, deck = self.make_store(folder)
            ids = [store.add_word(deck, f"w{i}", "", "", "x", "") for i in range(4)]
            store.record_review(ids[0], True)  # pushed a day into the future
            batch = store.next_batch(deck, 3)
            self.assertNotIn(ids[0], [w["id"] for w in batch])
            store.close()

    def test_search_update_and_delete(self):
        with tempfile.TemporaryDirectory() as folder:
            store, deck = self.make_store(folder)
            wid = store.add_word(deck, "apple", "noun", "fruit", "quả táo", "")
            store.add_word(deck, "run", "verb", "", "chạy", "")
            self.assertEqual([w["term"] for w in store.words(deck, "táo")], ["apple"])
            self.assertEqual(store.words(deck, "100%"), [])
            store.update_word(wid, "apples", "noun", "fruit", "táo", "")
            self.assertEqual(store.words(deck, "apples")[0]["id"], wid)
            store.delete_words([wid])
            self.assertEqual(len(store.words(deck)), 1)
            store.close()

    def test_csv_round_trip_and_deck_delete(self):
        with tempfile.TemporaryDirectory() as folder:
            store, deck = self.make_store(folder)
            store.add_word(deck, "hello, world", "phrase", "greeting", "xin chào", 'say "hi"')
            csv_path = Path(folder) / "w.csv"
            self.assertEqual(store.export_csv(deck, csv_path), 1)
            other = store.add_deck("Other", "poke_ball")
            self.assertEqual(store.import_csv(other, csv_path), (1, 0))
            self.assertEqual(store.import_csv(other, csv_path), (0, 1))  # duplicate skipped
            self.assertEqual(store.words(other)[0]["example"], 'say "hi"')
            self.assertTrue(store.delete_deck(other))
            self.assertFalse(store.delete_deck(deck))  # never delete the last deck
            store.close()

    def test_popup_prefers_unseen_unmastered_words(self):
        import random
        with tempfile.TemporaryDirectory() as folder:
            store, deck = self.make_store(folder)
            old = store.add_word(deck, "old", "", "", "x", "")
            new = store.add_word(deck, "new", "", "", "x", "")
            for _ in range(5):  # old: well known and shown many times
                store.record_review(old, True)
                store.mark_shown(old)
            rng = random.Random(7)
            future = time.time() + 40 * 60  # skip the cooldown
            picks = [store.pick_popup_word(deck, rng, now=future)["id"] for _ in range(300)]
            self.assertGreater(picks.count(new), 270)
            self.assertIn(old, picks)  # still possible, just rare
            store.close()

    def test_popup_cooldown_and_scope(self):
        with tempfile.TemporaryDirectory() as folder:
            store, deck = self.make_store(folder)
            self.assertIsNone(store.pick_popup_word())
            a = store.add_word(deck, "a", "", "", "x", "")
            b = store.add_word(deck, "b", "", "", "x", "")
            store.mark_shown(a)
            self.assertEqual({store.pick_popup_word(deck)["id"] for _ in range(30)}, {b})  # a is cooling down
            store.mark_shown(b)
            self.assertIsNotNone(store.pick_popup_word(deck))  # all cooling: still returns something
            other = store.add_deck("Other", "poke_ball")
            c = store.add_word(other, "c", "", "", "x", "")
            self.assertEqual(store.pick_popup_word(other)["id"], c)
            self.assertEqual(store.words(deck)[0]["shown_count"], 1)
            store.close()


if __name__ == "__main__":
    unittest.main()
