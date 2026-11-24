"""Read a candidate publishing identity from the signed-in browser UI.

Candidates always require the user's confirmation. Only account controls and
the active profile URL are inspected. Credentials and browser storage are not read.
"""
import re
from urllib.parse import parse_qs, urlencode, urlparse
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError


PROVIDER_HOSTS = {
    "youtube": ("studio.youtube.com", "www.youtube.com"),
    "tiktok": ("www.tiktok.com", "tiktok.com"),
    "facebook": ("business.facebook.com", "www.facebook.com"),
    "instagram": ("business.facebook.com", "www.instagram.com"),
    "x": ("x.com", "www.x.com"),
    "threads": ("www.threads.net", "www.threads.com", "threads.net", "threads.com"),
}

IDENTITY_SCRIPT = r"""platform => {
    const text = selector => document.querySelector(selector)?.textContent?.trim() || '';
    const href = selector => document.querySelector(selector)?.href || '';
    const result = {display_name:'', handle:'', profile_url:'', channel_id:''};
    if (platform === 'youtube') {
        const channel = location.pathname.match(/^\/channel\/(UC[\w-]+)/);
        if (channel && location.hostname === 'studio.youtube.com') {
            result.channel_id = channel[1];
            result.profile_url = 'https://www.youtube.com/channel/' + channel[1];
            result.display_name = text('ytcp-navigation-drawer #entity-name, ytcp-navigation-drawer #channel-name');
        }
        const header = document.querySelector('ytd-active-account-header-renderer');
        if (header) {
            result.display_name = header.querySelector('#account-name')?.textContent?.trim() || result.display_name;
            result.handle = header.querySelector('#channel-handle')?.textContent?.trim() || '';
        }
    } else if (platform === 'tiktok') {
        result.profile_url = href('a[data-e2e="profile-icon"], a[data-e2e="nav-profile"]');
        if (result.profile_url && new URL(result.profile_url).pathname === location.pathname) {
            result.display_name = text('[data-e2e="user-subtitle"]');
            result.handle = text('[data-e2e="user-title"]');
        }
    } else if (platform === 'x') {
        result.profile_url = href('a[data-testid="AppTabBar_Profile_Link"]');
        const account = document.querySelector('[data-testid="SideNav_AccountSwitcher_Button"]');
        if (account) {
            const lines = account.innerText.split('\n').map(value => value.trim()).filter(Boolean);
            result.handle = lines.find(value => /^@[^\s@]+$/.test(value)) || '';
            result.display_name = lines.find(value => !value.startsWith('@')) || '';
        }
    } else if (platform === 'threads') {
        result.profile_url = href('a[aria-label="Profile"], a[aria-label="Trang cá nhân"], a[aria-label="Hồ sơ"]');
        if (result.profile_url && new URL(result.profile_url).pathname === location.pathname) {
            result.display_name = text('main h1');
        }
    } else {
        // Meta may show several assets. Read only an explicitly selected asset
        // linking to a public Page/Instagram profile, never a business owner label.
        const selector = platform === 'instagram'
            ? '[aria-selected="true"] a[href*="instagram.com/"]'
            : '[aria-selected="true"] a[href*="facebook.com/"]';
        const asset = document.querySelector(selector);
        if (asset) { result.profile_url = asset.href; result.display_name = asset.textContent.trim(); }
        else if (platform === 'facebook' && location.hostname === 'www.facebook.com') {
            // On the Page itself (or acting as that Page): its header names it; the server checks the URL.
            const heading = [...document.querySelectorAll('div[role="main"] h1, [role="main"] h1')]
                .map(node => node.textContent.trim()).find(Boolean) || '';
            const og = document.querySelector('meta[property="og:title"]')?.content?.trim() || '';
            result.display_name = heading || og || pageTitle();
            result.profile_url = document.querySelector('link[rel="canonical"]')?.href
                || document.querySelector('meta[property="og:url"]')?.content || location.href;
        }
    }
    return result;
}"""

# Best guess for the manual fallback field; the user always edits or confirms it.
SUGGEST_SCRIPT = r"""() => {
    const og = document.querySelector('meta[property="og:title"]')?.content?.trim() || '';
    const heading = document.querySelector('[role="main"] h1')?.textContent?.trim() || '';
    const title = document.title.replace(/^\(\d+\+?\)\s*/, '').replace(/\s*[|·–-]\s*(Facebook|Meta Business Suite|Instagram|YouTube|TikTok|X|Threads)\s*$/i, '').trim();
    return heading || og || (/^(Facebook|Meta Business Suite|Instagram|YouTube Studio|TikTok|X|Threads)$/i.test(title) ? '' : title);
}"""

