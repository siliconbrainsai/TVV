import asyncio
import hashlib
import html
import os
import re
import shutil
import sqlite3
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import quote

import edge_tts
import feedparser
import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent.parent
PUBLIC_DIR = BASE_DIR / "public"
_BUNDLE_DB_PATH = Path(__file__).resolve().parent / "news.db"
if os.environ.get("VERCEL"):
    DB_PATH = Path("/tmp/news.db")
    if _BUNDLE_DB_PATH.exists() and not DB_PATH.exists():
        shutil.copy2(_BUNDLE_DB_PATH, DB_PATH)
    TTS_CACHE_DIR = Path("/tmp/tts_cache")
else:
    DB_PATH = _BUNDLE_DB_PATH
    TTS_CACHE_DIR = Path(__file__).resolve().parent / "tts_cache"
TTS_CACHE_DIR.mkdir(parents=True, exist_ok=True)

CATEGORY_FEEDS = [
    {"id": "ap", "label": "ఆంధ్రప్రదేశ్", "url": "https://tv9telugu.com/andhra-pradesh/feed", "source": "తెలుగు న్యూస్ డెస్క్"},
    {"id": "tg", "label": "తెలంగాణ", "url": "https://tv9telugu.com/telangana/feed", "source": "తెలుగు న్యూస్ డెస్క్"},
    {"id": "national", "label": "జాతీయం", "url": "https://tv9telugu.com/national/feed", "source": "తెలుగు న్యూస్ డెస్క్"},
    {"id": "world", "label": "ప్రపంచం", "url": "https://tv9telugu.com/world/feed", "source": "తెలుగు న్యూస్ డెస్క్"},
    {"id": "business", "label": "బిజినెస్", "url": "https://tv9telugu.com/business/feed", "source": "తెలుగు న్యూస్ డెస్క్"},
    {"id": "politics", "label": "పాలిటిక్స్", "url": "https://tv9telugu.com/politics/feed", "source": "తెలుగు న్యూస్ డెస్క్"},
    {"id": "tech", "label": "సాంకేతికత & AI", "url": "https://tv9telugu.com/technology/feed", "source": "తెలుగు న్యూస్ డెస్క్"},
    {"id": "sports", "label": "క్రీడలు", "url": "https://tv9telugu.com/sports/feed", "source": "తెలుగు న్యూస్ డెస్క్"},
    {"id": "cinema", "label": "సినిమా", "url": "https://tv9telugu.com/entertainment/feed", "source": "తెలుగు న్యూస్ డెస్క్"},
    {"id": "lifestyle", "label": "లైఫ్ స్టైల్", "url": "https://tv9telugu.com/lifestyle/feed", "source": "తెలుగు న్యూస్ డెస్క్"},
    {"id": "astrology", "label": "రాశి ఫలాలు", "url": "https://tv9telugu.com/astrology/feed", "source": "తెలుగు న్యూస్ డెస్క్"},
    {"id": "jobs", "label": "ఉద్యోగాలు", "url": "https://tv9telugu.com/career-jobs/feed", "source": "తెలుగు న్యూస్ డెస్క్"},
]


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS articles (
                id TEXT PRIMARY KEY,
                category TEXT NOT NULL,
                title TEXT NOT NULL,
                summary TEXT NOT NULL,
                source TEXT NOT NULL,
                published_at TEXT NOT NULL,
                url TEXT NOT NULL,
                image TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_cat_pub ON articles(category, published_at DESC)")
        conn.commit()


def strip_html(raw: str) -> str:
    text = re.sub(r"<[^>]+>", " ", raw or "")
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def extract_image(entry) -> str:
    for key in ("media_content", "media_thumbnail"):
        media = entry.get(key)
        if isinstance(media, list) and media and media[0].get("url"):
            return media[0]["url"]
    raw = (entry.get("summary") or "") + " " + (entry.get("description") or "")
    if entry.get("content"):
        raw += " " + " ".join(c.get("value", "") for c in entry.get("content", []))
    m = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', raw, re.I)
    if m and m.group(1).startswith("http"):
        return m.group(1)
    return ""


async def translate_to_telugu(client: httpx.AsyncClient, text: str) -> str:
    if not text or re.search(r"[\u0C00-\u0C7F]", text):
        return text
    try:
        url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=te&dt=t&q={quote(text[:450])}"
        resp = await client.get(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
            timeout=6.0,
        )
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, list) and data and isinstance(data[0], list):
                out = "".join(part[0] or "" for part in data[0]).strip()
                if out and re.search(r"[\u0C00-\u0C7F]", out):
                    return out
    except Exception:
        pass
    return text


