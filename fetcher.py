"""Instagram link ve sayı çözümleme. Sayılar sunucuda çekilmez; Chrome görevi /api/checks'e gönderir."""
import re
import urllib.parse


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
    """'1,234' / '1.234' / '12.5K' / '1,2 Mn' / '3M' / 1234 -> int"""
    t = str(txt).strip().replace(" ", " ")
    m = re.fullmatch(r"([\d.,]+)\s*([KkMmBb]|Mn|bin|Bin)?", t)
    if not m:
        raise ValueError(f"Sayı çözümlenemedi: {txt!r}")
    num, suf = m.group(1), (m.group(2) or "").lower()
    if suf:
        num = num.replace(",", ".")
        mult = {"k": 1e3, "bin": 1e3, "m": 1e6, "mn": 1e6, "b": 1e9}[suf]
        return int(round(float(num) * mult))
    return int(re.sub(r"[.,]", "", num))
