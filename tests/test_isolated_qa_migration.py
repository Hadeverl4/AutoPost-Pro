import contextlib
import io
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from tools import migrate_qa_database as qa


class IsolatedQaMigrationSafetyTests(unittest.TestCase):
    def test_hardcoded_target_is_not_production(self):
        self.assertEqual(qa.QA_DATABASE, 'autopost_klcn_qa')
        self.assertEqual(qa.QA_USER, 'autopost_qa')
        self.assertEqual(qa.QA_HOST, '127.0.0.1')
        self.assertNotIn('autopost_pro', qa.QA_URL_NO_PASSWORD)
        self.assertNotIn(':secret', qa.QA_URL_NO_PASSWORD)

    def test_requires_exact_user_database_owner_and_non_superuser(self):
        qa.validate_identity(('autopost_qa', 'autopost_klcn_qa', 'autopost_qa', False))
        for invalid in (
            ('autopost', 'autopost_klcn_qa', 'autopost_qa', False),
            ('autopost_qa', 'autopost_pro', 'autopost_qa', False),
            ('autopost_qa', 'autopost_klcn_qa', 'postgres', False),
            ('autopost_qa', 'autopost_klcn_qa', 'autopost_qa', True),
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                qa.validate_identity(invalid)

    def test_will_not_migrate_non_empty_or_extra_schema(self):
        qa.validate_empty_state({'public_objects': 0, 'other_schemas': 0, 'revisions': []})
        for invalid in (
            {'public_objects': 1, 'other_schemas': 0, 'revisions': []},
            {'public_objects': 0, 'other_schemas': 1, 'revisions': []},
            {'public_objects': 0, 'other_schemas': 0, 'revisions': ['other']},
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                qa.validate_empty_state(invalid)

    def test_wrong_confirmation_never_invokes_migration(self):
        with patch.object(qa, 'expected_heads', return_value=('d91a7c5e4b20',)), \
             patch.object(qa.getpass, 'getpass', return_value='private-password'), \
             patch.object(qa, 'qa_state', return_value={'public_objects':0,'other_schemas':0,'revisions':[]}), \
             patch('builtins.input', return_value='NO'), \
             patch.object(qa.subprocess, 'run') as migration:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(qa.main(), 2)
        migration.assert_not_called()

    def test_migration_uses_fixed_target_and_no_password_in_args(self):
        password = 'private@%:/ space'
        captured = {}
        def capture_migration(*args, **kwargs):
            captured['argv'] = list(args[0])
            captured['environment'] = dict(kwargs['env'])
            return SimpleNamespace(returncode=0)
        states = [
            {'public_objects': 0, 'other_schemas': 0, 'revisions': []},
            {'public_objects': 23, 'other_schemas': 0, 'revisions': ['d91a7c5e4b20']},
        ]
        with patch.object(qa, 'expected_heads', return_value=('d91a7c5e4b20',)), \
             patch.object(qa.getpass, 'getpass', return_value=password), \
             patch.object(qa, 'qa_state', side_effect=states), \
             patch('builtins.input', return_value='MIGRATE autopost_klcn_qa'), \
             patch.object(qa.subprocess, 'run', side_effect=capture_migration) as migration:
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(qa.main(), 0)
        self.assertNotIn(password, output.getvalue())
        migration.assert_called_once()
        self.assertNotIn(password, ' '.join(captured['argv']))
        self.assertEqual(captured['environment']['DATABASE_URL'], qa.QA_URL_NO_PASSWORD)
        self.assertEqual(captured['environment']['PGPASSWORD'], password)
        self.assertEqual(captured['environment']['PUBLISH_EXECUTION_ENABLED'], 'false')
        self.assertEqual(captured['environment']['PUBLISH_RUNTIME_ENABLED'], 'false')

    def test_already_at_head_is_read_only(self):
        with patch.object(qa, 'expected_heads', return_value=('d91a7c5e4b20',)), \
             patch.object(qa.getpass, 'getpass', return_value='private-password'), \
             patch.object(qa, 'qa_state', return_value={'public_objects':23,'other_schemas':0,'revisions':['d91a7c5e4b20']}), \
             patch.object(qa.subprocess, 'run') as migration:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(qa.main(), 0)
        migration.assert_not_called()


if __name__ == '__main__':
    unittest.main()
