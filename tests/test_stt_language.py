import unittest
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch
from core import local_stt, stt_language

ROOT = Path(__file__).resolve().parents[1]

class SttLanguageTests(unittest.TestCase):
    def test_ps_entrypoints_use_request_language_without_translation(self):
        for name in ('whisperps_worker.ps1', 'whisperps_transcribe.ps1'):
            source = (ROOT / 'tools' / name).read_text(encoding='utf-8')
            self.assertNotIn("-Language 'vi'", source)
            self.assertIn('-Language $', source)
            self.assertIn('-Translate:$false', source)

    def test_mixed_batch_detects_each_video_for_both_backends(self):
        for backend in ('whisperps', 'whisper-cli'):
            with self.subTest(backend=backend), tempfile.TemporaryDirectory() as folder:
                uploads = Path(folder)
                languages = ['vi', 'en', 'ja', 'vi']
                names = [f'video{i}.mp4' for i in range(len(languages))]
                for name in names:
                    (uploads / name).touch()
                detections = [{'language': lang, 'language_probability': .95} for lang in languages]
                def worker(model, video, output, **kwargs):
                    output.write_text(kwargs['language'], encoding='utf-8')
                    return {}
                def command(args, **kwargs):
                    if '-otxt' in args:
                        Path(args[args.index('-of') + 1] + '.txt').write_text(args[args.index('-l') + 1], encoding='utf-8')
                with patch.object(local_stt, 'UPLOADS_DIR', str(uploads)), patch.object(
                    local_stt, 'stt_status', return_value={'ready': True, 'backend': backend}
                ), patch.object(local_stt, 'model_path', return_value=Path('model.bin')), patch.object(
                    local_stt, 'detect_video_language', side_effect=detections
                ) as detect, patch.object(local_stt, '_audio_duration_seconds', return_value=10), patch.object(
                    local_stt, '_powershell_module_path', return_value=None
                ), patch.object(local_stt, '_whisperps_manifest', return_value=None), patch(
                    'core.whisper_worker.transcribe', side_effect=worker
                ) as transcribe, patch.object(local_stt.subprocess, 'run', side_effect=command) as run, patch.dict(
                    local_stt.os.environ, {'WHISPER_CLI_PATH': 'whisper-cli', 'FFMPEG_PATH': 'ffmpeg'}
                ):
                    for name, language in zip(names, languages):
                        metrics = {}
                        self.assertEqual(local_stt.transcribe_video(name, metrics), language)
                        self.assertEqual(metrics['language'], language)
                    self.assertEqual(detect.call_count, len(names))
                    if backend == 'whisperps':
                        self.assertEqual([c.kwargs['language'] for c in transcribe.call_args_list], languages)
                    else:
                        calls = [c.args[0] for c in run.call_args_list if '-otxt' in c.args[0]]
                        self.assertEqual([c[c.index('-l') + 1] for c in calls], languages)
                        self.assertTrue(all('-tr' not in c and '--translate' not in c for c in calls))

    def test_detection_failure_never_transcribes(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / 'silent.mp4').touch()
            with patch.object(local_stt, 'UPLOADS_DIR', folder), patch.object(
                local_stt, 'stt_status', return_value={'ready': True, 'backend': 'whisperps'}
            ), patch.object(local_stt, 'detect_video_language', side_effect=stt_language.LanguageDetectionError('uncertain')), patch(
                'core.whisper_worker.transcribe'
            ) as worker:
                with self.assertRaises(stt_language.LanguageDetectionError):
                    local_stt.transcribe_video('silent.mp4')
                worker.assert_not_called()

    def test_detector_caches_model_but_not_language(self):
        with patch.object(stt_language, '_MODEL', None), patch.object(stt_language, '_MODEL_PATH', None), patch.object(
            stt_language, 'detector_ready', return_value=True
        ), patch.object(stt_language, '_load_detector', return_value=object()) as load, patch.object(
            stt_language, '_audio_sample', side_effect=['audio-vi', 'audio-en']
        ) as audio, patch.object(stt_language, '_identify', side_effect=[('vi', .9), ('en', .95)]) as identify:
            self.assertEqual(stt_language.detect_video_language('a.mp4')['language'], 'vi')
            self.assertEqual(stt_language.detect_video_language('b.mp4')['language'], 'en')
            load.assert_called_once()
            self.assertEqual(audio.call_count, 2)
            self.assertEqual([c.args[1] for c in identify.call_args_list], ['audio-vi', 'audio-en'])

    def test_no_speech_and_uncertain_detection_never_guess(self):
        import numpy as np
        audio = np.zeros(16000, dtype=np.float32)
        model = MagicMock()
        with patch('faster_whisper.vad.get_speech_timestamps', return_value=[]):
            with self.assertRaises(stt_language.LanguageDetectionError):
                stt_language._identify(model, audio)

            model.detect_language.assert_not_called()
        model.detect_language.return_value = ('vi', .2, [])
        with patch('faster_whisper.vad.get_speech_timestamps', return_value=[{'start': 0, 'end': 16000}]):
            with self.assertRaises(stt_language.LanguageDetectionError):
                stt_language._identify(model, audio)

    def test_missing_detector_never_loads_or_guesses(self):
        with patch.object(stt_language, 'detector_ready', return_value=False), patch.object(stt_language, '_load_detector') as load:
            with self.assertRaises(stt_language.LanguageDetectionError):
                stt_language.detect_video_language('test.mp4')
            load.assert_not_called()

if __name__ == '__main__':
    unittest.main()
