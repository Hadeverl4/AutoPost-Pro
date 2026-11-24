"""Owner-scoped local account registry; browser sessions stay in isolated profiles."""
import hashlib
import json
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from core.runtime_paths import data_path
from core.video_compatibility import assess, inspect_video

LOCK = threading.RLock()
ROOT = Path(data_path("core", "workspace_accounts"))
PLATFORMS = {"youtube", "tiktok", "facebook", "instagram", "x", "threads"}


def _path(owner):
    return ROOT / (hashlib.sha256(str(owner).encode()).hexdigest() + ".json")


def accounts(owner, include_private=False, include_deleted=False):
    with LOCK:
        try:
            result = json.loads(_path(owner).read_text(encoding="utf-8"))
        except FileNotFoundError:
            result = []
        if not isinstance(result, list): raise ValueError("Kho tài khoản không hợp lệ.")
        if not include_deleted:result=[item for item in result if not item.get('deleted')]
        return result if include_private else [{k:v for k,v in item.items() if k != "profile"} for item in result]


def _save(owner, items):
    path = _path(owner)
    path.parent.mkdir(parents=True, exist_ok=True)
    staging = path.with_suffix(".tmp")
    staging.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    os.replace(staging, path)


def add_account(owner, platform, name=None, identity_hint=""):
    automatic_name = name is None
    if automatic_name:
        name = platform.title() if isinstance(platform, str) else ""
    if platform not in PLATFORMS or not isinstance(name,str) or not 1 <= len(name.strip()) <= 120:
        raise ValueError("Nền tảng hoặc tên tài khoản không hợp lệ.")
    if not isinstance(identity_hint,str) or len(identity_hint)>255:
        raise ValueError("Tên kênh không hợp lệ.")
    with LOCK:
        items = accounts(owner, True)
        if len(items) >= 100: raise ValueError("Tối đa 100 tài khoản trên máy.")
        identity = uuid.uuid4().hex
        items.append({"id":identity,"platform":platform,"name":name.strip(),"identity_hint":identity_hint.strip(),
                      "profile":"browser_profile_account_"+identity,"enabled":True,
                      "session_status":"unverified", "name_source":"automatic" if automatic_name else "manual"})
        _save(owner, items)
        return accounts(owner)


def account(owner, identity):
    result = next((item for item in accounts(owner, True) if item["id"] == identity), None)
    if not result: raise ValueError("Tài khoản không tồn tại hoặc không thuộc người dùng.")
    return result


def groups(owner):
    """Reusable ordered references, never copies of browser sessions."""
    with LOCK:
        try:
            result = json.loads(_path(owner).with_suffix('.groups.json').read_text(encoding='utf-8'))
        except FileNotFoundError:
            return []
        if not isinstance(result, list):
            raise ValueError('Kho nhóm đăng không hợp lệ.')
        return result


def save_group(owner, name, account_ids, identity=None):
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80:
        raise ValueError('Tên nhóm phải có từ 1 đến 80 ký tự.')
    if not isinstance(account_ids, list) or not 1 <= len(account_ids) <= 20:
        raise ValueError('Chọn từ 1 đến 20 tài khoản cho nhóm.')
    if any(not isinstance(value, str) for value in account_ids) or len(set(account_ids)) != len(account_ids):
        raise ValueError('Nhóm có tài khoản trùng hoặc không hợp lệ.')
    with LOCK:
        for value in account_ids:
            account(owner, value)
        items = groups(owner)
        if identity is not None:
            item = next((row for row in items if row['id'] == identity), None)
            if item is None:
                raise ValueError('Không tìm thấy nhóm đăng.')
        else:
            if len(items) >= 50:
                raise ValueError('Tối đa 50 nhóm đăng.')
            item = {'id': uuid.uuid4().hex}
            items.append(item)
        item.update(name=name.strip(), account_ids=list(account_ids))
        _save_groups(owner, items)
        return items


def _save_groups(owner, items):
    path = _path(owner).with_suffix('.groups.json')
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(items, ensure_ascii=False), encoding='utf-8')
    os.replace(temporary, path)


