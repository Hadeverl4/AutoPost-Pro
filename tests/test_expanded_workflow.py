import json
import tempfile
import uuid
import sys
import unittest
from types import SimpleNamespace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import select
from core import workspace_accounts as store
from core.video_compatibility import normalize_metadata, assess, inspect_video
from core.publishing.scheduler import create_schedule, dispatch_due_schedules
from core.db.models import PublishTask
from tests.test_publishing_runtime import PublishingRuntimeFixture
from core import workspace_router


def metadata(duration=60,width=1080,height=1920,rotation=0,audio=True):
    return normalize_metadata({"streams":[{"codec_type":"video","width":width,"height":height,
        "codec_name":"h264","duration":duration,"side_data_list":[{"rotation":rotation}]}]+([{"codec_type":"audio"}] if audio else [])})


class MediaRulesTests(unittest.TestCase):
    def test_ollama_pull_distinguishes_missing_local_service(self):
        import asyncio
        import requests
        from fastapi import HTTPException
        from core.models import AISettingsRequest
        from main import pull_local_ai_model

        with patch("core.ollama_local.runtime_address", return_value="http://127.0.0.1:11434"), \
                patch.object(requests.Session, "post", side_effect=requests.ConnectionError), \
                self.assertRaises(HTTPException) as raised:
            asyncio.run(pull_local_ai_model(AISettingsRequest(local_model="qwen2.5:1.5b")))
        self.assertEqual(raised.exception.status_code, 503)
        self.assertEqual(raised.exception.detail["code"], "OLLAMA_UNAVAILABLE")

    def test_ollama_pull_applies_model_and_keeps_existing_gemini_settings(self):
        import asyncio
        from core import ai_settings
        from core.models import AISettingsRequest
        from main import pull_local_ai_model

        with tempfile.TemporaryDirectory() as folder, \
                patch.object(ai_settings, "SETTINGS_PATH", str(Path(folder) / "ai.json")):
            ai_settings.save_ai_settings("key-for-test", "gemini-for-test")
            request = AISettingsRequest(local_model="qwen2.5:7b")
            with patch("core.ollama_local.pull_model", side_effect=ValueError("download failed")):
                from fastapi import HTTPException
                with self.assertRaises(HTTPException):
                    asyncio.run(pull_local_ai_model(request))
            self.assertEqual(ai_settings.load_ai_settings()["provider"], "gemini")
            with patch("core.ollama_local.pull_model") as download:
                saved = asyncio.run(pull_local_ai_model(request))
            download.assert_called_once_with("qwen2.5:7b")
            self.assertEqual(saved["provider"], "ollama")
            self.assertEqual(saved["local_model"], "qwen2.5:7b")
            self.assertEqual(ai_settings.load_ai_settings()["model"], "gemini-for-test")
            self.assertEqual(ai_settings.load_ai_settings()["api_key"], "key-for-test")

    def test_standalone_ollama_is_verified_before_installation(self):
        import hashlib
        import io
        import zipfile
        from core import ollama_runtime

        zip_bytes = io.BytesIO()
        with zipfile.ZipFile(zip_bytes, "w") as archive:
            archive.writestr("ollama.exe", b"fixture")
        bundle = zip_bytes.getvalue()
        with tempfile.TemporaryDirectory() as folder, patch("core.ollama_runtime.requests.get") as get:
            executable = Path(folder) / "release" / "ollama.exe"
            get.return_value.__enter__.return_value.iter_content.return_value = [bundle]
            with self.assertRaisesRegex(ValueError, "Không xác minh"):
                ollama_runtime._install(executable, ("ollama.zip", "bad-checksum"))
            self.assertFalse(executable.exists())
            ollama_runtime._install(executable, ("ollama.zip", hashlib.sha256(bundle).hexdigest()))
            self.assertEqual(executable.read_bytes(), b"fixture")

    def test_remove_local_model_only_clears_matching_selection_and_keeps_local_mode(self):
        import asyncio
        import requests
        from fastapi import HTTPException
        from core import ai_settings
        from core.ai_service import AIGenerationError, generate_content_with_metrics
        from core.models import AISettingsRequest, VideoData
        from main import delete_local_ai_model

        with tempfile.TemporaryDirectory() as folder, \
                patch.object(ai_settings, "SETTINGS_PATH", str(Path(folder) / "ai.json")), \
                patch("core.ollama_local.runtime_address", return_value="http://127.0.0.1:11434"), \
                patch.object(requests.Session, "delete") as delete:
            ai_settings.save_ai_settings("key-for-test", "gemini-for-test", "ollama", "qwen2.5:1.5b")
            response = delete.return_value.__enter__.return_value
            response.status_code = 200
            other = asyncio.run(delete_local_ai_model(AISettingsRequest(local_model="qwen2.5:7b")))
            self.assertEqual(other["local_model"], "qwen2.5:1.5b")
            delete.assert_called_once_with("http://127.0.0.1:11434/api/delete",
                                           json={"model":"qwen2.5:7b"}, timeout=15, allow_redirects=False)

            request = AISettingsRequest(local_model="qwen2.5:1.5b")
            response.status_code = 500
            with self.assertRaises(HTTPException):
                asyncio.run(delete_local_ai_model(request))
            self.assertEqual(ai_settings.load_ai_settings()["local_model"], "qwen2.5:1.5b")

            response.status_code = 200
            saved = asyncio.run(delete_local_ai_model(request))
            self.assertEqual(saved["provider"], "ollama")
            self.assertEqual(saved["local_model"], "")
            self.assertFalse(saved["configured"])
            self.assertTrue(saved["gemini_configured"])
            with self.assertRaises(AIGenerationError) as error:
                generate_content_with_metrics(VideoData(filename="clip.mp4"), "Viết mô tả", ai_settings=saved)
            self.assertEqual(error.exception.error_code, "LOCAL_MODEL_REQUIRED")

    def test_ollama_prepares_a_managed_runtime_only_for_download(self):
        from core import ollama_runtime

        with tempfile.TemporaryDirectory() as folder:
            executable = Path(folder) / "ollama.exe"
            release = ("ollama.zip", "sha256")
            with patch.object(ollama_runtime, "_process", None), \
                    patch.object(ollama_runtime, "_managed_executable", return_value=(executable, release)), \
                    patch.object(ollama_runtime, "_available", return_value=False), \
                    patch.object(ollama_runtime, "_installed_executable", return_value=None), \
                    patch.object(ollama_runtime, "_install", side_effect=lambda path, _: path.touch()) as install, \
                    patch.object(ollama_runtime, "_start", return_value="http://127.0.0.1:31434") as start:
                with self.assertRaises(ollama_runtime.OllamaUnavailable):
                    ollama_runtime.runtime_address()
                install.assert_not_called()
                self.assertEqual(ollama_runtime.runtime_address(install=True), "http://127.0.0.1:31434")
                install.assert_called_once_with(executable, release)
                start.assert_called_once_with(executable, managed=True)
                self.assertEqual(ollama_runtime.runtime_address(), "http://127.0.0.1:31434")
                self.assertEqual(install.call_count, 1)

    def test_ollama_generation_uses_local_stream_without_gemini_key(self):
        from core.ai_service import generate_content_with_metrics
        from core.models import SocialContent, VideoData

        content = {name: {"title":"Chào bạn", "description":"Mô tả"} for name in SocialContent.model_fields}
        payload = json.dumps(content)
        with patch("core.ollama_local.request_model", return_value=(
            row for row in (
                {"message":{"content":payload[:20]}},
                {"message":{"content":payload[20:]}, "done":True},
            )
        )) as request_model:
            result = generate_content_with_metrics(
                VideoData(filename="clip.mp4", script="Kịch bản"), "Viết bằng tiếng Anh và giữ hashtag ở cuối.",
                ai_settings={"provider":"ollama", "local_model":"qwen2.5:1.5b"},
            )
        self.assertEqual(result.content.youtube.title, "Chào bạn")
        self.assertEqual(request_model.call_args.args, ("chat", "qwen2.5:1.5b"))
        prompt = request_model.call_args.kwargs["messages"][-1]["content"]
        self.assertIn("YÊU CẦU VIẾT:\nViết bằng tiếng Anh và giữ hashtag ở cuối.", prompt)
        self.assertIn("DỮ LIỆU KỊCH BẢN (chỉ dùng làm nguồn):\nKịch bản", prompt)
        self.assertLess(prompt.index("Kịch bản"), prompt.index("YÊU CẦU VIẾT"))

    def test_ollama_rewrites_copied_descriptions_or_rejects_them_after_retry(self):
        from core.ai_service import AIGenerationError, generate_content_with_metrics
        from core.models import SocialContent, VideoData

        script = "Bếp nhỏ nhưng vẫn đủ chỗ cho hũ muối và các loại gia vị bạn dùng hằng ngày."
        caption = "Organize a compact kitchen with a few practical storage upgrades. #SmallKitchen #Home"
        template = "Write in English. Put exactly one hashtag on the final line. Use no hashtag in the title.\n{video_script}"
        settings = {"provider":"ollama","local_model":"qwen2.5:1.5b"}
        video = VideoData(filename="clip.mp4", script=script)

        def completion(description):
            content = {platform: {"title":"Kitchen storage #SmallKitchen","description":caption}
                       for platform in SocialContent.model_fields}
            content["youtube"]["description"] = description
            yield {"message":{"content":json.dumps(content)}, "done":True}

        with patch("core.ollama_local.request_model", side_effect=[
            completion(script + " #Kitchen"), completion(caption),
        ]) as request:
            generated = generate_content_with_metrics(video, template, ai_settings=settings)
        self.assertEqual(generated.attempt_count, 2)
        self.assertEqual(generated.content.youtube.description,
                         "Organize a compact kitchen with a few practical storage upgrades.\n\n#SmallKitchen")
        self.assertEqual(generated.content.youtube.title, "Kitchen storage")
        first, second = (call.kwargs["messages"][-1]["content"] for call in request.call_args_list)
        self.assertIn("Write in English. Put exactly one hashtag on the final line.", first)
        self.assertEqual(first.count(script), 1)
        self.assertIn("THỬ LẠI: Mô tả còn chép kịch bản ở youtube", second)

        with patch("core.ollama_local.request_model", side_effect=[completion(script), completion(script)]):
            with self.assertRaises(AIGenerationError) as error:
                generate_content_with_metrics(video, template, ai_settings=settings)
        self.assertEqual(error.exception.error_code, "LOCAL_OUTPUT_QUALITY")
        self.assertEqual(error.exception.attempt_count, 2)

    def test_ollama_hashtag_rule_can_target_only_one_platform(self):
        from core.ai_service import _format_local_hashtags
        from core.models import SocialContent

        original = SocialContent.model_validate({
            platform: {"title":"Kitchen storage", "description":"Make more counter space."}
            for platform in SocialContent.model_fields
        })
        adjusted = _format_local_hashtags(original, "Threads: put exactly one hashtag on the final line.")
        self.assertEqual(adjusted.threads.description, "Make more counter space.\n\n#KitchenStorage")
        self.assertEqual(adjusted.youtube, original.youtube)

    def test_publish_receipt_ignores_stale_and_ambiguous_browser_text(self):
        from engines.publish_receipt import read_receipt

        before = {"post was published"}
        with patch("engines.publish_receipt.notices", return_value=before | {"schedule post", "posts"}):
            self.assertEqual(read_receipt(None, before, True, timeout=0), "submitted_unverified")
        with patch("engines.publish_receipt.notices", return_value=before | {"your reel has been scheduled"}):
            self.assertEqual(read_receipt(None, before, True, timeout=0), "scheduled")
        with patch("engines.publish_receipt.notices", return_value={"không thể đăng video", "video đã đăng"}):
            with self.assertRaisesRegex(ValueError, "không thể đăng"):
                read_receipt(None, set(), False, timeout=0)

    def setUp(self):
        # Thumbnail tests must never write cache files into the app data folder or repository.
        from core import video_compatibility
        cache=tempfile.TemporaryDirectory();self.addCleanup(cache.cleanup)
        self.thumbnail_cache=Path(cache.name)
        patcher=patch.object(video_compatibility,'_thumbnail_cache_dir',return_value=self.thumbnail_cache)
        patcher.start();self.addCleanup(patcher.stop)
        for cached in (video_compatibility._thumbnail,video_compatibility._inspect_cached):
            cached.cache_clear();self.addCleanup(cached.cache_clear)

    def test_metadata_cache_survives_restart_and_returns_private_copies(self):
        import av
        from core import video_compatibility
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'clip.mp4'
            with av.open(str(path),'w') as output:
                stream=output.add_stream('mpeg4',rate=1);stream.width,stream.height,stream.pix_fmt=320,180,'yuv420p'
                frame=av.VideoFrame(320,180,'yuv420p')
                for plane in frame.planes:plane.update(bytes(plane.buffer_size))
                for packet in [*stream.encode(frame),*stream.encode()]:output.mux(packet)
            first=video_compatibility.inspect_video(path)
            self.assertEqual(first['status'],'ready')
            first['width']=1  # Editing one result must not leak into the next caller.
            video_compatibility._inspect_cached.cache_clear()  # Simulates an app restart.
            with patch.object(video_compatibility,'_probe_video',side_effect=AssertionError('probed again')):
                again=video_compatibility.inspect_video(path)
            self.assertEqual(again['width'],320)
            with patch.object(video_compatibility,'_probe_video',return_value={'status':'unknown','reason':'busy'}):
                self.assertEqual(video_compatibility.inspect_video(Path(directory)/'other.mp4')['status'],'invalid')
                other=Path(directory)/'other.mp4';other.write_bytes(b'x')
                self.assertEqual(video_compatibility.inspect_video(other)['status'],'unknown')
            self.assertEqual(len(list(self.thumbnail_cache.glob('*.json'))),1)  # 'unknown' is not persisted.

    def test_thumbnail_disk_cache_survives_restart_and_tracks_file_changes(self):
        import av
        from core import video_compatibility
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'clip.mp4'
            def write(level):
                with av.open(str(path),'w') as output:
                    stream=output.add_stream('mpeg4',rate=1);stream.width,stream.height,stream.pix_fmt=320,180,'yuv420p'
                    frame=av.VideoFrame(320,180,'yuv420p')
                    for plane in frame.planes:plane.update(bytes([level])*plane.buffer_size)
                    for packet in [*stream.encode(frame),*stream.encode()]:output.mux(packet)
            write(40)
            first=video_compatibility.video_thumbnail(path,max_edge=360)
            self.assertEqual(len(list(self.thumbnail_cache.glob('*.jpg'))),1)
            video_compatibility._thumbnail.cache_clear()  # Simulates an app restart.
            with patch.object(video_compatibility,'_encode_thumbnail',side_effect=AssertionError('decoded again')):
                self.assertEqual(video_compatibility.video_thumbnail(path,max_edge=360),first)
            self.assertNotEqual(video_compatibility.video_thumbnail(path,max_edge=200),first)
            write(200)  # Replacing the video changes size/mtime, so the old preview is not reused.
            video_compatibility._thumbnail.cache_clear()
            self.assertIsNotNone(video_compatibility.video_thumbnail(path,max_edge=360))
            self.assertEqual(len(list(self.thumbnail_cache.glob('*.jpg'))),3)
            self.assertEqual(list(self.thumbnail_cache.glob('*.tmp')),[])
            with patch.object(video_compatibility,'_thumbnail_cache_dir',return_value=Path(directory)/'clip.mp4'/'blocked'):
                video_compatibility._thumbnail.cache_clear()
                self.assertTrue(video_compatibility.video_thumbnail(path,max_edge=360).startswith('data:image/jpeg;base64,'))

    def test_thumbnail_preserves_detail_and_aspect_without_upscaling(self):
        import av
        import base64
        import io
        from core.video_compatibility import video_thumbnail
        with tempfile.TemporaryDirectory() as directory:
            for width,height,expected in [(1920,1080,(1920,1080)),(1080,1920,(1080,1920)),(2560,1440,(1920,1080)),(320,180,(320,180))]:
                path=Path(directory)/f'{width}x{height}.mp4'
                with av.open(str(path),'w') as output:
                    stream=output.add_stream('mpeg4',rate=1)
                    stream.width,stream.height,stream.pix_fmt=width,height,'yuv420p'
                    frame=av.VideoFrame(width,height,'yuv420p')
                    for plane in frame.planes:plane.update(bytes(plane.buffer_size))
                    for packet in [*stream.encode(frame),*stream.encode()]:output.mux(packet)
                encoded=video_thumbnail(path)
                self.assertIsNotNone(encoded)
                with av.open(io.BytesIO(base64.b64decode(encoded.split(',',1)[1]))) as image:
                    decoded=next(image.decode(video=0))
                    self.assertEqual((decoded.width,decoded.height),expected)
                with patch.object(workspace_router,'UPLOADS_DIR',Path(directory)):
                    grid=workspace_router.command('fixture-owner','inspect',{'filename':path.name,'include_thumbnail':True,'thumbnail_variant':'grid'})
                with av.open(io.BytesIO(base64.b64decode(grid['thumbnail'].split(',',1)[1]))) as image:
                    decoded=next(image.decode(video=0))
                    self.assertEqual(max(decoded.width,decoded.height),min(workspace_router.GRID_THUMBNAIL_EDGE,max(width,height)))
                    self.assertAlmostEqual(decoded.width/decoded.height,width/height,places=2)

    def test_inspects_generated_local_video_with_pyav(self):
        try:
            import av
        except ImportError:
            self.skipTest('PyAV unavailable; metadata parser tests still run')
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'landscape.mp4'
            with av.open(str(path),'w') as output:
                stream=output.add_stream('mpeg4',rate=24);stream.width=320;stream.height=180;stream.pix_fmt='yuv420p'
                for _ in range(24):
                    frame=av.VideoFrame(320,180,'yuv420p')
                    for plane in frame.planes:plane.update(bytes(plane.buffer_size))
                    for packet in stream.encode(frame):output.mux(packet)
                for packet in stream.encode():output.mux(packet)
            from core.video_compatibility import video_thumbnail
            thumb=video_thumbnail(path)
            self.assertTrue(thumb.startswith('data:image/jpeg;base64,'))
            self.assertLess(len(thumb),100000)
            self.assertEqual(video_thumbnail(path),thumb)
            with patch.object(workspace_router,'UPLOADS_DIR',Path(directory)):
                read=workspace_router.command('fixture-owner','inspect',{'filename':path.name,'include_thumbnail':True})
                self.assertEqual(read['thumbnail'],thumb)
                self.assertNotIn('thumbnail',workspace_router.command('fixture-owner','inspect',{'filename':path.name}))
            self.assertIsNone(video_thumbnail(Path(directory)/'missing.mp4'))
            result=inspect_video(path)
            self.assertEqual(result['status'],'ready');self.assertEqual(result['orientation'],'horizontal')
            self.assertAlmostEqual(result['duration_seconds'],1,places=1);self.assertFalse(result['has_audio'])

    def test_rotation_and_square(self):
        self.assertEqual(metadata(width=1920,height=1080,rotation=-90)["orientation"],"vertical")
        self.assertEqual(metadata(width=100,height=100)["aspect_ratio"],"1:1")

    def test_short_boundary_and_silent_video(self):
        self.assertEqual(assess(metadata(180),"youtube","youtube_shorts")["status"],"passed")
        self.assertEqual(assess(metadata(180.001),"youtube","youtube_shorts")["status"],"blocked")
        self.assertEqual(assess(metadata(width=1920,height=1080),"youtube","youtube_shorts")["status"],"blocked")
        self.assertEqual(assess(metadata(audio=False),"youtube","youtube_shorts")["status"],"warning")

    def test_unknown_not_success_and_no_stale_facebook_90_second_cap(self):
        self.assertEqual(assess(metadata(300),"facebook","facebook_reel")["status"],"unknown")
        self.assertEqual(assess({"status":"unknown"},"youtube","youtube_shorts")["status"],"unknown")
        self.assertEqual(assess(metadata(),"facebook","youtube_shorts")["status"],"blocked")

    def test_invalid_and_non_square_pixels(self):
        self.assertEqual(normalize_metadata({"streams":[]})["status"],"invalid")
        self.assertEqual(metadata(float('nan'))["status"],"unknown")
        value=normalize_metadata({"streams":[{"codec_type":"video","width":720,"height":576,"duration":40,"sample_aspect_ratio":"16:15"}]})
        self.assertEqual(value['width'],768)


