import ast
import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from starlette.responses import JSONResponse
from core import prompt_library


class PromptApiTests(unittest.TestCase):
    def route(self, name):
        source = Path(__file__).resolve().parents[1] / 'main.py'
        route = next(node for node in ast.parse(source.read_text(encoding='utf-8')).body
                     if isinstance(node, ast.AsyncFunctionDef) and node.name == name)
        names = {n.id for n in ast.walk(route.decorator_list[0]) if isinstance(n, ast.Name)}
        self.assertIn('allow_guest_tool_or_require_permissions', names)
        self.assertIn('CONTENT_READ' if name.startswith('get_') else 'CONTENT_WRITE', names)
        route.decorator_list = []
        namespace = dict(asyncio=asyncio, JSONResponse=JSONResponse)
        exec(compile(ast.Module(body=[route], type_ignores=[]), str(source), 'exec'), namespace)
        return namespace[name]

    def test_post_and_get_preserve_unicode_and_drafts(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(prompt_library, 'STORE', Path(folder)/'prompts.json'):
            post = self.route('update_prompt_library')
            saved = asyncio.run(post({'library': [{'id':'vi','name':'Tiếng Việt','text':'Nội dung gốc'}],
                                      'profiles': {'channel': {'text':'Draft', 'selected':'vi', 'locked':True}}}))
            read = asyncio.run(self.route('get_prompt_library')())
            self.assertTrue(saved['success'])
            self.assertEqual(read['library'][0]['name'], 'Tiếng Việt')
            self.assertTrue(read['profiles']['channel']['locked'])

    def test_invalid_write_and_disk_errors_are_reported(self):
        post = self.route('update_prompt_library')
        with patch.object(prompt_library, 'save_prompts', side_effect=ValueError('invalid')):
            self.assertEqual(asyncio.run(post({})).status_code, 400)
        with patch.object(prompt_library, 'save_prompts', side_effect=OSError('private path')):
            response=asyncio.run(post({}))
            self.assertEqual(response.status_code, 500)
            self.assertNotIn('private path', json.loads(response.body)['error'])

    def test_failed_load_returns_error_instead_of_empty_library(self):
        with patch.object(prompt_library, 'load_prompts', side_effect=RuntimeError('Store unavailable')):
            response=asyncio.run(self.route('get_prompt_library')())
            self.assertEqual(response.status_code, 500)
