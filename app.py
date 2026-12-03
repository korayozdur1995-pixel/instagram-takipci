import hmac
import os

from flask import Flask, Response, abort, jsonify, redirect, render_template_string, request, url_for

import db
from fetcher import _parse_count, parse_username

app = Flask(__name__)
db.init()

APP_PASSWORD = os.environ.get("APP_PASSWORD", "")
INGEST_TOKEN = os.environ.get("INGEST_TOKEN", "")


@app.before_request
def auth():
    if request.path == "/health":
        return
    if request.path.startswith("/api/"):
        given = request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
        if not (INGEST_TOKEN and hmac.compare_digest(given, INGEST_TOKEN)):
            return jsonify(error="yetkisiz"), 401
        return
    if not APP_PASSWORD:
        return
    a = request.authorization
    if not (a and hmac.compare_digest(a.password or "", APP_PASSWORD)):
        return Response("Giriş gerekli", 401, {"WWW-Authenticate": 'Basic realm="takipci"'})


@app.get("/health")
def health():
    return {"ok": True}


def fmt(n):
    return "—" if n is None else f"{n:,}".replace(",", ".")


def signed(n):
    if n is None:
        return ""
    return ("+" if n > 0 else "") + fmt(n) if n >= 0 else "-" + fmt(-n)


app.jinja_env.filters["fmt"] = fmt
app.jinja_env.filters["signed"] = signed


def history(pid: int):
    """Her gün için o günün son başarılı ölçümü (eskiden yeniye)."""
    rows = db.q(
        "SELECT checked_at, followers FROM checks WHERE profile_id=? AND followers IS NOT NULL ORDER BY checked_at",
        (pid,),
    )
    days = {}
    for r in rows:
        days[str(r["checked_at"])[:10]] = r["followers"]
    out, prev = [], None
    for d, n in days.items():
        out.append({"day": d, "followers": n, "diff": None if prev is None else n - prev})
        prev = n
    return out


def sparkline(points, w=640, h=160):
    vals = [p["followers"] for p in points]
    if len(vals) < 2:
        return ""
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1
    step = w / (len(vals) - 1)
    pts = " ".join(f"{i*step:.1f},{h - 8 - (v - lo) / span * (h - 16):.1f}" for i, v in enumerate(vals))
    return (
        f'<svg viewBox="0 0 {w} {h}" preserveAspectRatio="none" class="chart" role="img" '
        f'aria-label="Takipçi grafiği"><polyline points="{pts}" fill="none" stroke="var(--accent)" '
        f'stroke-width="2.5" vector-effect="non-scaling-stroke" stroke-linejoin="round"/></svg>'
    )


BASE = """<!doctype html><html lang="tr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Takipçi Takibi</title>
<style>
:root{--bg:#f6f5f2;--card:#fff;--fg:#1c1b19;--muted:#6b6862;--line:#e6e3dd;--accent:#c13584;--up:#1a7f4b;--down:#c0392b}
@media (prefers-color-scheme:dark){:root{--bg:#151413;--card:#1f1e1c;--fg:#f1efe9;--muted:#a19d95;--line:#33312d;--accent:#e86aa8;--up:#4cc38a;--down:#ff7a6b}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,-apple-system,sans-serif}
main{max-width:860px;margin:0 auto;padding:32px 16px}h1{font-size:24px;margin:0 0 4px}h1 a{color:inherit;text-decoration:none}
.sub{color:var(--muted);margin:0 0 24px}.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px;margin-bottom:16px}
form.add{display:flex;gap:8px;flex-wrap:wrap}input[type=text]{flex:1;min-width:200px;padding:10px 12px;border:1px solid var(--line);border-radius:8px;background:var(--bg);color:var(--fg);font:inherit}
button{padding:10px 14px;border:0;border-radius:8px;background:var(--accent);color:#fff;font:inherit;cursor:pointer}button.ghost{background:transparent;color:var(--muted);border:1px solid var(--line)}
table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:10px 8px;border-bottom:1px solid var(--line)}th{color:var(--muted);font-weight:500;font-size:13px}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}.up{color:var(--up)}.down{color:var(--down)}.muted{color:var(--muted)}.err{color:var(--down);font-size:13px}
.big{font-size:36px;font-weight:650;font-variant-numeric:tabular-nums}.chart{width:100%;height:160px;display:block}.row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.flash{padding:10px 12px;border-radius:8px;background:var(--card);border:1px solid var(--line);margin-bottom:16px}
@media (max-width:560px){.hide-sm{display:none}}
</style></head><body><main>
<h1><a href="/">📈 Instagram Takipçi Takibi</a></h1><p class="sub">Profiller her gün otomatik kontrol edilir.</p>
{% if msg %}<div class="flash">{{ msg }}</div>{% endif %}
{{ body|safe }}
</main></body></html>"""

INDEX = """
<div class="card"><form class="add" method="post" action="/profiles">
<input type="text" name="link" placeholder="https://www.instagram.com/kullaniciadi/" required>
<button>Takibe al</button></form></div>
<div class="card">
{% if rows %}<table><thead><tr><th>Profil</th><th class="num">Takipçi</th><th class="num">Son gün</th><th class="hide-sm">Son kontrol</th></tr></thead><tbody>
{% for r in rows %}<tr><td><a href="/p/{{ r.id }}">@{{ r.username }}</a></td>
<td class="num">{{ r.followers|fmt }}</td>
<td class="num {{ 'up' if r.diff and r.diff>0 else 'down' if r.diff and r.diff<0 else 'muted' }}">{{ r.diff|signed }}</td>
<td class="hide-sm muted">{{ r.last or 'henüz yok' }}{% if r.error %}<div class="err">{{ r.error }}</div>{% endif %}</td></tr>{% endfor %}
</tbody></table>
<p class="muted" style="margin:12px 0 0;font-size:13px">Sayılar her gün bu Mac'teki Chrome'dan okunup buraya gönderilir.</p>
{% else %}<p class="muted">Henüz profil yok. Yukarıya bir Instagram linki yapıştırın.</p>{% endif %}
</div>"""