class AccountTargetTests(unittest.TestCase):
    def test_login_opens_only_the_selected_platform_in_its_profile(self):
        import browser_setup

        account = {"id": "tiktok", "platform": "tiktok", "profile": "qa-tiktok"}
        with patch.object(store, "account", return_value=account), patch.object(
            store, "accounts", return_value=[]
        ), patch.object(store, "begin_account_login"), patch.object(store, "finish_account_login", return_value=[]), patch(
            "core.account_identity.capture_connection", return_value={"handle":"@test"}
        ), patch.object(browser_setup, "profile_path", return_value="qa-session") as profile_path, patch.object(
            browser_setup, "sync_playwright"
        ) as playwright:
            chromium = playwright.return_value.__enter__.return_value.chromium
            context = chromium.launch_persistent_context.return_value
            page = context.pages.__getitem__.return_value
            workspace_router.command("owner", "login_account", {"id": "tiktok"})
            profile_path.assert_called_once_with("qa-tiktok")
            self.assertEqual(chromium.launch_persistent_context.call_args.kwargs["user_data_dir"], "qa-session")
            page.goto.assert_called_once_with(browser_setup.PLATFORM_SETUP_URLS["tiktok"], wait_until="domcontentloaded", timeout=45000)
            context.new_page.assert_not_called()
            context.close.assert_called_once()

    def test_detected_identity_stays_unconfirmed_and_manual_name_is_preserved(self):
        item = store.add_account(self.owner, "tiktok")[-1]
        store.begin_account_login(self.owner, item["id"])
        items = store.finish_account_login(self.owner, item["id"], {"display_name":"Bếp Nhà An","handle":"@bepnhaan"})
        detected = next(value for value in items if value['id'] == item['id'])
        self.assertEqual(detected['name'],'Bếp Nhà An')
        self.assertEqual(detected['identity_hint'],'@bepnhaan')
        self.assertEqual(detected['session_status'],'unverified')
        store.update_account(self.owner,item['id'],name='Kênh bán hàng')
        store.begin_account_login(self.owner,item['id'])
        detected = store.finish_account_login(self.owner,item['id'],{'display_name':'Tên mới','handle':'@new'})[-1]
        self.assertEqual(detected['name'],'Kênh bán hàng')
        self.assertEqual(detected['detected_name'],'Tên mới')

    def test_manual_name_from_connection_panel_confirms_without_claiming_identity(self):
        item = store.add_account(self.owner, 'facebook')[-1]
        store.begin_account_login(self.owner, item['id'])
        with patch.object(store,'data_path',return_value=str(self.root)):
            items = store.finish_account_login(self.owner, item['id'], {'display_name':'Bếp Nhà An','manual':True,'profile_url':'https://www.facebook.com/bepnhaan'}, auto_confirm=True)
        value = next(row for row in items if row['id']==item['id'])
        self.assertEqual((value['name'],value['name_source'],value['identity_status'],value['session_status']),('Bếp Nhà An','manual','manual','user_confirmed'))
        self.assertEqual((value['detected_name'],value['detected_handle'],value['identity_hint']),('','',''))
        self.assertEqual(value['profile_url'],'https://www.facebook.com/bepnhaan')
        # A typed name never blocks or merges accounts.
        self.assertIsNone(store._detected_identity(store.account(self.owner,item['id'])))

    def test_failed_detection_does_not_keep_old_handle_or_confirmation(self):
        item = self.items[0]
        store.begin_account_login(self.owner,item['id'])
        store.finish_account_login(self.owner,item['id'],{})
        value = store.account(self.owner,item['id'])
        self.assertEqual(value['session_status'],'unverified')
        self.assertEqual(value['identity_hint'],'')
        self.assertEqual(value['identity_status'],'manual_required')
        with patch.object(store,'data_path',return_value=str(self.root)), self.assertRaises(ValueError):
            store.update_account(self.owner,item['id'],confirm=True)

    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.patch=patch.object(store,'ROOT',self.root/'accounts');self.patch.start()
        self.addCleanup(self.patch.stop);self.addCleanup(self.temp.cleanup)
        self.file=self.root/'clip.mp4';self.file.write_bytes(b'fixture')
        self.owner='owner-one'
        for name in ['Channel A','Channel B']:store.add_account(self.owner,'youtube',name)
        items=store.accounts(self.owner,True)
        for item in items:item['session_status']='user_confirmed'
        with store.LOCK:store._save(self.owner,items)
        self.items=items
        self.content={key:{'title':'Title','description':'Description'} for key in ['youtube','tiktok','facebook','instagram','x','threads']}

    def payload(self):
        return [{'filename':'clip.mp4','content':self.content,'targets':[
            {'account_id':item['id'],'post_type':'youtube_shorts','scheduled_for':(datetime.now(timezone.utc)+timedelta(hours=2+i)).isoformat(),'timezone':'Asia/Ho_Chi_Minh'}
            for i,item in enumerate(self.items)]}]

    def test_account_owner_isolation_and_unique_profiles(self):
        self.assertEqual(store.accounts('someone-else'),[])
        self.assertNotEqual(self.items[0]['profile'],self.items[1]['profile'])
        self.assertNotIn('profile',store.accounts(self.owner)[0])
        with self.assertRaises(ValueError):store.account('someone-else',self.items[0]['id'])

    def test_groups_persist_order_without_copying_accounts_and_are_owner_scoped(self):
        ids = [item['id'] for item in reversed(self.items)]
        data = workspace_router.command(self.owner, 'save_group', {'name':'Nhóm nấu ăn','account_ids':ids})
        group = data['groups'][0]
        self.assertEqual(store.groups(self.owner)[0]['account_ids'], ids)
        self.assertEqual(len(store.accounts(self.owner)), 2)
        self.assertEqual(store.groups('other'), [])
        for payload in ({'name':'Invalid','account_ids':[ids[0],ids[0]]},
                        {'name':'Foreign','account_ids':['not-owned']},
                        {'name':'Empty','account_ids':[]}):
            with self.assertRaises(ValueError):workspace_router.command(self.owner,'save_group',payload)
        with self.assertRaises(ValueError):store.delete_group('other', group['id'])
        store.save_group(self.owner,'Đã đổi',list(reversed(ids)),group['id'])
        self.assertEqual(store.groups(self.owner)[0]['name'],'Đã đổi')
        self.assertEqual(store.delete_group(self.owner,group['id']),[])
        self.assertEqual(len(store.accounts(self.owner)),2)

    def test_batch_settings_persist_owned_targets_and_empty_overrides(self):
        self.assertIsNone(store.batch_settings(self.owner))
        rows=self.payload()[0]['targets']
        value={'targets':rows,'spacing':2,'start_at':'2026-12-10T09:00','timezone':'Asia/Bangkok','overrides':['clip.mp4']}
        saved=workspace_router.command(self.owner,'save_batch_settings',value)['settings']
        self.assertEqual(workspace_router.command(self.owner,'batch_settings',{})['settings'],saved)
        self.assertIsNone(store.batch_settings('other'))
        self.assertEqual(store.target_drafts(self.owner),{})  # Settings do not overwrite schedules implicitly.
        with self.assertRaises(ValueError):store.save_batch_settings('other',value)
        for invalid in ({**value,'spacing':True},{**value,'spacing':1.5},{**value,'spacing':366},
                        {**value,'overrides':['../foreign.mp4']},{**value,'targets':[rows[0],rows[0]]}):
            with self.assertRaises(ValueError):store.save_batch_settings(self.owner,invalid)
        self.assertEqual(store.batch_settings(self.owner),saved)
        empty=store.save_batch_settings(self.owner,{**value,'targets':[],'overrides':['clip.mp4']})
        self.assertEqual(empty['targets'],[])
        self.assertEqual(empty['overrides'],['clip.mp4'])

    def test_same_detected_channel_cannot_be_confirmed_twice(self):
        for item in self.items:
            store.finish_account_login(self.owner,item['id'],{'display_name':'Same','channel_id':'UC-same','handle':'@same'})
        store.update_account(self.owner,self.items[1]['id'],name='Different alias')
        with patch.object(store,'data_path',return_value=str(self.root)):
            with self.assertRaisesRegex(ValueError,'đã kết nối'):
                store.update_account(self.owner,self.items[1]['id'],confirm=True)
        # Matching names alone must not block different channels.
        store.finish_account_login(self.owner,self.items[1]['id'],{'display_name':'Same','channel_id':'UC-other','handle':'@other'})
        with patch.object(store,'data_path',return_value=str(self.root)):
            store.update_account(self.owner,self.items[1]['id'],confirm=True)

    def test_auto_capture_saves_ready_without_manual_confirmation_and_rejects_duplicate(self):
        first,second=self.items
        with patch.object(store,'data_path',return_value=str(self.root)):
            store.begin_account_login(self.owner,first['id'])
            result=store.finish_account_login(self.owner,first['id'],{'display_name':'Captured channel','channel_id':'UC-captured','handle':'@captured'},auto_confirm=True)
            ready=next(item for item in result if item['id']==first['id'])
            self.assertEqual(ready['session_status'],'user_confirmed');self.assertEqual(ready['name'],'Captured channel')
            store.begin_account_login(self.owner,second['id'])
            with self.assertRaisesRegex(ValueError,'đã có'):
                store.finish_account_login(self.owner,second['id'],{'display_name':'Same channel','channel_id':'UC-captured'},auto_confirm=True)
            self.assertEqual(store.account(self.owner,second['id'])['session_status'],'unverified')
            store.finish_account_login(self.owner,second['id'],{},auto_confirm=True)
            self.assertEqual(store.account(self.owner,second['id'])['identity_status'],'detection_failed')

    def test_delete_connection_removes_all_destination_references_without_deleting_browser_files(self):
        first,second=self.items;rows=self.payload()[0]['targets']
        store.save_targets(self.owner,'clip.mp4',rows)
        store.save_batch_settings(self.owner,{'targets':rows,'route_groups':[{'id':'route','name':'Other video','files':['clip.mp4']}]})
        store.save_group(self.owner,'Preset',[first['id'],second['id']])
        marker=self.root/first['profile'];marker.mkdir();(marker/'keep.txt').write_text('session fixture')
        with self.assertRaises(ValueError):store.delete_account('other',first['id'])
        with patch.object(workspace_router,'_jobs',{(self.owner,'job'):{'status':'running'}}),self.assertRaises(ValueError):workspace_router.command(self.owner,'delete_account',{'id':first['id']})
        result=workspace_router.command(self.owner,'delete_account',{'id':first['id']})
        self.assertEqual([item['id'] for item in result['items']],[second['id']])
        self.assertEqual([row['account_id'] for row in result['drafts']['clip.mp4']],[second['id']])
        self.assertEqual(result['groups'][0]['account_ids'],[second['id']])
        self.assertEqual([row['account_id'] for row in result['settings']['targets']],[second['id']])
        with self.assertRaises(ValueError):store.account(self.owner,first['id'])
        self.assertTrue((marker/'keep.txt').is_file())

    def test_route_groups_persist_but_cannot_share_a_video_or_escape_paths(self):
        route={'id':'r1','name':'Video riêng','files':['clip.mp4']}
        saved=store.save_batch_settings(self.owner,{'targets':[],'route_groups':[route]})
        self.assertEqual(saved['route_groups'],[route]);self.assertIn('clip.mp4',saved['overrides'])
        for routes in ([route,{**route,'id':'r2'}],[{**route,'files':['../secret.mp4']}],[{**route,'name':''}]):
            with self.assertRaises(ValueError):store.save_batch_settings(self.owner,{'targets':[],'route_groups':routes})
        self.assertEqual(store.batch_settings(self.owner),saved)

    def test_preview_ui_metadata_is_owner_scoped_and_validated(self):
        rule={'platform':'youtube','mode':'spread','start':'2026-12-20T09:00','spacing':2,'timezone':'Asia/Ho_Chi_Minh'}
        route={'id':'r1','name':'Ô video','files':['clip.mp4'],'schedules':[rule]}
        edge={'group':'r1','platform':'youtube','source_side':'bottom','target_side':'top'}
        value={'targets':[],'route_groups':[route],'schedules':[rule],'map_edges':[edge],'map_platforms':['youtube','tiktok'],'batch_name':'Lô của tôi'}
        saved=store.save_batch_settings(self.owner,value)
        self.assertEqual(saved['map_edges'],[edge]);self.assertEqual(saved['route_groups'][0]['schedules'],[rule])
        self.assertEqual(saved['map_platforms'],['youtube','tiktok'])
        self.assertEqual(store.batch_settings(self.owner),saved);self.assertIsNone(store.batch_settings('foreign-owner'))
        for change in ({'map_edges':[edge,edge]},{'map_edges':[{**edge,'group':'foreign'}]},{'map_edges':[{**edge,'target_side':'middle'}]},{'map_platforms':['youtube','youtube']},{'map_platforms':[{}]},{'map_platforms':['foreign']},{'schedules':[{**rule,'spacing':-1}]},{'schedules':[{**rule,'mode':'surprise'}]},{'batch_name':''}):
            with self.assertRaises(ValueError):store.save_batch_settings(self.owner,{**value,**change})
        self.assertEqual(store.batch_settings(self.owner),saved)

    def test_independent_times_profiles_and_server_probe(self):
        with patch.object(store,'inspect_video',return_value=metadata()) as probe:
            result=store.plan_targets(self.owner,self.payload(),self.root)
        self.assertEqual(probe.call_count,1)
        self.assertNotEqual(result[0]['schedule_time'],result[1]['schedule_time'])
        self.assertNotEqual(result[0]['profile'],result[1]['profile'])

    def test_duplicate_and_foreign_target_rejected(self):
        payload=self.payload();payload[0]['targets'][1]=payload[0]['targets'][0]
        with patch.object(store,'inspect_video',return_value=metadata()),self.assertRaises(ValueError):store.plan_targets(self.owner,payload,self.root)
        with patch.object(store,'inspect_video',return_value=metadata()),self.assertRaises(ValueError):store.plan_targets('another',self.payload(),self.root)

    def test_unconfirmed_disabled_and_incompatible_rejected(self):
        with patch.object(store,'inspect_video',return_value=metadata(181)),self.assertRaises(ValueError):store.plan_targets(self.owner,self.payload(),self.root)
        payload = self.payload()
        account_id = self.items[0]['id']
        rows = payload[0]['targets']
        store.save_targets(self.owner, payload[0]['filename'], rows)
        saved_rows = store.target_drafts(self.owner)[payload[0]['filename']]
        store.update_account(self.owner, account_id, enabled=False)
        with patch.object(store,'inspect_video',return_value=metadata()),self.assertRaisesRegex(ValueError, 'đang tắt đăng'):
            store.plan_targets(self.owner, payload, self.root)
        restored = store.update_account(self.owner, account_id, enabled=True)
        account = next(item for item in restored if item['id'] == account_id)
        self.assertEqual(account['session_status'], 'user_confirmed')
        self.assertEqual(store.target_drafts(self.owner)[payload[0]['filename']], saved_rows)

    def test_invalid_date_timezone_and_traversal(self):
        for value in ['2026-02-31T06:00','invalid']:
            payload=self.payload();payload[0]['targets'][0]['scheduled_for']=value
            with patch.object(store,'inspect_video',return_value=metadata()),self.assertRaises(ValueError):store.plan_targets(self.owner,payload,self.root)
        payload=self.payload();payload[0]['targets'][0]['timezone']='Not/AZone'
        with patch.object(store,'inspect_video',return_value=metadata()),self.assertRaises(ValueError):store.plan_targets(self.owner,payload,self.root)
        payload=self.payload();payload[0]['filename']='../outside.mp4'
        with self.assertRaises(ValueError):store.plan_targets(self.owner,payload,self.root)

    def test_schedule_errors_say_which_problem(self):
        # A past time used to read as "ngày giờ/múi giờ không hợp lệ"; each case now names its cause.
        cases=[('scheduled_for','2020-01-01T09:00','đã qua'),('scheduled_for','invalid','chưa có ngày giờ'),('timezone','Not/AZone','múi giờ “Not/AZone”')]
        for key,value,message in cases:
            payload=self.payload();payload[0]['targets'][0][key]=value
            with patch.object(store,'inspect_video',return_value=metadata()),self.assertRaisesRegex(ValueError,message) as caught:
                store.plan_targets(self.owner,payload,self.root)
            self.assertIn('clip.mp4 → ',str(caught.exception))

    def test_owner_drafts_persist_and_foreign_ids_rejected(self):
        rows=self.payload()[0]['targets']
        store.save_targets(self.owner,'clip.mp4',rows)
        self.assertEqual(len(store.target_drafts(self.owner)['clip.mp4']),2)
        self.assertEqual(store.target_drafts('other'),{})
        with self.assertRaises(ValueError):store.save_targets('other','clip.mp4',rows)