def delete_group(owner, identity):
    with LOCK:
        items = groups(owner)
        if not any(row['id'] == identity for row in items):
            raise ValueError('Không tìm thấy nhóm đăng.')
        items = [row for row in items if row['id'] != identity]
        _save_groups(owner, items)
        return items


def delete_account(owner, identity):
    """Remove a connection and its targets; never recursively delete browser/user files."""
    with LOCK:
        items=accounts(owner,True,True)
        item=next((row for row in items if row['id']==identity),None)
        if item is None:raise ValueError('Không tìm thấy tài khoản.')
        item.update(deleted=True,enabled=False,session_status='unverified')
        _save(owner,items)  # Disable first: a partial disk failure cannot leave a usable stale target.
        for suffix in ('.targets.json','.batch.json','.groups.json'):
            path=_path(owner).with_suffix(suffix)
            if not path.exists():continue
            value=json.loads(path.read_text(encoding='utf-8'))
            if suffix=='.targets.json':value={name:[row for row in rows if row['account_id']!=identity] for name,rows in value.items()}
            elif suffix=='.batch.json':value['targets']=[row for row in value.get('targets',[]) if row['account_id']!=identity]
            else:value=[{**group,'account_ids':[key for key in group['account_ids'] if key!=identity]} for group in value];value=[group for group in value if group['account_ids']]
            temporary=path.with_suffix('.tmp');temporary.write_text(json.dumps(value,ensure_ascii=False),encoding='utf-8');os.replace(temporary,path)
        return accounts(owner)


def _detected_identity(item):
    # A manually entered alias is not reliable enough to establish identity.
    # Captured IDs remain valid when just the alias is edited; reconnect clears them.
    value = item.get('channel_id') or item.get('page_id') or item.get('detected_handle', '').lstrip('@').casefold()
    return (item['platform'], value) if value else None


def target_drafts(owner):
    with LOCK:
        try:
            result=json.loads(_path(owner).with_suffix('.targets.json').read_text(encoding='utf-8'))
        except FileNotFoundError:
            return {}
        if not isinstance(result,dict):raise ValueError('Kho lịch đăng không hợp lệ.')
        return result


def batch_settings(owner):
    with LOCK:
        try:
            result = json.loads(_path(owner).with_suffix('.batch.json').read_text(encoding='utf-8'))
        except FileNotFoundError:
            return None
        if not isinstance(result, dict):
            raise ValueError('Cấu hình lô đăng không hợp lệ.')
        return result


