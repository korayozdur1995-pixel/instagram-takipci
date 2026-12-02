"""Instagram takipçi sayısını getirir.

Öncelik:
1. Resmi Instagram Graph API (business_discovery) — IG_ACCESS_TOKEN ve IG_USER_ID
   ortam değişkenleri tanımlıysa. Yalnızca işletme/içerik üreticisi hesapları için çalışır.
2. Herkese açık profil sayfasındaki og:description meta etiketi.
"""
import html
import json
import os
import re
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
GRAPH_VERSION = os.environ.get("IG_GRAPH_VERSION", "v21.0")


class FetchError(Exception):
    pass


def parse_username(link: str) -> str:
    """https://www.instagram.com/kullanici/?hl=tr  ->  kullanici  (düz kullanıcı adını da kabul eder)."""
    s = link.strip()
    if s.startswith("@"):
        s = s[1:]
    if "instagram.com" in s:
        if not s.startswith("http"):
            s = "https://" + s
        path = urllib.parse.urlparse(s).path
        parts = [p for p in path.split("/") if p]
        if not parts:
            raise ValueError("Linkte kullanıcı adı yok")
        s = parts[0]
    s = s.lower()
    if not re.fullmatch(r"[a-z0-9._]{1,30}", s) or s in {"p", "reel", "reels", "stories", "explore", "accounts"}:
        raise ValueError("Geçersiz Instagram kullanıcı adı")
    return s


def _parse_count(txt: str) -> int:
    """'1,234' / '1.234' / '12.5K' / '1,2 Mn' / '3M' -> int"""
    t = txt.strip().replace(" ", " ")
    m = re.fullmatch(r"([\d.,]+)\s*([KkMmBb]|Mn|B|bin|Bin)?", t)
    if not m:
        raise FetchError(f"Sayı çözümlenemedi: {txt!r}")
    num, suf = m.group(1), (m.group(2) or "").lower()
    if suf:
        num = num.replace(",", ".")
        mult = {"k": 1e3, "bin": 1e3, "m": 1e6, "mn": 1e6, "b": 1e9}[suf]
        return int(round(float(num) * mult))
    return int(re.sub(r"[.,]", "", num))


def _get(url: str, headers=None) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        raise FetchError(f"HTTP {e.code}") from e
    except Exception as e:  # noqa: BLE001
        raise FetchError(str(e)) from e


def fetch_graph(username: str) -> int:
    token, uid = os.environ["IG_ACCESS_TOKEN"], os.environ["IG_USER_ID"]
    fields = f"business_discovery.username({username}){{followers_count}}"
    url = f"https://graph.facebook.com/{GRAPH_VERSION}/{uid}?" + urllib.parse.urlencode(
        {"fields": fields, "access_token": token}
    )
    data = json.loads(_get(url))
    try:
        return int(data["business_discovery"]["followers_count"])
    except (KeyError, TypeError) as e:
        raise FetchError(f"Graph API yanıtı beklenmedik: {str(data)[:200]}") from e


def fetch_public(username: str) -> int:
    page = _get(f"https://www.instagram.com/{username}/")
    m = re.search(r'<meta[^>]+(?:property|name)="og:description"[^>]+content="([^"]+)"', page) or re.search(
        r'<meta[^>]+content="([^"]+)"[^>]+(?:property|name)="og:description"', page
    )
    if not m:
        raise FetchError("Profil sayfasında takipçi bilgisi bulunamadı (giriş duvarı ya da engel olabilir)")
    desc = html.unescape(m.group(1))
    c = re.search(r"([\d.,]+\s*(?:[KkMmBb]|Mn|bin|Bin)?)\s*(?:Followers|Follower|takipçi|Takipçi)", desc)
    if not c:
        raise FetchError(f"Açıklamada takipçi sayısı yok: {desc[:120]!r}")
    return _parse_count(c.group(1))


def fetch_followers(username: str) -> tuple[int, str]:
    if os.environ.get("FAKE_FETCH"):  # yerel test
        import random
        return random.randint(1000, 1100), "fake"
    if os.environ.get("IG_ACCESS_TOKEN") and os.environ.get("IG_USER_ID"):
        try:
            return fetch_graph(username), "graph"
        except FetchError:
            pass
    return fetch_public(username), "public"
