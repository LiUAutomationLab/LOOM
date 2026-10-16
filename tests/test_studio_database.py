"""Regression checks for the .sqlite to .db filename migration."""

import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from mt_knowledge import KnowledgeIndex
from studio_database import database_path


class DatabasePathTests(unittest.TestCase):
    def test_legacy_database_is_copied_without_losing_rows(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            legacy = folder / 'chat.sqlite'
            with closing(sqlite3.connect(legacy)) as connection:
                connection.execute('CREATE TABLE example(value TEXT)')
                connection.execute('INSERT INTO example(value) VALUES (?)', ('existing history',))
                connection.commit()

            current = database_path(folder, 'chat')

            self.assertEqual(current.name, 'chat.db')
            self.assertTrue(legacy.is_file())  # Retained as a backup.
            with closing(sqlite3.connect(current)) as connection:
                self.assertEqual(connection.execute('SELECT value FROM example').fetchone()[0],
                                 'existing history')

    def test_current_database_is_not_replaced_by_legacy_copy(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            with closing(sqlite3.connect(folder / 'user.sqlite')) as connection:
                connection.execute('PRAGMA user_version=1')
            with closing(sqlite3.connect(folder / 'user.db')) as connection:
                connection.execute('PRAGMA user_version=2')

            current = database_path(folder, 'user')

            with closing(sqlite3.connect(current)) as connection:
                self.assertEqual(connection.execute('PRAGMA user_version').fetchone()[0], 2)

    def test_knowledge_index_uses_db_extension_and_keeps_old_rows(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary) / 'knowledge'
            folder.mkdir()
            with closing(sqlite3.connect(folder / 'user.sqlite')) as connection:
                connection.execute('CREATE TABLE existing_fact(value TEXT)')
                connection.execute('INSERT INTO existing_fact VALUES (?)', ('kept',))
                connection.commit()

            index = KnowledgeIndex(Path(temporary) / 'model_library', storage=folder)

            self.assertEqual(index.standard_db.name, 'standard.db')
            self.assertEqual(index.user_db.name, 'user.db')
            with index.db(user=True) as connection:
                self.assertEqual(connection.execute('SELECT value FROM existing_fact').fetchone()[0], 'kept')


if __name__ == '__main__':
    unittest.main()
