import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import prompt_library


class PromptLibraryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'core/prompt_library.json'
        self.patch = patch.object(prompt_library, 'STORE', self.path)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def test_library_and_channel_drafts_survive_new_process(self):
        state = prompt_library.save_prompts({'library': [{'id': 'one', 'name': 'Nội dung Việt', 'text': 'English and tiếng Việt', 'locked': True}],
                                             'profiles': {'channel1': {'text': 'Draft 1', 'selected': 'one', 'name': 'Nội dung Việt', 'locked': True}}})
        prompt_library.save_prompts({'profiles': {'channel2': {'text': 'Draft 2'}}})
        result = subprocess.run([sys.executable, '-X', 'utf8', '-c',
            'import json,sys; from pathlib import Path; from core import prompt_library as p; p.STORE=Path(sys.argv[1]); print(json.dumps(p.load_prompts()))', str(self.path)],
            capture_output=True, text=True, check=True)
        stored = json.loads(result.stdout)
        self.assertEqual(stored['library'], state['library'])
        self.assertTrue(stored['profiles']['channel1']['locked'])
        self.assertEqual(stored['profiles']['channel2']['text'], 'Draft 2')

    def test_invalid_payload_does_not_change_saved_data(self):
        prompt_library.save_prompts({'profiles': {'channel': {'text': 'original'}}})
        before = self.path.read_bytes()
        invalid = [{'library': [{'id': 'x', 'name': '', 'text': 'a'}]}, {'profiles': {'x': {'locked': 'true'}}},
                   {'library': [{'id': 'x', 'name': 'a', 'text': 'a'}] * 2}, {'unknown': []},
                   {'profiles': {'x': {'text': 'x' * 100001}}}]
        for value in invalid:
            with self.subTest(value=list(value)), self.assertRaises(ValueError):
                prompt_library.save_prompts(value)
            self.assertEqual(self.path.read_bytes(), before)

    def test_corrupt_store_is_preserved(self):
        self.path.parent.mkdir()
        self.path.write_text('{broken', encoding='utf-8')
        with self.assertRaises(RuntimeError):
            prompt_library.save_prompts({'library': []})
        self.assertEqual(self.path.read_text(encoding='utf-8'), '{broken')

    def test_failed_atomic_replace_preserves_original(self):
        prompt_library.save_prompts({'library': []})
        original = self.path.read_bytes()
        with patch.object(prompt_library.os, 'replace', side_effect=OSError('locked')), self.assertRaises(OSError):
            prompt_library.save_prompts({'profiles': {'c': {'text': 'new'}}})
        self.assertEqual(self.path.read_bytes(), original)
        self.assertFalse(self.path.with_suffix('.tmp').exists())