class PersistentTargetTimeTests(PublishingRuntimeFixture):
    def test_explicit_post_type_preflight_blocks_and_unknown_requires_ack(self):
        from core.publishing.service import create_publish_task
        with patch('core.video_compatibility.inspect_video',return_value=metadata(181)):
            with self.assertRaises(ValueError):
                create_publish_task(self.db,self.user.id,self.content,self.youtube,payload={'target_options':{'post_type':'youtube_shorts'}})
        with patch('core.video_compatibility.inspect_video',return_value=metadata()):
            with self.assertRaises(ValueError):
                create_publish_task(self.db,self.user.id,self.content,self.tiktok,payload={'target_options':{'post_type':'tiktok_video'}})
            task=create_publish_task(self.db,self.user.id,self.content,self.tiktok,payload={'target_options':{'post_type':'tiktok_video','compatibility_acknowledged':True}})
            self.assertEqual(task.payload['media_preflight']['compatibility']['status'],'unknown')

    def test_target_times_survive_dispatch_and_wait_independently(self):
        now=datetime.now(timezone.utc)
        first=now-timedelta(minutes=1);second=now+timedelta(hours=4)
        schedule=create_schedule(self.db,self.user.id,self.content,first,[
            {'platform_account_id':self.youtube.id,'scheduled_for':first,'timezone':'Asia/Ho_Chi_Minh'},
            {'platform_account_id':self.tiktok.id,'scheduled_for':second,'timezone':'Asia/Bangkok'}])
        result=dispatch_due_schedules(self.db,now=now)
        self.assertEqual(result['dispatched'],1)
        tasks=list(self.db.scalars(select(PublishTask)).all())
        self.assertEqual(len(tasks),2)
        by_account={task.platform_account_id:task for task in tasks}
        self.assertEqual(by_account[self.youtube.id].payload['scheduled_for'],first.isoformat())
        self.assertEqual(by_account[self.tiktok.id].payload['scheduled_for'],second.isoformat())
        self.assertGreater(by_account[self.tiktok.id].next_attempt_at.replace(tzinfo=timezone.utc),now)