def save_batch_settings(owner, settings):
    if not isinstance(settings, dict):
        raise ValueError('Cấu hình lô đăng không hợp lệ.')
    spacing = settings.get('spacing', 1)
    if type(spacing) is not int or not 0 <= spacing <= 365:
        raise ValueError('Khoảng cách phải từ 0 đến 365 ngày.')
    rows = _clean_targets(owner, settings.get('targets', []))
    overrides = settings.get('overrides', [])
    if not isinstance(overrides, list) or len(overrides) > 500:
        raise ValueError('Danh sách video chỉnh riêng không hợp lệ.')
    for name in overrides:
        if not isinstance(name, str) or not name or len(name)>240 or Path(name).name!=name or '/' in name or '\\' in name:
            raise ValueError('Tên video chỉnh riêng không hợp lệ.')
    fields = {key:settings.get(key, '') for key in ('start_at', 'timezone')}
    if any(not isinstance(value, str) or len(value)>100 for value in fields.values()):
        raise ValueError('Lịch chung không hợp lệ.')
    routes=settings.get('route_groups',[])
    if not isinstance(routes,list) or len(routes)>50:raise ValueError('Tối đa 50 nhóm video đăng riêng.')
    clean_routes=[];seen_files=set();seen_ids=set()
    for route in routes:
        if not isinstance(route,dict):raise ValueError('Nhóm video không hợp lệ.')
        route_id=route.get('id');name=route.get('name');files=route.get('files')
        if not isinstance(route_id,str) or not 1<=len(route_id)<=80 or route_id in seen_ids:raise ValueError('Mã nhóm không hợp lệ.')
        if not isinstance(name,str) or not 1<=len(name.strip())<=80:raise ValueError('Tên nhóm không hợp lệ.')
        if not isinstance(files,list) or not 1<=len(files)<=500:raise ValueError('Chọn video cho nhóm.')
        for filename in files:
            if not isinstance(filename,str) or not filename or len(filename)>240 or Path(filename).name!=filename or '/' in filename or '\\' in filename or filename in seen_files:raise ValueError('Video chỉ được thuộc một nhóm đăng riêng.')
            seen_files.add(filename)
        seen_ids.add(route_id);clean_route={'id':route_id,'name':name.strip(),'files':list(files)}
        if 'schedules' in route:clean_route['schedules']=_schedule_rules(route['schedules'])
        clean_routes.append(clean_route)
    if len(seen_files)>500:raise ValueError('Tối đa 500 video đăng riêng.')
    edges=settings.get('map_edges',[])
    if not isinstance(edges,list) or len(edges)>306:raise ValueError('Cấu hình điểm nối không hợp lệ.')
    clean_edges=[];edge_keys=set()
    for edge in edges:
        if not isinstance(edge,dict):raise ValueError('Điểm nối không hợp lệ.')
        group=edge.get('group');platform=edge.get('platform');key=(group,platform)
        if not isinstance(group,str) or group not in seen_ids|{'batch'} or not isinstance(platform,str) or platform not in PLATFORMS or key in edge_keys:raise ValueError('Đích điểm nối không hợp lệ.')
        if any(edge.get(k) not in {'left','right','top','bottom'} for k in ('source_side','target_side')):raise ValueError('Cạnh điểm nối không hợp lệ.')
        edge_keys.add(key);clean_edges.append({k:edge[k] for k in ('group','platform','source_side','target_side')})
    batch_name=settings.get('batch_name','Lô đăng chính')
    if not isinstance(batch_name,str) or not 1<=len(batch_name.strip())<=80:raise ValueError('Tên lô không hợp lệ.')
    result = {'targets':rows,'spacing':spacing,'overrides':list(dict.fromkeys(overrides+[filename for route in clean_routes for filename in route['files']])), 'route_groups':clean_routes,'map_edges':clean_edges,'batch_name':batch_name.strip(),'schedules':_schedule_rules(settings.get('schedules',[])),**fields}
    if 'map_platforms' in settings:
        platforms = settings['map_platforms']
        if (not isinstance(platforms, list) or len(platforms) > len(PLATFORMS)
                or any(not isinstance(platform, str) or platform not in PLATFORMS for platform in platforms)
                or len(set(platforms)) != len(platforms)):
            raise ValueError('Danh sách ô nền tảng không hợp lệ.')
        result['map_platforms'] = list(platforms)
    with LOCK:
        path = _path(owner).with_suffix('.batch.json')
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix('.tmp')
        temporary.write_text(json.dumps(result, ensure_ascii=False), encoding='utf-8')
        os.replace(temporary, path)
    return result


def _schedule_rules(rules):
    if not isinstance(rules,list) or len(rules)>6:raise ValueError('Lịch nền tảng không hợp lệ.')
    cleaned=[];seen=set()
    for rule in rules:
        if not isinstance(rule,dict):raise ValueError('Lịch nền tảng không hợp lệ.')
        platform=rule.get('platform');mode=rule.get('mode');spacing=rule.get('spacing',1)
        if not isinstance(platform,str) or platform not in PLATFORMS or platform in seen or not isinstance(mode,str) or mode not in {'sequence','spread','custom'}:raise ValueError('Cách đăng không hợp lệ.')
        if type(spacing) is not int or not 0<=spacing<=365:raise ValueError('Giãn ngày không hợp lệ.')
        values={k:rule.get(k,'') for k in ('start','timezone')}
        if any(not isinstance(v,str) or len(v)>100 for v in values.values()):raise ValueError('Lịch nền tảng không hợp lệ.')
        seen.add(platform);cleaned.append({'platform':platform,'mode':mode,'spacing':spacing,**values})
    return cleaned


