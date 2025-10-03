import streamlit as st, feedparser, yaml, hashlib, io, csv, json, os
from bs4 import BeautifulSoup
from datetime import datetime, timezone
from urllib.parse import urlparse, quote_plus
from stance import stance_for_text, PARTY_ALIASES  # uses stance.py

st.set_page_config(page_title="InfoHub News — Ghana • Nigeria • South Africa", layout="wide")

# ---------- Reading List helpers ----------
READING_FILE = "reading_list.json"

if "saved" not in st.session_state:
    st.session_state["saved"] = []
if "selected_country" not in st.session_state:
    st.session_state["selected_country"] = None  # None = landing

def load_saved_from_disk():
    if os.path.exists(READING_FILE):
        try:
            with open(READING_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                st.session_state["saved"] = data
        except Exception:
            pass

def persist_saved_to_disk():
    try:
        with open(READING_FILE, "w", encoding="utf-8") as f:
            json.dump(st.session_state["saved"], f, ensure_ascii=False, indent=2)
    except Exception as e:
        st.warning(f"Couldn't save file: {e}")

def save_article(a: dict):
    if not any(x.get("id") == a.get("id") for x in st.session_state["saved"]):
        st.session_state["saved"].append({
            "id": a.get("id"),
            "title": a.get("title",""),
            "link": a.get("link",""),
            "source": a.get("source",""),
            "country": a.get("country",""),
            "polarity": a.get("polarity",""),
            "party": a.get("party",""),
            "type": a.get("type",""),
            "topic": a.get("topic",""),
            "time_ago": a.get("time_ago",""),
        })

def to_csv(rows: list) -> str:
    output = io.StringIO()
    fieldnames = ["title","link","source","country","polarity","party","type","topic","time_ago"]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for r in rows:
        writer.writerow({k: r.get(k, "") for k in fieldnames})
    return output.getvalue()

# Load any previously saved list (if file exists)
load_saved_from_disk()

# ---------- Core helpers ----------
@st.cache_data(ttl=600)
def load_sources():
    with open("config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f).get("feeds", [])

def fetch_feed(url):
    return feedparser.parse(url)

def clean_html(html):
    if not html:
        return ""
    return BeautifulSoup(html, "html.parser").get_text(" ", strip=True)

def parse_dt(e):
    try:
        if getattr(e, "published_parsed", None):
            return datetime(*e.published_parsed[:6], tzinfo=timezone.utc)
        if getattr(e, "updated_parsed", None):
            return datetime(*e.updated_parsed[:6], tzinfo=timezone.utc)
    except Exception:
        pass
    return None

def ago(dt):
    if not dt:
        return "unknown"
    s = int((datetime.now(timezone.utc) - dt).total_seconds())
    if s < 60: return f"{s}s ago"
    m = s // 60
    if m < 60: return f"{m}m ago"
    h = m // 60
    if h < 48: return f"{h}h ago"
    d = h // 24
    return f"{d}d ago"

def make_id(link, title):
    return hashlib.sha256((link + "|" + title).encode()).hexdigest()[:16]

def parse_stance_label(label: str):
    if label.startswith("Favors "):
        return ("Favors", label.replace("Favors ", "", 1))
    if label.startswith("Critical of "):
        return ("Critical", label.replace("Critical of ", "", 1))
    if label == "Mixed/Multiple Parties":
        return ("Mixed/Multiple Parties", None)
    return ("Neutral/Unclear", None)

# ---------- Collect items ----------
def collect(country: str | None = None):
    items, seen = [], set()
    for f in load_sources():
        if country and f.get("country") != country:
            continue
        data = fetch_feed(f["url"])
        for e in data.entries[:30]:
            title = (e.get("title") or "").strip()
            link  = (e.get("link") or "").strip()
            if not title or not link:
                continue
            uid = make_id(link, title)
            if uid in seen:
                continue
            seen.add(uid)

            raw_summary = e.get("summary") or e.get("description") or ""
            summary = clean_html(raw_summary)
            published = parse_dt(e)

            stance = stance_for_text(title, summary)
            polarity, party = parse_stance_label(stance.label)

            items.append({
                "id": uid,
                "title": title,
                "link": link,
                "summary": summary,
                "published": published,
                "time_ago": ago(published),
                "source": f.get("name") or urlparse(link).hostname,
                "type": f.get("type", "news"),
                "topic": f.get("default_topic", "mixed"),
                "country": f.get("country", ""),
                "stance_label": stance.label,
                "polarity": polarity,
                "party": party,   # called "Biasis" in UI
                "confidence": stance.confidence,
                "matched": stance.matched
            })
    items.sort(key=lambda x: x["published"] or datetime(1970,1,1,tzinfo=timezone.utc), reverse=True)
    return items

# ---------- Theme / CSS ----------
st.markdown("""
<style>
:root { --radius: 16px; }

/* Header "hero" band */
.hero{
  background: linear-gradient(90deg, #0ea5e9, #22c55e);
  padding: 22px 24px;
  border-radius: var(--radius);
  color:#fff;
  margin-bottom: 18px;
  box-shadow: 0 6px 20px rgba(0,0,0,.08);
}
.hero h1{ margin:0; font-size:30px; line-height:1.2; color:#fff; }
.hero p{ margin:8px 0 0 0; opacity:.95; }

/* Country cards on landing (bigger) */
.cc-grid{ display:grid; grid-template-columns: repeat(3,1fr); gap:18px; margin:12px 0 10px; }
@media(max-width:1100px){ .cc-grid{ grid-template-columns:1fr; } }
.card{ border-radius: 20px; height: 240px; padding: 22px 22px; color:#fff; display:flex; flex-direction:column; justify-content:center; box-shadow: 0 10px 26px rgba(0,0,0,.10); }
.card h2{ margin:0 0 8px 0; font-size:28px; color:#fff; }
.card p{ margin:0; opacity:.95; }
.gh{ background: linear-gradient(135deg, #ef4444, #f59e0b); }  /* Ghana: soft red->amber */
.ng{ background: linear-gradient(135deg, #047857, #10b981); }  /* Nigeria: deep->soft green */
.za{ background: linear-gradient(135deg, #2563eb, #60a5fa); }  /* South Africa: blues */

/* Colored chips row (inside country view) */
.chips{ display:flex; gap:8px; flex-wrap:wrap; margin:8px 0 14px; }
.chip{ padding:4px 10px; border-radius:999px; font-size:12px; font-weight:600; display:inline-flex; align-items:center; }
.chip.all{ background:#e5e7eb; color:#374151; }
.chip.polarity{ background:#bfdbfe; color:#1e3a8a; }
.chip.party{ background:#fecaca; color:#7f1d1d; }
.chip.type{ background:#d1fae5; color:#065f46; }
.chip.topic{ background:#e9d5ff; color:#5b21b6; }

/* Stronger filter labels */
.block-container label{ font-weight:600; color:#374151; }
</style>
""", unsafe_allow_html=True)

# ---------- HERO ----------
st.markdown("""
<div class="hero">
  <h1>InfoHub News — Ghana • Nigeria • South Africa</h1>
  <p>Aggregated headlines with simple stance hints. Click to read the original.</p>
</div>
""", unsafe_allow_html=True)

# ---------- LANDING (no country chosen) ----------
if st.session_state["selected_country"] is None:
    with st.sidebar:
        st.header("CONTACT DETAILS")
        st.write("**Address**")
        st.write("60 Newcombe Road, Southampton, UK, SO15 2FS")
        st.write("**Email**: infohubnewsglobal@gmail.com")
        st.write("**Contact**: (+233) 50244 1071")

    st.markdown(
        """
        <div class="cc-grid">
          <div class="card gh"><h2>Ghana News</h2><p>Politics • Business • Sports</p></div>
          <div class="card ng"><h2>Nigeria News</h2><p>Politics • Business • Sports</p></div>
          <div class="card za"><h2>South Africa News</h2><p>Politics • Business • Sports</p></div>
        </div>
        """,
        unsafe_allow_html=True
    )
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("Open Ghana", key="open_ghana"):
            st.session_state["selected_country"] = "Ghana"; st.rerun()
    with c2:
        if st.button("Open Nigeria", key="open_nigeria"):
            st.session_state["selected_country"] = "Nigeria"; st.rerun()
    with c3:
        if st.button("Open South Africa", key="open_za"):
            st.session_state["selected_country"] = "South Africa"; st.rerun()
    st.stop()

# ---------- COUNTRY VIEW ----------
country = st.session_state["selected_country"]

# Back + Refresh row
cols = st.columns([1,1,6,2])
with cols[0]:
    if st.button("← All countries"):
        st.session_state["selected_country"] = None; st.rerun()
with cols[1]:
    if st.button("🔄 Refresh"):
        st.cache_data.clear(); st.rerun()

# Fetch only that country's feeds
with st.spinner(f"Fetching latest {country} headlines..."):
    articles = collect(country)

# Build dynamic filter choices (country already fixed)
all_types = sorted({a["type"] for a in articles})
all_topics = sorted({a["topic"] for a in articles})
country_party_keys = [k for k in PARTY_ALIASES.keys() if k.startswith(f"{country}:")]
all_parties = ["Any"] + sorted(country_party_keys)
polarity_opts = ["All", "Favors", "Critical", "Neutral/Unclear", "Mixed/Multiple Parties"]

# Filters (NO Country filter here)
col1, col2, col3, col4, col5 = st.columns(5)
with col1:
    st.subheader(f"{country} News")  # <- no flag/letters
with col2:
    polarity_filter = st.selectbox("Polarity", polarity_opts, index=0)
with col3:
    party_filter = st.selectbox("Biasis", all_parties, index=0)  # renamed from Party
with col4:
    type_filter = st.selectbox("Type", ["All"] + all_types, index=0)
with col5:
    topic_filter = st.selectbox("Topic", ["All"] + all_topics, index=0)

q = st.text_input("Search title", "")

# --- Colored chips for current selections ---
def chip_html(name, value, kind):
    if value in ("All", "Any", "", None):
        return f'<span class="chip all">{name}: All</span>'
    safe_val = str(value).replace("&","&amp;").replace("<","&lt;").replace(">","&gt;")
    return f'<span class="chip {kind}">{name}: {safe_val}</span>'

chips = "".join([
    chip_html("Polarity", polarity_filter, "polarity"),
    chip_html("Biasis",   party_filter,    "party"),
    chip_html("Type",     type_filter,     "type"),
    chip_html("Topic",    topic_filter,    "topic"),
])
st.markdown(f'<div class="chips">{chips}</div>', unsafe_allow_html=True)

# Apply filters
filtered = []
for a in articles:
    if polarity_filter != "All" and a["polarity"] != polarity_filter:
        continue
    if party_filter != "Any" and a["party"] != party_filter:
        continue
    if type_filter != "All" and a["type"] != type_filter:
        continue
    if topic_filter != "All" and a["topic"] != topic_filter:
        continue
    if q and q.lower() not in a["title"].lower():
        continue
    filtered.append(a)

st.write(f"Showing **{len(filtered)}** of {len(articles)}")

# ---------- Sidebar: Reading List + CSV ----------
with st.sidebar:
    show_diag = st.checkbox("🔍 Show 'Why this label?' details", value=False)

    st.header("⭐ Reading List")
    st.caption(f"{len(st.session_state['saved'])} saved")

    filtered_csv = to_csv(filtered)
    st.download_button("⬇️ Download Filtered (CSV)", data=filtered_csv,
                       file_name="filtered_articles.csv", mime="text/csv")

    if st.session_state["saved"]:
        saved_csv = to_csv(st.session_state["saved"])
        st.download_button("⬇️ Download Reading List (CSV)", data=saved_csv,
                           file_name="reading_list.csv", mime="text/csv")
        colA, colB = st.columns(2)
        with colA:
            if st.button("💾 Save to file"):
                persist_saved_to_disk(); st.success("Saved to reading_list.json")
        with colB:
            if st.button("🧹 Clear list"):
                st.session_state["saved"].clear(); persist_saved_to_disk(); st.rerun()
    else:
        st.write("No saved articles yet.")

# Badge map
def stance_badge(a):
    if a["polarity"] == "Favors": return "✅ Favors"
    if a["polarity"] == "Critical": return "❌ Critical"
    if a["polarity"] == "Mixed/Multiple Parties": return "🟠 Mixed"
    return "⚪ Neutral"

# Share links (optional)
def share_links(title: str, link: str) -> str:
    t = quote_plus(title); u = quote_plus(link)
    return (
        f"[X](https://twitter.com/intent/tweet?text={t}&url={u}) • "
        f"[Facebook](https://www.facebook.com/sharer/sharer.php?u={u}) • "
        f"[WhatsApp](https://api.whatsapp.com/send?text={t}%20{u}) • "
        f"[LinkedIn](https://www.linkedin.com/sharing/share-offsite/?url={u})"
    )

# Render list
for a in filtered[:120]:
    st.markdown(f"### [{a['title']}]({a['link']})")
    party_text = f" • {a['party']}" if a["party"] else ""
    st.caption(
        f"{a['source']} • {a['time_ago']} • {stance_badge(a)}{party_text} "
        f"• {a['type']} • topic: {a['topic']} • conf {a['confidence']:.2f}"
    )
    if a["summary"]:
        st.write(a["summary"])

    st.markdown(share_links(a["title"], a["link"]))
    if st.button("⭐ Save to Reading List", key=f"save_{a['id']}"):
        save_article(a); st.success("Saved to Reading List")

    if show_diag:
        with st.expander("Why this label?"):
            if a["party"] and a["polarity"] in ("Favors", "Critical"):
                st.write(f"{a['polarity']} **{a['party']}**. Words: +{a['matched'].get('pos', [])}, -{a['matched'].get('neg', [])}.")
            elif a["party"]:
                st.write(f"Party mentioned (**{a['party']}**) but signals mixed/unclear.")
            elif a["matched"].get("pos") or a["matched"].get("neg"):
                st.write("No party mentioned; a few sentiment words were found.")
            else:
                st.write("No party or sentiment words detected.")
            st.json(a["matched"])

    st.divider()

st.info("Methodology: rule-based prototype. We link to original sources and only show RSS snippets.")
