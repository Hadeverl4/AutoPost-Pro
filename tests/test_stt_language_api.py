"""Exercise actual route code without starting services or importing app side effects."""
import ast
import asyncio
import json
import subprocess
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

from starlette.responses import JSONResponse
from core.stt_language import LanguageDetectionError


class SttLanguageApiTests(unittest.TestCase):
    def route(self, transcribe):
        source = Path(__file__).resolve().parents[1] / 'main.py'
        tree = ast.parse(source.read_text(encoding='utf-8'))
        route = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == 'transcribe_local_video')
        route.decorator_list = []
        route.args.args[0].annotation = None
        namespace = dict(asyncio=asyncio, Path=Path, time=time, subprocess=subprocess,
                         JSONResponse=JSONResponse, LanguageDetectionError=LanguageDetectionError,
                         transcribe_video=transcribe, activity_emit=MagicMock())
        exec(compile(ast.Module(body=[route], type_ignores=[]), str(source), 'exec'), namespace)
        return namespace['transcribe_local_video']

    def test_detector_error_is_actionable(self):
        route = self.route(MagicMock(side_effect=LanguageDetectionError('Please prepare local detector')))
        response = asyncio.run(route(SimpleNamespace(filename='sample.mp4')))
        self.assertEqual(response.status_code, 503)
        self.assertEqual(json.loads(response.body)['error'], 'Please prepare local detector')

    def test_success_includes_per_video_language(self):
        def transcribe(filename, metrics):
            metrics.update(language='en', language_probability=.99)
            return 'Original English transcript'
        route = self.route(transcribe)
        response = asyncio.run(route(SimpleNamespace(filename='english.mp4')))
        self.assertEqual(response['transcript'], 'Original English transcript')
        self.assertEqual(response['timing']['language'], 'en')
        self.assertEqual(response['timing']['language_probability'], .99)

    def test_preparation_is_forwarded_for_verification(self):
        transcribe = MagicMock(return_value='English transcript')
        route = self.route(transcribe)
        asyncio.run(route(SimpleNamespace(filename='english.mp4', preparation='signed-result')))
        self.assertEqual(transcribe.call_args.kwargs, {'preparation': 'signed-result'})

    def prepare_route(self):
        source = Path(__file__).resolve().parents[1] / 'main.py'
        tree = ast.parse(source.read_text(encoding='utf-8'))
        route = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == 'prepare_local_video')
        route.decorator_list = []
        route.args.args[0].annotation = None
        namespace = dict(asyncio=asyncio, Path=Path, JSONResponse=JSONResponse,
                         LanguageDetectionError=LanguageDetectionError, activity_emit=MagicMock())
        exec(compile(ast.Module(body=[route], type_ignores=[]), str(source), 'exec'), namespace)
        return namespace['prepare_local_video']

    def test_prepare_returns_language_and_proof_without_transcribing(self):
        from unittest.mock import patch
        with patch('core.stt_preparation.prepare_video', return_value={'language': 'vi', 'preparation': 'proof'}), patch('core.whisper_worker.transcribe') as gpu:
            response = asyncio.run(self.prepare_route()(SimpleNamespace(filename='vi.mp4')))
            self.assertEqual(response, {'success': True, 'language': 'vi', 'preparation': 'proof'})
            gpu.assert_not_called()

    def test_prepare_reports_invalid_file_and_detection_failure(self):
        from unittest.mock import patch
        for error, status in [(ValueError('invalid'), 400), (LanguageDetectionError('uncertain'), 503)]:
            with self.subTest(status=status), patch('core.stt_preparation.prepare_video', side_effect=error):
                response = asyncio.run(self.prepare_route()(SimpleNamespace(filename='bad.mp4')))
                self.assertEqual(response.status_code, status)