def _clean_targets(owner, targets):
    if not isinstance(targets,list) or len(targets)>20:raise ValueError('Tối đa 20 nơi đăng cho mỗi video.')
    cleaned=[]
    seen=set()
    for row in targets:
        if not isinstance(row,dict):raise ValueError('Nơi đăng không hợp lệ.')
        item=account(owner,row.get('account_id'))
        if item['id'] in seen:raise ValueError('Một tài khoản bị chọn lặp.')
        seen.add(item['id'])
        fields={key:row.get(key,'') for key in ('post_type','scheduled_for','timezone')}
        if any(not isinstance(value,str) or len(value)>100 for value in fields.values()):raise ValueError('Lịch đăng không hợp lệ.')
        cleaned.append({'account_id':item['id'],**fields,'compatibility_acknowledged':row.get('compatibility_acknowledged') is True})
    return cleaned


def save_targets(owner, filename, targets):
    if not isinstance(filename,str) or Path(filename).name!=filename or '/' in filename or '\\' in filename:
        raise ValueError('Tên video không hợp lệ.')
    cleaned=_clean_targets(owner, targets)
    with LOCK:
        drafts=target_drafts(owner);drafts[filename]=cleaned
        path=_path(owner).with_suffix('.targets.json');path.parent.mkdir(parents=True,exist_ok=True)
        temporary=path.with_suffix('.tmp');temporary.write_text(json.dumps(drafts,ensure_ascii=False),encoding='utf-8')
        os.replace(temporary,path)
    return drafts


def begin_account_login(owner, identity):
    with LOCK:
        items = accounts(owner, True)
        item = next((item for item in items if item["id"] == identity), None)
        if item is None:
            raise ValueError("Không tìm thấy tài khoản.")
        item.update(session_status="unverified", identity_status="pending", identity_hint="")
        for key in ("profile_url", "channel_id", "detected_name", "detected_handle", "confirmed_at"):
            item.pop(key, None)
        _save(owner, items)


def finish_account_login(owner, identity, detected, *, auto_confirm=False):
    with LOCK:
        items = accounts(owner, True)
        item = next((item for item in items if item["id"] == identity), None)
        if item is None:
            raise ValueError("Không tìm thấy tài khoản.")
        item["identity_status"] = "manual_required"
        if isinstance(detected, dict) and detected:
            if any(not isinstance(detected.get(key,''),str) for key in ('display_name','handle','channel_id','profile_url')):raise ValueError('Thông tin tài khoản không hợp lệ. Hãy đăng nhập lại.')
            # A name typed in the connection panel labels the account; it never proves identity.
            manual = detected.get("manual") is True
            item.update(identity_status="manual" if manual else "detected",
                        detected_name="" if manual else detected.get("display_name", ""),
                        detected_handle="" if manual else detected.get("handle", ""))
            item["identity_hint"] = detected.get("handle") or detected.get("channel_id") or ""
            for key in ("profile_url", "channel_id"):
                if detected.get(key):
                    item[key] = detected[key]
            if manual:
                item.update(name=detected["display_name"], name_source="manual")
            elif item.get("name_source") == "automatic":
                item["name"] = detected.get("display_name") or detected.get("handle") or item["name"]
            if auto_confirm:
                if not any(detected.get(key) for key in ('display_name','handle','channel_id')):raise ValueError('Chưa đọc được tên tài khoản. Hãy đăng nhập lại.')
                if not Path(data_path(item['profile'])).is_dir():raise ValueError('Phiên trình duyệt chưa được lưu. Hãy đăng nhập lại.')
                key=_detected_identity(item)
                duplicate=next((other for other in items if other['id']!=identity and key and _detected_identity(other)==key and other.get('session_status')=='user_confirmed'),None)
                if duplicate:raise ValueError(f"Tài khoản này đã có trong app: {duplicate['name']}.")
                item.update(name=detected.get('display_name') or detected.get('handle') or detected['channel_id'],name_source='manual' if manual else 'automatic',session_status='user_confirmed',confirmed_at=datetime.now(timezone.utc).isoformat())
        elif auto_confirm:item['identity_status']='detection_failed'
        _save(owner, items)
        return accounts(owner)


