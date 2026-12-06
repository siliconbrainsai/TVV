Role & Objective: You are an expert Principal Full-Stack Web Developer and Regional Indian News Portal UI/UX Architect. Build a complete, production-ready, single-file responsive Digital News Website for daily live Telugu News ("తెలుగు వార్తా వేదిక" - Telugu Vaartha Vedika) in a self-contained `index.html` file using HTML5, Tailwind CSS (via CDN), and Vanilla JavaScript, ready for zero-build static hosting on GitHub Pages, Vercel, or Netlify.

1. Zero-Cost Live Telugu Feeds, Optional Free APIs, Fallback & Auto-Refresh:
   - Default Zero-Cost Feed: Query Google News Telugu RSS feeds (`https://news.google.com/rss/search?q=...&hl=te&gl=IN&ceid=IN:te`) across categories via `https://api.rss2json.com/v1/api.json` so live Telugu headlines load immediately without an API key.
   - Optional Free-Tier APIs: Provide a "Free API సెట్టింగ్స్" modal where users can optionally enter and persist (`localStorage`) free API keys for NewsData.io (`language=te`) or GNews.io (`lang=te`), with clear status indicators and a reset option.
   - Smart Fallback Engine: Maintain a realistic, structured fallback set of Telugu news items across all 7 categories so offline environments, network failures, or API rate limits degrade gracefully without breaking the layout or leaving empty views.
   - Auto-Refresh & IST Clock: Automatically refresh feeds every 15 minutes, provide a manual "తాజా వార్తలు" button, and display a live Indian Standard Time (`IST`) clock plus a "Last Updated" (`IST`) timestamp.

2. 100% Telugu Localization & Journalistic Typography:
   - Load Google Fonts: `Noto Sans Telugu` (weights 400, 600, 700) for body/UI text and `Ramabhadra` or `Tiro Telugu` for bold newspaper-style headlines.
   - Render all navigation labels, buttons, category tabs, timestamps, reader actions, loading/error states, and disclaimers in natural, journalistic Telugu.
   - Display current date and live digital time in the top utility bar.

3. Layout, Navigation, Discovery & Reader Experience:
   - Top Utility Bar: Live date/time, Dark/Light mode toggle (`డార్క్ మోడ్`) with persistent theme preference, and "Free API సెట్టింగ్స్" button.
   - Masthead & Breaking News Ticker: Classic authoritative masthead paired with a continuous scrolling red breaking news ticker (`బ్రేకింగ్ న్యూస్`) built from top headlines (pausable on hover).
   - Category Navigation Tabs: Filterable tabs for:
     1. అన్నీ (All / Top Stories)
     2. ఆంధ్రప్రదేశ్ (Andhra Pradesh)
     3. తెలంగాణ (Telangana)
     4. జాతీయం (National)
     5. సాంకేతికత & AI (Technology)
     6. క్రీడలు (Sports)
     7. సినిమా (Entertainment)
   - Hero Lead Story + Responsive Grid: Feature the lead story in a prominent hero card (thumbnail, source badge, publication time, headline, summary) followed by a responsive 3-column card grid for remaining stories.
   - Real-Time Search: Instant search input (`వార్తలను వెతకండి...`) filtering loaded articles in real time by Telugu or English keywords.
   - Article Reader Modal & Sharing: Clicking any article card opens a reader modal with headline, source, timestamp, summary/snippet, original source link (`పూర్తి వార్త చదవండి`), and one-click WhatsApp and X (Twitter) share links.

4. Reliability, Visual Polish & Extension Readiness:
   - Replace missing, blocked, or broken article images cleanly with deterministic, category-specific fallback thumbnails—never exposing broken image icons.
   - Include skeleton loading states during fetches, smooth hover/card transitions, and full mobile responsiveness.
   - Keep code modular and cleanly structured inside `index.html` so optional extensions (such as a Telugu E-Paper PDF viewer, Telugu Text-to-Speech "వార్తలు వినండి" playback, or a Python FastAPI RSS-caching backend) can be added cleanly.