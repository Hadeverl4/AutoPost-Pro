import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import local_stt, stt_preparation
from core.stt_language import LanguageDetectionError


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for name in ('a.mp4', 'b.mp4'):
            (self.root / name).write_bytes(b'video')
        self.uploads = patch.object(local_stt, 'UPLOADS_DIR', str(self.root))
        self.uploads.start()
        self.addCleanup(self.uploads.stop)

    def prepared(self):
        with patch.object(stt_preparation, 'detect_video_language', return_value={'language': 'en', 'language_probability': .99}):
            return stt_preparation.prepare_video('a.mp4')['preparation']

    def test_valid_result_is_reused_without_detection(self):
        token = self.prepared()
        with patch.object(local_stt, 'stt_status', return_value={'ready': True, 'backend': 'whisperps'}), patch.object(
            local_stt, '_audio_duration_seconds', return_value=10
        ), patch.object(local_stt, '_powershell_module_path', return_value=None), patch.object(
            local_stt, '_whisperps_manifest', return_value=None
        ), patch.object(local_stt, 'detect_video_language') as detect, patch('core.whisper_worker.transcribe') as transcribe:
            def write(model, video, output, **kwargs):
                self.assertEqual(kwargs['language'], 'en')
                output.write_text('English transcript', encoding='utf-8')
                return {}
            transcribe.side_effect = write
            self.assertEqual(local_stt.transcribe_video('a.mp4', preparation=token), 'English transcript')
            detect.assert_not_called()

    def test_tampered_wrong_file_expired_and_modified_rejected(self):
        token = self.prepared()
        for name, bad in [('a.mp4', token + '0'), ('b.mp4', token), ('a.mp4', 'invalid')]:
            with self.subTest(name=name, token_type=bad[-7:]), self.assertRaises(LanguageDetectionError):
                stt_preparation.verify_preparation(name, bad)
        with patch.object(stt_preparation.time, 'time', return_value=0), self.assertRaises(LanguageDetectionError):
            stt_preparation.verify_preparation('a.mp4', token)
        expired = stt_preparation.time.time() + stt_preparation._MAX_AGE_SECONDS + 2
        with patch.object(stt_preparation.time, 'time', return_value=expired), self.assertRaises(LanguageDetectionError):
            stt_preparation.verify_preparation('a.mp4', token)
        (self.root / 'a.mp4').write_bytes(b'replaced-video')
        with self.assertRaises(LanguageDetectionError):
            stt_preparation.verify_preparation('a.mp4', token)

    def test_change_during_detection_rejected(self):
        def changed(video):
            video.write_bytes(b'replaced')
            return {'language': 'en', 'language_probability': .99}
        with patch.object(stt_preparation, 'detect_video_language', side_effect=changed), self.assertRaises(LanguageDetectionError):
            stt_preparation.prepare_video('a.mp4')

    def test_traversal_never_reaches_detector(self):
        with patch.object(stt_preparation, 'detect_video_language') as detect:
            with self.assertRaises(ValueError):
                stt_preparation.prepare_video('../a.mp4')
            detect.assert_not_called()