def connect_api_account(owner, platform, identity, account_id=None):
    """Create or upgrade an account that publishes through an official API (no browser profile needed)."""
    key_field = {"youtube": "channel_id", "facebook": "page_id"}.get(platform)
    value = identity.get(key_field) if key_field and isinstance(identity, dict) else None
    title = identity.get("title") if isinstance(identity, dict) else None
    if not isinstance(value, str) or not value or not isinstance(title, str) or not title.strip():
        raise ValueError("Thông tin kênh/trang từ API không hợp lệ.")
    with LOCK:
        items = accounts(owner, True)
        item = next((row for row in items if row["id"] == account_id), None) if account_id else None
        if item is not None and item["platform"] != platform:
            raise ValueError("Tài khoản không thuộc nền tảng này.")
        # The same channel/Page already connected through the browser is upgraded, never duplicated.
        item = item or next((row for row in items if row["platform"] == platform and row.get(key_field) == value), None)
        if item is None:
            if len(items) >= 100: raise ValueError("Tối đa 100 tài khoản trên máy.")
            identifier = uuid.uuid4().hex
            item = {"id": identifier, "platform": platform, "profile": "browser_profile_account_" + identifier,
                    "enabled": True, "identity_hint": ""}
            items.append(item)
        item.update(connection="api", name=title.strip()[:120], name_source="automatic", detected_name=title.strip()[:120],
                    identity_status="api", session_status="user_confirmed",
                    confirmed_at=datetime.now(timezone.utc).isoformat())
        item[key_field] = value
        if identity.get("handle"):
            item["identity_hint"] = str(identity["handle"])[:100]
        _save(owner, items)
        return accounts(owner), item["id"]


def update_account(owner, identity, *, enabled=None, confirm=False, name=None, identity_hint=None):
    with LOCK:
        items = accounts(owner, True)
        item = next((item for item in items if item["id"] == identity), None)
        if not item: raise ValueError("Không tìm thấy tài khoản.")
        if enabled is not None:
            if not isinstance(enabled,bool): raise ValueError("Trạng thái không hợp lệ.")
            item["enabled"] = enabled
        if name is not None or identity_hint is not None:
            if name is not None:
                if not isinstance(name, str) or not 1 <= len(name.strip()) <= 120:
                    raise ValueError("Tên gợi nhớ phải có từ 1 đến 120 ký tự.")
                item.update(name=name.strip(), name_source="manual")
            if identity_hint is not None:
                if not isinstance(identity_hint, str) or len(identity_hint.strip()) > 255:
                    raise ValueError("Tên kênh không hợp lệ.")
                item["identity_hint"] = identity_hint.strip()
            item.update(identity_status="manual", session_status="unverified")
            item.pop("confirmed_at", None)
        if confirm:
            if item.get("connection") != "api" and not Path(data_path(item["profile"])).is_dir():
                raise ValueError("Hãy đăng nhập trong trình duyệt trước.")
            if item.get("identity_status") in {"pending", "manual_required"}:
                raise ValueError("Hãy đọc lại tài khoản hoặc lưu tên gợi nhớ trong phần nhập tay trước khi xác nhận.")
            key = _detected_identity(item)
            duplicate = next((other for other in items if other['id'] != identity and key
                              and _detected_identity(other) == key
                              and other.get('session_status') == 'user_confirmed'), None)
            if duplicate:
                raise ValueError(f"Tài khoản/kênh này đã kết nối dưới tên {duplicate['name']}. Hãy dùng tài khoản đã có trong nhóm đăng.")
            item["session_status"] = "user_confirmed"
            item["confirmed_at"] = datetime.now(timezone.utc).isoformat()
        _save(owner, items)
    return accounts(owner)