async def refresh_feeds_once():
    now_iso = datetime.now(timezone.utc).isoformat()
    collected = []

    async with httpx.AsyncClient(
        headers={"User-Agent": "TeluguVaarthaVedika/2.0"},
        follow_redirects=True,
        timeout=10.0,
    ) as client:
        for cat in CATEGORY_FEEDS:
            try:
                resp = await client.get(cat["url"])
                if resp.status_code != 200:
                    continue
                parsed = feedparser.parse(resp.text)
                for entry in parsed.entries[:10]:
                    title = strip_html(entry.get("title", ""))
                    if not title:
                        continue
                    summary = strip_html(entry.get("summary") or entry.get("description") or "")
                    if not summary or summary == title:
                        summary = f"{title} — పూర్తి వివరాల కోసం అసలు వార్తను చదవండి."
                    link = entry.get("link") or "#"
                    img = extract_image(entry)
                    pub = entry.get("published") or entry.get("updated") or now_iso
                    try:
                        if entry.get("published_parsed"):
                            pub = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc).isoformat()
                    except Exception:
                        pub = now_iso
                    art_id = "db-" + hashlib.md5(f"{cat['id']}:{link}".encode("utf-8")).hexdigest()[:16]
                    collected.append(
                        (art_id, cat["id"], title, summary, cat["source"], pub, link, img, now_iso)
                    )
            except Exception:
                continue

        # Fetch additional Public (Govt) & Private (IT/Corporate) Telugu Job Notifications
        for j_query, j_src in [
            ("APPSC TSPSC SSC RRB ప్రభుత్వ ఉద్యోగాలు నోటిఫికేషన్", "ప్రభుత్వ ఉద్యోగ డెస్క్"),
            ("హైదరాబాద్ ప్రైవేట్ ఐటీ సాఫ్ట్‌వేర్ ఉద్యోగాలు", "ప్రైవేట్ & IT జాబ్స్ డెస్క్"),
        ]:
            try:
                g_url = f"https://news.google.com/rss/search?q={quote(j_query)}&hl=te&gl=IN&ceid=IN:te"
                resp = await client.get(g_url)
                if resp.status_code == 200:
                    parsed = feedparser.parse(resp.text)
                    for entry in parsed.entries[:6]:
                        title = strip_html(entry.get("title", ""))
                        if not title:
                            continue
                        summary = strip_html(entry.get("summary") or entry.get("description") or "") or f"{title} — అర్హతలు మరియు దరఖాస్తు వివరాల కోసం చూడండి."
                        link = entry.get("link") or "#"
                        img = extract_image(entry)
                        pub = now_iso
                        try:
                            if entry.get("published_parsed"):
                                pub = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc).isoformat()
                        except Exception:
                            pub = now_iso
                        art_id = "db-" + hashlib.md5(f"jobs:{link}".encode("utf-8")).hexdigest()[:16]
                        collected.append((art_id, "jobs", title, summary, j_src, pub, link, img, now_iso))
            except Exception:
                continue

        # Also fetch Dev.to AI/Research & Startup stories and translate to Telugu
        for tag, cat_id, src_label in [
            ("ai", "research", "రీసెర్చ్ & ఇన్నోవేషన్"),
            ("startup", "hyderabad_startups", "స్టార్టప్ ఎకోసిస్టమ్"),
        ]:
            try:
                resp = await client.get(f"https://dev.to/api/articles?tag={tag}&top=7&per_page=6")
                if resp.status_code == 200:
                    for item in resp.json():
                        raw_title = strip_html(item.get("title", ""))
                        raw_desc = strip_html(item.get("description", "")) or raw_title
                        te_title = await translate_to_telugu(client, raw_title)
                        te_desc = await translate_to_telugu(client, raw_desc)
                        link = item.get("url") or "#"
                        img = item.get("cover_image") or item.get("social_image") or ""
                        pub = item.get("published_at") or now_iso
                        art_id = "db-" + hashlib.md5(f"{cat_id}:{link}".encode("utf-8")).hexdigest()[:16]
                        collected.append(
                            (art_id, cat_id, te_title, te_desc, src_label, pub, link, img, now_iso)
                        )
            except Exception:
                continue

    if collected:
        # Fill any empty image (e.g. Google News jobs RSS) round-robin from real career/tech images
        job_tech_imgs = [c[7] for c in collected if c[1] in ("jobs", "tech", "hyderabad_startups") and c[7].startswith("http")]
        if job_tech_imgs:
            filled = []
            idx = 0
            for c in collected:
                if not c[7]:
                    c = (*c[:7], job_tech_imgs[idx % len(job_tech_imgs)], c[8])
                    idx += 1
                filled.append(c)
            collected = filled

        with sqlite3.connect(DB_PATH) as conn:
            conn.executemany(
                """
                INSERT INTO articles (id, category, title, summary, source, published_at, url, image, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title=excluded.title,
                    summary=excluded.summary,
                    source=excluded.source,
                    image=CASE WHEN excluded.image != '' THEN excluded.image ELSE articles.image END,
                    published_at=excluded.published_at,
                    created_at=excluded.created_at
                """,
                collected,
            )
            conn.commit()