class TargetExecutionTests(unittest.TestCase):
    def test_workspace_stop_finishes_the_inflight_target_only(self):
        from unittest.mock import Mock

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "clip.mp4"
            path.write_bytes(b"fixture")
            plan = self.plan() * 2
            plan[0]["file_fingerprint"] = {"size": path.stat().st_size, "mtime_ns": path.stat().st_mtime_ns}
            job = {"id": "test-run", "status": "running", "targets": []}

            def submit(*args, **kwargs):
                self.assertTrue(workspace_router.command("owner", "stop", {"id":"test-run"})["job"]["stop_requested"])
                return [{"status":"success", "receipt":"scheduled"}]

            with patch.dict(sys.modules, {"main":SimpleNamespace(set_batch_state=Mock())}), \
                 patch.object(workspace_router, "UPLOADS_DIR", directory), \
                 patch.object(workspace_router, "_jobs", {("owner","test-run"):job}), \
                 patch.object(workspace_router, "_online", return_value=True), \
                 patch("core.batch_control.is_stop_requested", return_value=False), \
                 patch("core.batch_manager.run_batch_task_v2", side_effect=submit) as runner:
                workspace_router._run(job, plan)
            runner.assert_called_once()
            self.assertEqual(job["status"], "stopped")
            self.assertEqual([target["status"] for target in job["targets"]], ["scheduled", "not_run"])

    def test_stop_keeps_all_remaining_targets_visible_as_not_run(self):
        import core.batch_manager  # Load dependencies before temporarily replacing sys.modules entries.
        from unittest.mock import Mock
        job={'status':'running','targets':[]}
        plan=self.plan()*2
        with patch.dict(sys.modules,{'main':SimpleNamespace(set_batch_state=Mock())}), \
             patch('core.batch_control.is_stop_requested',return_value=True), \
             patch('core.batch_manager.run_batch_task_v2') as run:
            workspace_router._run(job,plan)
        run.assert_not_called()
        self.assertEqual(job['status'],'stopped')
        self.assertEqual([row['status'] for row in job['targets']],['not_run','not_run'])

    def plan(self):
        return [{'filename':'clip.mp4','profile':'profile_a','platform':'youtube','account_id':'a','account_name':'A',
                 'schedule_time':'2026-11-05 09:30','scheduled_for':'2026-11-05T09:30:00+07:00','timezone':'Asia/Bangkok',
                 'content':{platform:{'title':'Title','description':'Description'} for platform in ['youtube','tiktok','facebook','instagram','x','threads']},'compatibility':{'status':'passed'},'confirmed':False}]

    def test_start_idempotency_owner_scope_and_execution_guard(self):
        from core.config import Config
        from unittest.mock import Mock
        main=SimpleNamespace(get_batch_state=lambda:{'status':'idle'},set_batch_state=Mock())
        identity=str(uuid.uuid4());payload={'request_id':identity,'videos':[{'filename':'clip.mp4'}]}
        from core import content_review, publish_history
        with patch.dict(sys.modules,{'main':main}), patch.object(workspace_router,'_jobs',{}), \
             patch.object(content_review,'require_approved') as approved, \
             patch.object(publish_history,'record_job') as history, \
             patch.object(store,'plan_targets',return_value=self.plan()) as prepare, \
             patch.object(workspace_router.threading,'Thread') as thread, patch.object(Config,'PUBLISH_EXECUTION_ENABLED',True), \
             patch.dict('os.environ',{'AUTOPOST_NATIVE_PREVIEW':'0'}):
            first=workspace_router.command('owner','start',payload)
            second=workspace_router.command('owner','start',payload)
            self.assertEqual(first['job']['id'],second['job']['id'])
            self.assertEqual(first['job']['targets'][0]['status'],'queued')
            self.assertEqual(thread.call_count,1);self.assertEqual(prepare.call_count,1)
            approved.assert_called_once_with('owner',payload['videos'])
            history.assert_called_once_with('owner',identity,1,targets=self.plan())
            self.assertEqual(workspace_router.command('other','jobs',{})['jobs'],[])
            with self.assertRaises(ValueError):workspace_router.command('owner','start',{**payload,'videos':[]})
        with patch.object(store,'plan_targets',return_value=self.plan()),patch.object(Config,'PUBLISH_EXECUTION_ENABLED',False):
            with self.assertRaises(ValueError):workspace_router.command('owner','start',{'request_id':str(uuid.uuid4()),'videos':[]})

    def test_target_failure_continues_with_correct_profile_and_changed_file_blocks(self):
        from unittest.mock import Mock
        main=SimpleNamespace(set_batch_state=Mock())
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'clip.mp4';path.write_bytes(b'fixture')
            plan=self.plan();plan[0]['file_fingerprint']={'size':path.stat().st_size,'mtime_ns':path.stat().st_mtime_ns}
            plan.append({**plan[0],'profile':'profile_b','account_id':'b','account_name':'B'})
            job={'status':'running','targets':[]}
            with patch.dict(sys.modules,{'main':main}),patch.object(workspace_router,'UPLOADS_DIR',directory), \
                 patch('core.batch_control.is_stop_requested',return_value=False), \
                 patch.object(workspace_router,'_rest') as rest,patch.object(workspace_router,'_online',return_value=True), \
                 patch('core.batch_manager.run_batch_task_v2',side_effect=[[{'status':'error'}],[{'status':'success','receipt':'scheduled'}]]) as run:
                workspace_router._run(job,plan)
                self.assertEqual([call.kwargs['profile'] for call in run.call_args_list],['profile_a','profile_b'])
                self.assertEqual([target['status'] for target in job['targets']],['failed','scheduled'])
                self.assertEqual(rest.call_count,1)  # Paced between the two browser uploads.
                path.write_bytes(b'changed file')
                run.reset_mock();workspace_router._run({'status':'running','targets':[]},plan)
                run.assert_not_called()