# Shared helper injected ahead of IDENTITY_SCRIPT.
IDENTITY_SCRIPT = IDENTITY_SCRIPT.replace("platform => {", """platform => {
    const pageTitle = () => {
        const title = document.title.replace(/^\\(\\d+\\+?\\)\\s*/, '').replace(/\\s*[|·–-]\\s*Facebook\\s*$/i, '').trim();
        return /^facebook$/i.test(title) ? '' : title;
    };""", 1)

# Facebook paths that are app sections, never a Page or profile.
FACEBOOK_RESERVED = {
    "latest", "login", "home.php", "watch", "groups", "marketplace", "gaming", "reel", "reels", "stories",
    "settings", "notifications", "messages", "friends", "events", "bookmarks", "saved", "search", "pages",
    "business", "help", "privacy", "policies", "ads", "hashtag", "photo", "photo.php", "story.php",
    "permalink.php", "share", "sharer", "dialog", "checkpoint", "recover", "me", "feeds", "memories",
}


def facebook_page_path(path):
    """Reduce a Page/profile URL (including its sub-tabs) to the Page itself, or None."""
    parts = [part for part in path.split("/") if part]
    if not parts:
        return None
    if parts[0] == "profile.php":
        return "/profile.php"
    if parts[0] in {"people", "pages"} and len(parts) >= 3 and parts[2].isdigit():
        return "/" + "/".join(parts[:3])
    if parts[0].lower() in FACEBOOK_RESERVED or not re.fullmatch(r"[\w.-]+", parts[0]):
        return None
    return "/" + parts[0]


def clean_text(value, limit):
    if not isinstance(value, str):
        return ""
    return re.sub(r"[\x00-\x1f\x7f]", " ", value).strip()[:limit]


def normalize_identity(platform, page_url, raw):
    """Reject cross-provider and generic navigation URLs before storing a hint."""
    if urlparse(page_url).hostname not in PROVIDER_HOSTS.get(platform, ()) or not isinstance(raw, dict):
        return {}
    result = {"display_name": clean_text(raw.get("display_name"), 120),
              "handle": clean_text(raw.get("handle"), 100)}
    channel_id = clean_text(raw.get("channel_id"), 80)
    if platform == "youtube" and re.fullmatch(r"UC[\w-]+", channel_id):
        result["channel_id"] = channel_id
    profile_url = raw.get("profile_url", "")
    if isinstance(profile_url, str):
        parsed = urlparse(profile_url)
        hosts = PROVIDER_HOSTS[platform]
        if parsed.scheme == "https" and parsed.hostname in hosts and not parsed.username:
            path = parsed.path.rstrip("/")
            if platform == "facebook":
                path = facebook_page_path(path) or ""
                parsed = parsed._replace(path=path)
            handle = None
            if platform in {"tiktok", "threads", "instagram"}:
                match = re.fullmatch(r"/@?([^/]+)", path)
                if match and match[1] not in {"login", "accounts", "explore", "latest", "reels", "p", "profile", "signup", "signin"}:
                    handle = "@" + match[1]
            elif platform == "x":
                match = re.fullmatch(r"/([\w]+)", path)
                if match and match[1] not in {"home", "i", "explore", "messages", "settings", "login"}:
                    handle = "@" + match[1]
            valid_youtube = platform == "youtube" and re.fullmatch(r"/(?:channel/UC[\w-]+|@[\w.-]+)", path)
            valid_facebook = platform == "facebook" and bool(path)
            if handle or valid_youtube or valid_facebook:
                query = ""
                if platform == "facebook" and path == "/profile.php":
                    page_id = parse_qs(parsed.query).get("id", [""])[0]
                    if not page_id.isdigit():
                        return {}
                    query = urlencode({"id": page_id})
                result["profile_url"] = parsed._replace(query=query, fragment="").geturl()[:500]
                if handle:
                    result["handle"] = handle
    if result["handle"] and not re.fullmatch(r"@[^\s/@]+", result["handle"]):
        result["handle"] = ""
    if not result.get("profile_url") and not result.get("channel_id"):
        # YouTube's active-account header also carries a trusted local @ handle.
        if platform != "youtube" or not result["handle"]:
            return {}
    if not result["display_name"] and not result["handle"] and not result.get("channel_id"):
        return {}
    return result


def read_account_identity(page, platform):
    return normalize_identity(platform, page.url, page.evaluate(IDENTITY_SCRIPT, platform))