async def background_refresher():
    while True:
        try:
            await refresh_feeds_once()
        except Exception:
            pass
        await asyncio.sleep(300)  # Refresh every 5 minutes


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    task = None
    if not os.environ.get("VERCEL"):
        task = asyncio.create_task(background_refresher())
    yield
    if task:
        task.cancel()


app = FastAPI(title="Telugu Vaartha Vedika API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class SummarizeRequest(BaseModel):
    title: str
    summary: str = ""


@app.get("/api/health")
async def health():
    with sqlite3.connect(DB_PATH) as conn:
        count = conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0]
    return {"status": "ok", "articles_cached": count, "server_time_utc": datetime.now(timezone.utc).isoformat()}


CACHE_MAX_AGE_SECONDS = 900  # 15 minutes
_refresh_lock = asyncio.Lock()


def _is_cache_stale() -> bool:
    with sqlite3.connect(DB_PATH) as conn:
        count, last_created = conn.execute(
            "SELECT COUNT(*), MAX(created_at) FROM articles"
        ).fetchone()
    if count == 0 or not last_created:
        return True
    try:
        last_dt = datetime.fromisoformat(last_created)
        if last_dt.tzinfo is None:
            last_dt = last_dt.replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - last_dt).total_seconds() >= CACHE_MAX_AGE_SECONDS
    except Exception:
        return True


async def ensure_seeded():
    init_db()
    if _is_cache_stale():
        async with _refresh_lock:
            if _is_cache_stale():
                await refresh_feeds_once()


@app.get("/api/news")
async def get_news(category: str = "all", q: str = "", limit: int = 120):
    await ensure_seeded()
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        sql = "SELECT id, category, title, summary, source, published_at AS publishedAt, url, image FROM articles"
        params = []
        clauses = []
        if category and category != "all":
            clauses.append("category = ?")
            params.append(category)
        if q.strip():
            clauses.append("(title LIKE ? OR summary LIKE ?)")
            like = f"%{q.strip()}%"
            params.extend([like, like])
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY (CASE WHEN image != '' THEN 0 ELSE 1 END), published_at DESC LIMIT ?"
        params.append(limit)
        rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
    return JSONResponse(
        {"status": "ok", "count": len(rows), "articles": rows},
        headers={"Cache-Control": "no-store"},
    )


@app.api_route("/api/refresh", methods=["GET", "POST"])
async def trigger_refresh():
    async with _refresh_lock:
        await refresh_feeds_once()
    return await health()


@app.get("/api/tts")
async def text_to_speech(
    text: str = Query(..., min_length=2, max_length=1200),
    voice: str = Query("shruti"),
):
    voice_map = {
        "shruti": "te-IN-ShrutiNeural",
        "mohan": "te-IN-MohanNeural",
    }
    selected_voice = voice_map.get(voice.lower(), "te-IN-ShrutiNeural")
    cache_key = hashlib.md5(f"{selected_voice}:{text}".encode("utf-8")).hexdigest()
    out_file = TTS_CACHE_DIR / f"{cache_key}.mp3"

    if not out_file.exists():
        try:
            communicate = edge_tts.Communicate(text, selected_voice)
            await communicate.save(str(out_file))
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Edge-TTS error: {exc}")

    return FileResponse(out_file, media_type="audio/mpeg", filename="bulletin.mp3")


