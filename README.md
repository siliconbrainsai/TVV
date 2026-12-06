# తెలుగు వార్తా వేదిక (Telugu Vaartha Vedika)

A production-ready, zero-build, responsive Digital Telugu News Portal inspired by the broadcast-news GUI of **TV9 Telugu** (`tv9telugu.com`), built as a self-contained `index.html` using HTML5, Tailwind CSS (CDN), and Vanilla JavaScript.

## Features

- **TV9-Inspired Broadcast GUI**: Deep navy (`#0B2B6B`) and broadcast red (`#D91E18`) masthead, sticky category bar, continuous scrolling **బ్రేకింగ్ న్యూస్ (Breaking News)** ticker, Hero Lead Story + **తాజా వార్తలు** rolling sidebar, Dark Studio **ఆడియో బులెటిన్ ("వార్తలు వినండి")** player, and a responsive 3-column news grid.
- **Zero-Cost Live Telugu Feeds**: Fetches live Google News Telugu RSS feeds (`hl=te&gl=IN&ceid=IN:te`) via `api.rss2json.com` with no API key required.
- **Optional Free APIs**: Built-in **Free API సెట్టింగ్స్** modal supporting **NewsData.io** (`language=te`) and **GNews.io** (`lang=te`), persisted in `localStorage`.
- **Smart Fallback & Deterministic Thumbnails**: Gracefully falls back to realistic Telugu articles across all 7 categories (`అన్నీ`, `ఆంధ్రప్రదేశ్`, `తెలంగాణ`, `జాతీయం`, `సాంకేతికత & AI`, `క్రీడలు`, `సినిమా`) and replaces broken/missing images with category-specific SVG thumbnails.
- **100% Telugu Localization**: Uses `Noto Sans Telugu` & `Ramabhadra` Google Fonts, live IST digital clock, Telugu date & relative timestamps, Dark/Light mode toggle, real-time search, Article Reader modal, Telugu Text-to-Speech, and WhatsApp / X sharing.
- **Auto-Refresh**: Refreshes feeds automatically every 15 minutes with a manual **తాజా వార్తలు** refresh button.

## Local Preview

Open `index.html` directly in any modern browser, or serve locally:

```bash
# Using Python
python -m http.server 8080

# Or using Node.js
npx serve .
```

Then visit `http://localhost:8080`.

## Zero-Build Deployment

- **GitHub Pages**: Push to a repository and enable Pages from the `main` branch root (`/`).
- **Vercel**: Run `vercel --prod` (uses `vercel.json`).
- **Netlify**: Drag and drop the folder or connect the repo (uses `netlify.toml`).