DETAIL = """
<div class="card"><div class="row" style="justify-content:space-between">
<div><a href="https://www.instagram.com/{{ p.username }}/" target="_blank" rel="noopener">@{{ p.username }}</a>
<div class="big">{{ cur|fmt }}</div><div class="muted">takipçi{% if total is not none %} · toplam değişim <span class="{{ 'up' if total>0 else 'down' if total<0 else '' }}">{{ total|signed }}</span>{% endif %}</div></div>
<div class="row"><form method="post" action="/p/{{ p.id }}/delete" onsubmit="return confirm('Bu profil ve tüm geçmişi silinsin mi?')"><button class="ghost">Sil</button></form></div></div>
{% if last_error %}<p class="err">Son deneme hatası: {{ last_error }}</p>{% endif %}
</div>
{% if chart %}<div class="card">{{ chart|safe }}</div>{% endif %}
<div class="card">{% if hist %}<table><thead><tr><th>Gün</th><th class="num">Takipçi</th><th class="num">Değişim</th></tr></thead><tbody>
{% for h in hist|reverse %}<tr><td>{{ h.day }}</td><td class="num">{{ h.followers|fmt }}</td>
<td class="num {{ 'up' if h.diff and h.diff>0 else 'down' if h.diff and h.diff<0 else 'muted' }}">{{ h.diff|signed }}</td></tr>{% endfor %}
</tbody></table>{% else %}<p class="muted">Henüz ölçüm yok.</p>{% endif %}</div>"""


def page(tpl, **kw):
    body = render_template_string(tpl, **kw)
    return render_template_string(BASE, body=body, msg=request.args.get("msg"))


@app.get("/")
def index():
    rows = []
    for p in db.q("SELECT id, username FROM profiles ORDER BY username"):
        h = history(p["id"])
        last = db.q(
            "SELECT checked_at, error FROM checks WHERE profile_id=? ORDER BY checked_at DESC LIMIT 1", (p["id"],), one=True
        )
        rows.append({
            **p,
            "followers": h[-1]["followers"] if h else None,
            "diff": h[-1]["diff"] if h else None,
            "last": str(last["checked_at"])[:16] if last else None,
            "error": last["error"] if last else None,
        })
    return page(INDEX, rows=rows)


@app.post("/profiles")
def add_profile():
    try:
        u = parse_username(request.form.get("link", ""))
    except ValueError as e:
        return redirect(url_for("index", msg=str(e)))
    if not db.q("SELECT id FROM profiles WHERE username=?", (u,), one=True):
        db.q("INSERT INTO profiles (username) VALUES (?)", (u,))
    p = db.q("SELECT id, username FROM profiles WHERE username=?", (u,), one=True)
    msg = f"@{u} takibe alındı — ilk sayı bir sonraki Chrome kontrolünde gelecek"
    return redirect(url_for("detail", pid=p["id"], msg=msg))


@app.get("/p/<int:pid>")
def detail(pid):
    p = db.q("SELECT id, username FROM profiles WHERE id=?", (pid,), one=True) or abort(404)
    h = history(pid)
    last = db.q("SELECT error FROM checks WHERE profile_id=? ORDER BY checked_at DESC LIMIT 1", (pid,), one=True)
    return page(
        DETAIL, p=p, hist=h, chart=sparkline(h),
        cur=h[-1]["followers"] if h else None,
        total=(h[-1]["followers"] - h[0]["followers"]) if len(h) > 1 else None,
        last_error=last["error"] if last else None,
    )


@app.post("/p/<int:pid>/delete")
def delete(pid):
    db.q("DELETE FROM checks WHERE profile_id=?", (pid,))
    db.q("DELETE FROM profiles WHERE id=?", (pid,))
    return redirect(url_for("index", msg="Silindi"))


# --- Chrome görevinin kullandığı API (Bearer INGEST_TOKEN) ---

@app.get("/api/profiles")
def api_profiles():
    return jsonify(profiles=[p["username"] for p in db.q("SELECT username FROM profiles ORDER BY username")])


@app.post("/api/checks")
def api_checks():
    data = request.get_json(silent=True) or {}
    try:
        u = parse_username(str(data.get("username", "")))
    except ValueError as e:
        return jsonify(error=str(e)), 400
    p = db.q("SELECT id FROM profiles WHERE username=?", (u,), one=True)
    if not p:
        return jsonify(error="profil takipte değil"), 404
    if data.get("error"):
        db.q("INSERT INTO checks (profile_id, source, error) VALUES (?, 'chrome', ?)", (p["id"], str(data["error"])[:500]))
        return jsonify(ok=True, username=u, error=data["error"])
    try:
        n = _parse_count(str(data.get("followers", "")))
    except Exception:  # noqa: BLE001
        return jsonify(error="followers sayı değil"), 400
    db.q("INSERT INTO checks (profile_id, followers, source) VALUES (?, ?, 'chrome')", (p["id"], n))
    return jsonify(ok=True, username=u, followers=n)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 3000)))