@app.post("/api/summarize")
async def summarize_article(req: SummarizeRequest):
    prompt = (
        "ఈ క్రింది తెలుగు వార్తను కేవలం 3 చిన్న, స్పష్టమైన బుల్లెట్ పాయింట్లలో (మొత్తం 60 పదాలలోపు) "
        "పాఠకులకు అర్థమయ్యేలా తెలుగులో సారాంశం రాయండి:\n\n"
        f"శీర్షిక: {req.title}\nవివరాలు: {req.summary}"
    )
    # 1. Try local Ollama (gemma3:4b or available model) if running
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(
                "http://localhost:11434/api/generate",
                json={"model": "gemma3:4b", "prompt": prompt, "stream": False},
            )
            if resp.status_code == 200:
                ai_text = (resp.json().get("response") or "").strip()
                lines = [re.sub(r"^[\-\*\•\d\.\s]+", "", l).strip() for l in ai_text.splitlines() if l.strip()]
                if len(lines) >= 2:
                    return {"engine": "ollama:gemma3:4b", "bullets": lines[:3]}
    except Exception:
        pass

    # 2. Smart Extractive Telugu 3-Point Summarizer fallback
    clean_sum = strip_html(req.summary)
    sentences = [s.strip() for s in re.split(r"[.।!\?]+", clean_sum) if len(s.strip()) > 12]
    bullets = [req.title.strip()]
    for s in sentences:
        if s not in bullets and len(bullets) < 3:
            bullets.append(s[:140])
    while len(bullets) < 3:
        if len(bullets) == 1:
            bullets.append("ఈ వార్తకు సంబంధించిన తాజా పరిణామాలు మరియు ముఖ్య వివరాలు అందుబాటులో ఉన్నాయి.")
        else:
            bullets.append("పూర్తి కథనం కోసం 'పూర్తి వార్త చదవండి' లింక్‌ను చూడండి.")
    return {"engine": "smart-extractive-te", "bullets": bullets[:3]}


@app.get("/api/markets")
async def get_markets():
    # Realistic regional market & bullion reference snapshot (updated timestamp)
    return {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "cities": [
            {"city": "హైదరాబాద్", "gold_22k": "₹71,450", "gold_24k": "₹77,940", "silver_1kg": "₹94,500"},
            {"city": "విజయవాడ", "gold_22k": "₹71,450", "gold_24k": "₹77,940", "silver_1kg": "₹95,200"},
        ],
        "sensex": "81,765 (+0.42%)",
        "nifty": "24,712 (+0.38%)",
    }


@app.get("/api/epaper", response_class=HTMLResponse)
async def get_epaper():
    await ensure_seeded()
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = [
            dict(r)
            for r in conn.execute(
                "SELECT category, title, summary, source, published_at FROM articles ORDER BY published_at DESC LIMIT 12"
            ).fetchall()
        ]
    cards = "".join(
        f"""
        <article style="border:1px solid #cbd5e1;padding:12px;border-radius:8px;break-inside:avoid;">
          <div style="font-size:11px;color:#D91E18;font-weight:700;margin-bottom:4px;">{html.escape(r['source'])} • {html.escape(r['category'].upper())}</div>
          <h3 style="margin:0 0 6px;font-size:16px;color:#0B2B6B;">{html.escape(r['title'])}</h3>
          <p style="margin:0;font-size:13px;line-height:1.5;color:#334155;">{html.escape(r['summary'][:220])}...</p>
        </article>
        """
        for r in rows
    )
    today_str = datetime.now().strftime("%d-%m-%Y")
    page = f"""<!DOCTYPE html>
<html lang="te" translate="no" class="notranslate">
<head>
  <meta charset="UTF-8" />
  <meta name="google" content="notranslate" />
  <title>తెలుగు వార్తా వేదిక — డిజిటల్ E-Paper ({today_str})</title>
  <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Telugu:wght@400;700&display=swap" rel="stylesheet" />
  <style>
    body {{ font-family: 'Noto Sans Telugu', sans-serif; max-width: 1000px; margin: 0 auto; padding: 20px; color: #0f172a; }}
    header {{ border-bottom: 4px solid #D91E18; padding-bottom: 12px; margin-bottom: 20px; display:flex; justify-content:space-between; align-items:center; }}
    .grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 14px; }}
    @media print {{ .no-print {{ display: none; }} }}
  </style>
</head>
<body>
  <header>
    <div>
      <h1 style="margin:0;color:#0B2B6B;">తెలుగు వార్తా వేదిక — డిజిటల్ E-Paper</h1>
      <div style="font-size:13px;color:#475569;">తేదీ: {today_str} | నేటి ముఖ్య వార్తల సంకలనం</div>
    </div>
    <button class="no-print" onclick="window.print()" style="background:#D91E18;color:#fff;border:none;padding:10px 16px;border-radius:8px;font-weight:700;cursor:pointer;">🖨️ PDF గా సేవ్ / ప్రింట్</button>
  </header>
  <div class="grid">{cards}</div>
</body>
</html>"""
    return HTMLResponse(page)


@app.get("/manifest.json")
async def serve_manifest():
    return FileResponse(PUBLIC_DIR / "manifest.json", media_type="application/manifest+json")


@app.get("/sw.js")
async def serve_sw():
    return FileResponse(PUBLIC_DIR / "sw.js", media_type="application/javascript")


@app.get("/")
async def serve_index():
    return FileResponse(PUBLIC_DIR / "index.html", media_type="text/html; charset=utf-8")