def plan_targets(owner, videos, uploads, now=None):
    """All targets validated before any execution. Metadata is always read on server."""
    from core.models import SocialContent
    from core.schedule_policy import build_violation_message
    uploads = Path(uploads).resolve()
    result, seen, measurements = [], set(), {}
    if not isinstance(videos,list) or not 1 <= len(videos) <= 500:
        raise ValueError("Chọn từ 1 đến 500 video.")
    for video in videos:
        if not isinstance(video,dict):raise ValueError("Video không hợp lệ.")
        name = video.get("filename", "")
        if not isinstance(name,str) or len(name)>240:raise ValueError("Tên video không hợp lệ.")
        path = (uploads / name).resolve()
        if not name or path.parent != uploads or not path.is_file(): raise ValueError("File video không hợp lệ.")
        targets = video.get("targets", [])
        if not isinstance(targets,list) or not 1 <= len(targets) <= 20: raise ValueError(f"{name}: chọn từ 1 đến 20 nơi đăng.")
        if name not in measurements: measurements[name] = inspect_video(path)
        metadata = measurements[name]
        content = SocialContent.model_validate(video.get("content", {}))
        for target in targets:
            if not isinstance(target,dict):raise ValueError("Nơi đăng không hợp lệ.")
            item = account(owner, target.get("account_id"))
            if not item["enabled"]:
                raise ValueError(f"{item['name']}: tài khoản đang tắt đăng. Bật lại hoặc kiểm tra lô trên danh sách mới nhất.")
            if item["session_status"] != "user_confirmed":
                raise ValueError(f"{item['name']}: hãy đăng nhập lại tài khoản/kênh.")
            key = (name, _detected_identity(item) or ('account', item['id']))
            if key in seen: raise ValueError("Một video bị chọn lặp cùng tài khoản/kênh.")
            seen.add(key)
            # Each schedule problem gets its own message (a past time used to read as "invalid").
            where = f"{name} → {item['name']}"
            try:
                zone = ZoneInfo(target.get("timezone") or "Asia/Ho_Chi_Minh")
            except (ValueError, KeyError, TypeError) as error:
                raise ValueError(f"{where}: múi giờ “{target.get('timezone')}” không hợp lệ. Chọn lại múi giờ ở bước Lịch đăng.") from error
            try:
                date = datetime.fromisoformat(target["scheduled_for"])
            except (ValueError, KeyError, TypeError) as error:
                raise ValueError(f"{where}: chưa có ngày giờ đăng hợp lệ. Đặt lại ở bước Lịch đăng.") from error
            if date.tzinfo is None:
                naive = date
                date = date.replace(tzinfo=zone)
                if date.astimezone(timezone.utc).astimezone(zone).replace(tzinfo=None) != naive or date.utcoffset()!=date.replace(fold=1).utcoffset():
                    raise ValueError(f"{where}: giờ {naive:%d/%m %H:%M} bị trùng hoặc không tồn tại do đổi giờ mùa hè. Chọn giờ khác.")
            if date <= (now or datetime.now(timezone.utc)):
                raise ValueError(f"{where}: lịch {date.astimezone(zone):%d/%m/%Y %H:%M} đã qua. Mở ô đăng, đặt lại giờ đăng trong tương lai rồi xem trước lại.")
            verdict = assess(metadata, item["platform"], target.get("post_type"))
            if verdict["status"] == "blocked": raise ValueError(f"{name} → {item['name']}: {' '.join(verdict['issues'])}")
            local_date = date.astimezone().strftime("%Y-%m-%d %H:%M")
            platform = "meta" if item["platform"] in {"facebook","instagram"} else item["platform"]
            violations = build_violation_message(local_date, [platform])
            if violations: raise ValueError(f"{name}: {violations}")
            result.append({"filename":name,"account_id":item["id"],"account_name":item["name"],
                           "platform":item["platform"],"profile":item["profile"],"post_type":target["post_type"],
                           "connection":item.get("connection","browser"),
                           "schedule_time":local_date,"timezone":str(zone),"scheduled_for":date.isoformat(),
                           "content":content.model_dump(),"metadata":metadata,"compatibility":verdict,
                           "file_fingerprint":{"size":path.stat().st_size,"mtime_ns":path.stat().st_mtime_ns},
                           "confirmed":target.get("compatibility_acknowledged") is True})
    return result