PANEL_SCRIPT = r"""({message, manual, suggestion}) => {
    let panel = document.getElementById('autopost-connection-panel');
    if (!panel) {
        panel = document.createElement('aside'); panel.id = 'autopost-connection-panel';
        panel.style.cssText = 'position:fixed;bottom:16px;right:16px;z-index:2147483647;background:#282828;color:#ececec;padding:16px;border:1px solid #555;border-radius:12px;max-width:360px;font:14px/1.5 sans-serif;box-shadow:0 8px 30px #0006';
        const title = document.createElement('strong'); title.textContent = 'Kết nối với AutoPost Pro';
        const status = document.createElement('p'); status.id = 'autopost-connection-message';
        const finish = document.createElement('button'); finish.textContent = 'Lưu tài khoản';
        const cancel = document.createElement('button'); cancel.textContent = 'Hủy';
        // Fallback only after automatic reading failed: the user types or confirms the name.
        const fallback = document.createElement('div'); fallback.id = 'autopost-manual-name'; fallback.hidden = true;
        const label = document.createElement('label'); label.textContent = 'Hoặc nhập tên trang/kênh:';
        label.style.cssText = 'display:block;margin-top:12px';
        const input = document.createElement('input'); input.type = 'text'; input.maxLength = 120;
        input.style.cssText = 'display:block;width:100%;box-sizing:border-box;margin-top:6px;padding:8px;border:1px solid #666;border-radius:8px;background:#1e1e1e;color:#ececec';
        const named = document.createElement('button'); named.textContent = 'Lưu với tên này';
        for (const button of [finish,cancel,named]) button.style.cssText = 'display:block;margin-top:10px;padding:10px;border:1px solid #666;border-radius:8px;background:#ececec;color:#202020;cursor:pointer';
        finish.onclick = () => window.__autopostConnection('capture');
        cancel.onclick = () => window.__autopostConnection('manual');
        named.onclick = () => window.__autopostConnection('named', input.value);
        input.onkeydown = event => { if (event.key === 'Enter') named.click(); };
        label.append(input); fallback.append(label, named);
        panel.append(title,status,finish,cancel,fallback); document.documentElement.append(panel);
    }
    panel.querySelector('#autopost-connection-message').textContent = message;
    const fallback = panel.querySelector('#autopost-manual-name');
    if (manual && fallback.hidden) {
        fallback.hidden = false;
        const input = fallback.querySelector('input');
        if (!input.value) input.value = suggestion || '';
    }
}"""

START_MESSAGES = {
    "facebook": "Đăng nhập, mở đúng fanpage (hoặc chọn trang trong Business Suite), rồi bấm Lưu tài khoản.",
}


def capture_connection(context, platform):
    """Read after an explicit finish click while the provider page is still open."""
    requested = {}

    def receive(source, action, value=None):
        requested.update(page=source["page"], action=action, value=value)

    context.expose_binding("__autopostConnection", receive)
    state = {"message": START_MESSAGES.get(platform, "Đăng nhập và chọn đúng kênh, sau đó bấm Lưu tài khoản."),
             "manual": False, "suggestion": ""}
    while context.pages:
        for page in list(context.pages):
            if urlparse(page.url).hostname not in PROVIDER_HOSTS.get(platform, ()):
                continue
            try:
                page.evaluate(PANEL_SCRIPT, state)
            except Exception:
                continue
        if requested:
            page = requested.pop("page")
            action = requested.pop("action")
            value = requested.pop("value", None)
            if action == "manual":
                return {}
            if action == "named":
                name = clean_text(value, 120)
                if name:
                    # Keep a verified Page URL when the current page has one; the name is the user's.
                    try:
                        verified = normalize_identity(platform, page.url, {"display_name": name, "profile_url": page.url})
                    except Exception:
                        verified = {}
                    identity = {"display_name": name, "manual": True}
                    if verified.get("profile_url"):
                        identity["profile_url"] = verified["profile_url"]
                    return identity
                state["message"] = "Nhập tên trang/kênh trước khi lưu."
                continue
            try:
                identity = read_account_identity(page, platform)
            except Exception:
                identity = {}
            if identity:
                return identity
            try:
                state["suggestion"] = clean_text(page.evaluate(SUGGEST_SCRIPT), 120)
            except Exception:
                state["suggestion"] = ""
            state["manual"] = True
            state["message"] = ("Chưa đọc được tên tự động. Mở trang hồ sơ/fanpage rồi bấm Lưu tài khoản để thử lại, "
                                "hoặc nhập tên bên dưới.")
        try:
            context.wait_for_event("close", timeout=750)
            break
        except Exception as error:
            if not isinstance(error, PlaywrightTimeoutError):
                break
    return {}
