"""SBDC Co-Counseling Finder — South-West Texas Border SBDC network.

Advisors upload the results file from the Advisor Competency Self-Assessment.
Only their strong topics (level 2-4) are kept, so other centers can find
the right advisor to co-counsel a client.
"""
from __future__ import annotations

import html
import re
from urllib.parse import quote

import pandas as pd
import streamlit as st

import storage
from strengths import (
    LEVELS,
    MIN_RATED,
    FileProblem,
    advisor_name_in,
    keyword_match,
    load_yaml,
    read_assessment,
    strengths_only,
    topic_scores,
    topics_table,
)

st.set_page_config(page_title="SBDC Co-Counseling Finder", page_icon="🤝", layout="wide")

NAVY = "#14233F"
TEAL = "#1E7C86"
TIER_COLORS = ["#3566B0", "#1E9C8C", "#D98E1E", "#7A55B3"]
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@st.cache_data
def framework_data():
    fw = load_yaml("competencies.yaml")
    return topics_table(fw)


@st.cache_data
def centers_data() -> list[dict]:
    return load_yaml("centers.yaml")["centers"]


@st.cache_data
def need_areas_data() -> dict[str, list[str]]:
    return load_yaml("need_areas.yaml")["need_areas"]


TOPICS = framework_data()
CENTERS = centers_data()
NEEDS = need_areas_data()
BAD_NEED_TOPICS = sorted({t for ts in NEEDS.values() for t in ts} - set(TOPICS["topic"]))
CENTER_NAMES = [c["name"] for c in CENTERS]
TOPIC_ORDER = {t: i for i, t in enumerate(TOPICS["topic"])}


def esc(text) -> str:
    return html.escape(str(text if text is not None else ""))


def tier_color(n: int) -> str:
    return TIER_COLORS[int(n) % len(TIER_COLORS)]


def badge(level: int) -> str:
    lv = LEVELS[int(level)]
    return (f'<span class="lvl" style="background:{lv["bg"]};color:{lv["color"]}">'
            f'{int(level)} · {esc(lv["short"])}</span>')


def short_center(name: str) -> str:
    return re.sub(r"\s*SBDC\b", "", name).strip()


def mailto(emails: list[str], topic: str = "") -> str:
    subject = "Co-counseling request" + (f" – {topic}" if topic else "")
    return f"mailto:{quote(','.join(emails), safe='@,')}?subject={quote(subject)}"


# ---------------------------------------------------------------- styles
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
.stApp, .stApp *:not([data-testid="stIconMaterial"]):not([class*="material-symbols"]) {{
  font-family: 'Inter', system-ui, -apple-system, sans-serif;
}}
.block-container {{ padding-top: 2rem; max-width: 1150px; }}
h1, h2, h3, h4 {{ color: {NAVY}; letter-spacing: -0.01em; }}
.hero {{
  background: linear-gradient(120deg, {NAVY} 0%, #1E3F6E 55%, {TEAL} 100%);
  color: #fff; border-radius: 18px; padding: 28px 32px; margin-bottom: 18px;
  box-shadow: 0 10px 30px rgba(20,35,63,.18);
}}
.hero h1 {{ color: #fff; font-size: 2rem; font-weight: 800; margin: 0 0 6px 0; padding: 0; }}
.hero p {{ color: rgba(255,255,255,.85); margin: 0 0 18px 0; font-size: 1rem; max-width: 760px; }}
.hero .stats {{ display: flex; gap: 34px; flex-wrap: wrap; }}
.hero .stat b {{ display: block; font-size: 1.6rem; font-weight: 800; }}
.hero .stat span {{ font-size: .76rem; text-transform: uppercase; letter-spacing: .06em; opacity: .78; }}
.stTabs [data-baseweb="tab-list"] {{ gap: 6px; }}
.stTabs [data-baseweb="tab"] {{ font-weight: 600; padding: 8px 14px; }}

.callout {{ display:flex; gap: 16px; align-items:flex-start; border-radius: 14px; padding: 16px 22px;
  margin: 10px 0 14px 0; background: #E3F3F4; border: 2px solid #9FD3D6; border-left: 8px solid {TEAL}; }}
.callout .ic {{ font-size: 1.6rem; line-height: 1; margin-top: 2px; }}
.callout .ttl {{ font-weight: 800; font-size: 1.08rem; color: #0F5560; margin-bottom: 4px; }}
.callout ol, .callout p {{ margin: 0; color: #1F3B45; font-size: .97rem; }}
.callout ol {{ padding-left: 1.2rem; }}
.callout li {{ margin: 3px 0; }}
.callout.private {{ background:#F3EEFB; border-color:#CDBDEA; border-left-color:#7A55B3; }}
.callout.private .ttl {{ color:#4B2F7A; }}
.callout.warn {{ background:#FFF5E1; border-color:#F2C46D; border-left-color:#D98E1E; }}
.callout.warn .ttl {{ color:#8A4B06; }}

.lvl {{ display:inline-block; font-size:.76rem; font-weight:700; padding: 3px 10px; border-radius: 99px;
  white-space: nowrap; }}
.tierpill {{ display:inline-block; font-size:.68rem; font-weight:700; letter-spacing:.07em; color:#fff;
  padding: 2px 9px; border-radius: 99px; text-transform: uppercase; }}

.tcard {{ background:#fff; border:1px solid #E5E9F0; border-left: 6px solid var(--c); border-radius: 14px;
  padding: 16px 20px 8px 20px; margin: 0 0 14px 0; box-shadow: 0 2px 10px rgba(20,35,63,.05); }}
.tcard .top {{ display:flex; justify-content:space-between; align-items:flex-start; gap: 14px; }}
.tcard .nm {{ font-weight: 700; color:{NAVY}; font-size: 1.08rem; margin: 6px 0 2px 0; }}
.tcard .cat {{ color:#66738A; font-size:.8rem; }}
.tcard .def {{ color:#47546B; font-size:.88rem; margin: 6px 0 8px 0; line-height: 1.45; }}
.tcard .all {{ font-size:.82rem; font-weight:600; color:{TEAL}; text-decoration:none; white-space:nowrap;
  border:1px solid #9FD3D6; border-radius: 10px; padding: 5px 10px; background:#F2FAFA; }}
.arow {{ display:grid; grid-template-columns: minmax(0,1.1fr) minmax(0,1.2fr) auto minmax(0,1.3fr);
  gap: 12px; align-items:center; padding: 9px 0; border-top: 1px solid #EEF1F6; font-size:.9rem; }}
.arow .n {{ font-weight: 600; color:{NAVY}; }}
.arow .c {{ color:#55627A; }}
.arow a {{ color:{TEAL}; text-decoration:none; overflow:hidden; text-overflow:ellipsis; }}

.acard {{ background:#fff; border:1px solid #E5E9F0; border-radius: 14px; padding: 16px 20px;
  margin: 0 0 14px 0; box-shadow: 0 2px 10px rgba(20,35,63,.05); }}
.acard .hd {{ display:flex; justify-content:space-between; gap: 12px; flex-wrap: wrap; align-items: baseline; }}
.acard .n {{ font-weight: 700; color:{NAVY}; font-size:1.08rem; }}
.acard .c {{ color:#55627A; font-size:.88rem; }}
.acard a {{ color:{TEAL}; text-decoration:none; font-weight:600; font-size:.9rem; }}
.chips {{ display:flex; flex-wrap:wrap; gap: 6px; margin-top: 10px; }}
.chip {{ font-size:.8rem; padding: 4px 10px; border-radius: 99px; font-weight: 600; }}

.ccard {{ background:#fff; border:1px solid #E5E9F0; border-top: 4px solid {TEAL}; border-radius: 14px;
  padding: 16px 18px; height: 100%; box-shadow: 0 2px 10px rgba(20,35,63,.05); margin-bottom: 14px; }}
.ccard .n {{ font-weight:700; color:{NAVY}; font-size: 1rem; line-height:1.3; }}
.ccard .city {{ color:#66738A; font-size:.82rem; margin: 2px 0 10px 0; }}
.ccard .ln {{ font-size:.86rem; color:#33415C; margin: 2px 0; }}
.ccard a {{ color:{TEAL}; text-decoration:none; }}
.ccard .st {{ display:flex; gap: 18px; margin-top: 12px; padding-top: 10px; border-top:1px solid #EEF1F6; }}
.ccard .st b {{ display:block; font-size:1.25rem; color:{NAVY}; }}
.ccard .st span {{ font-size:.72rem; color:#7A869C; text-transform:uppercase; letter-spacing:.05em; }}

.legend {{ display:flex; gap: 10px; flex-wrap: wrap; margin: 4px 0 6px 0; }}
.leg {{ border-radius: 12px; padding: 10px 14px; flex: 1; min-width: 200px; }}
.leg b {{ display:block; font-size: .95rem; }}
.leg span {{ font-size: .82rem; }}
.preview-row {{ display:flex; justify-content:space-between; align-items:center; gap: 12px; padding: 8px 0;
  border-bottom:1px solid #EEF1F6; font-size:.92rem; }}
.preview-row .tn {{ font-weight:600; color:{NAVY}; }}
.preview-row .tc {{ font-size:.76rem; color:#7A869C; }}
.empty {{ text-align:center; color:#66738A; padding: 36px 10px; background:#fff; border:1px dashed #CCD4E0;
  border-radius: 14px; }}
[data-testid="stButtonGroup"] button {{ border-radius: 10px !important; }}
[data-testid="stButtonGroup"] button[aria-checked="true"] {{
  background: {TEAL} !important; border-color: {TEAL} !important; color: #fff !important; }}
[data-testid="stButtonGroup"] button[aria-checked="true"] * {{ color: #fff !important; }}
@media (max-width: 760px) {{ .arow {{ grid-template-columns: 1fr 1fr; }} }}
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------- optional password
def password_ok() -> bool:
    try:
        pw = st.secrets.get("app_password", "")
    except Exception:  # noqa: BLE001 - no secrets file
        pw = ""
    if not pw or st.session_state.get("auth_ok"):
        return True
    st.markdown('<div class="hero"><h1>🤝 SBDC Co-Counseling Finder</h1>'
                '<p>For South-West Texas Border SBDC network staff.</p></div>', unsafe_allow_html=True)
    entered = st.text_input("Network password", type="password")
    if entered:
        if entered == pw:
            st.session_state["auth_ok"] = True
            st.rerun()
        st.error("That password isn't right.")
    return False


if not password_ok():
    st.stop()


# ---------------------------------------------------------------- data
try:
    DATA = storage.load_all()
    LOAD_ERROR = ""
except Exception as e:  # noqa: BLE001 - show a friendly message instead of a crash
    DATA = pd.DataFrame(columns=storage.COLUMNS)
    LOAD_ERROR = str(e)

n_adv = DATA["email"].nunique()
n_centers = DATA["center"].nunique()
n_topics = DATA["topic"].nunique()
n_teach = int((DATA["level"] == 4).sum())

st.markdown(f"""
<div class="hero">
  <h1>🤝 SBDC Co-Counseling Finder</h1>
  <p>Find an advisor anywhere in the South-West Texas Border SBDC network who is strong in what your
     client needs, and invite them to co-counsel. Advisors share only their strengths. Nobody's gaps are shown.</p>
  <div class="stats">
    <div class="stat"><b>{n_adv}</b><span>Advisors sharing</span></div>
    <div class="stat"><b>{n_centers} / {len(CENTERS)}</b><span>Centers represented</span></div>
    <div class="stat"><b>{n_topics} / {len(TOPICS)}</b><span>Topics covered</span></div>
    <div class="stat"><b>{n_teach}</b><span>"Can teach" strengths</span></div>
  </div>
</div>
""", unsafe_allow_html=True)

if LOAD_ERROR:
    st.error("We couldn't reach the shared Google Sheet, so the list is empty right now. "
             "Check the app's Secrets and that the sheet is shared with the service account.\n\n"
             f"Details: {LOAD_ERROR}")

tab_find, tab_share, tab_cov, tab_centers, tab_help = st.tabs(
    ["🔎 Find a co-counselor", "⬆️ Share my strengths", "🗺️ Network coverage", "🏢 Centers", "ℹ️ How it works"])

LEVEL_OPTIONS = [2, 3, 4]
LEVEL_FMT = {2: "2+ · Some experience or better", 3: "3+ · Uses regularly or better", 4: "4 · Can teach"}


def legend_html() -> str:
    return '<div class="legend">' + "".join(
        f'<div class="leg" style="background:{v["bg"]};color:{v["color"]}">'
        f'<b>{k} · {esc(v["short"])}</b><span>{esc(v["long"])} ({esc(v["range"])})</span></div>'
        for k, v in sorted(LEVELS.items(), reverse=True)) + "</div>"


# ================================================================ FIND
with tab_find:
    if DATA.empty:
        st.markdown('<div class="empty"><b>No advisors have shared their strengths yet.</b><br>'
                    'Be the first: open the <b>⬆️ Share my strengths</b> tab.</div>', unsafe_allow_html=True)
    else:
        if BAD_NEED_TOPICS:
            st.warning("These topics in data/need_areas.yaml don't match any topic name: "
                       + ", ".join(BAD_NEED_TOPICS))
        f1, f2 = st.columns([1.6, 1])
        need = f1.selectbox("What does your client need?", ["Any need"] + list(NEEDS), key="need")
        tier_opts = ["All tiers"] + [f"Tier {n}: {name}" for n, name in
                                     TOPICS[["tier_num", "tier_name"]].drop_duplicates().values]
        tier_pick = f2.selectbox("Client's stage (tier)", tier_opts, key="tier_pick")
        f3, f4 = st.columns([1.6, 1])
        query = f3.text_input("Or search by keyword",
                              placeholder="e.g. cyber, CRM, SBA loan, inventory, pricing, export", key="q")
        centers_pick = f4.multiselect("Centers", CENTER_NAMES, key="centers_pick",
                                      placeholder="All centers")

        pool = TOPICS
        if need != "Any need":
            pool = pool[pool["topic"].isin(NEEDS[need])]
        if tier_pick != "All tiers":
            pool = pool[pool["tier_num"] == int(tier_pick.split(":")[0].split()[1])]
        pool = pool[keyword_match(pool, query)]

        f5, f6 = st.columns([1.6, 1])
        picked = f5.multiselect(f"Topics ({len(pool)} match)", pool["topic"].tolist(), key="topics_pick",
                                placeholder="All matching topics, or pick specific ones")
        view = f6.segmented_control("View", ["By topic", "By advisor"], default="By topic", key="view") \
            or "By topic"
        min_level = st.segmented_control("Show advisors at level", LEVEL_OPTIONS, default=3,
                                         format_func=lambda x: LEVEL_FMT[x], key="min_level") or 3

        topics_sel = pool if not picked else pool[pool["topic"].isin(picked)]
        hits = DATA[DATA["topic"].isin(topics_sel["topic"]) & (DATA["level"] >= min_level)]
        if centers_pick:
            hits = hits[hits["center"].isin(centers_pick)]

        if pool.empty:
            st.markdown(f'<div class="empty">No topic matches these filters' + (f' (keyword <b>{esc(query)}</b>)' if query else "") + '. '
                        'Try another word (for example <i>marketing</i>, <i>credit</i>, <i>operations</i>), '
                        'or clear the search and choose a topic from the list.</div>', unsafe_allow_html=True)
        elif hits.empty:
            st.markdown('<div class="empty"><b>No advisor matches yet.</b><br>Try level <b>2+</b>, '
                        'remove the center filter, or broaden the search.</div>', unsafe_allow_html=True)
        else:
            st.caption(f"**{hits['email'].nunique()} advisor(s)** across **{hits['topic'].nunique()} topic(s)** "
                       "· click an email to invite them to co-counsel.")
            if view == "By topic":
                order = sorted(hits["topic"].unique(), key=lambda t: TOPIC_ORDER.get(t, 999))
                for topic in order:
                    rows = hits[hits["topic"] == topic].sort_values(["level", "avg_score"], ascending=False)
                    info = TOPICS[TOPICS["topic"] == topic]
                    tnum = int(rows["tier_num"].iloc[0])
                    definition = info["definition"].iloc[0] if len(info) else ""
                    c = tier_color(tnum)
                    adv_html = "".join(
                        f'<div class="arow"><span class="n">{esc(r.advisor_name)}</span>'
                        f'<span class="c">{esc(r.center)}</span>{badge(r.level)}'
                        f'<a href="{mailto([r.email], topic)}">✉️ {esc(r.email)}</a></div>'
                        for r in rows.itertuples())
                    emails = rows["email"].unique().tolist()
                    all_link = (f'<a class="all" href="{mailto(emails, topic)}">✉️ Email all {len(emails)}</a>'
                                if len(emails) > 1 else "")
                    st.markdown(f"""
<div class="tcard" style="--c:{c}">
  <div class="top"><div><span class="tierpill" style="background:{c}">Tier {tnum}</span>
    <div class="nm">{esc(topic)}</div><div class="cat">{esc(rows['category'].iloc[0])}</div></div>{all_link}</div>
  <div class="def">{esc(definition)}</div>{adv_html}
</div>""", unsafe_allow_html=True)
                no_one = [t for t in topics_sel["topic"] if t not in set(hits["topic"])]
                if (query or picked or need != "Any need" or tier_pick != "All tiers") and no_one:
                    with st.expander(f"Topics that match your search but have no advisor at this level yet "
                                     f"({len(no_one)})"):
                        st.markdown("\n".join(f"- {t}" for t in no_one))
            else:
                for email, rows in sorted(hits.groupby("email"),
                                          key=lambda kv: (-kv[1]["level"].max(), -len(kv[1]))):
                    rows = rows.sort_values(["level", "avg_score"], ascending=False)
                    first = rows.iloc[0]
                    chips = "".join(
                        f'<span class="chip" style="background:{LEVELS[r.level]["bg"]};'
                        f'color:{LEVELS[r.level]["color"]}">{r.level} · {esc(r.topic)}</span>'
                        for r in rows.itertuples())
                    st.markdown(f"""
<div class="acard"><div class="hd"><div><span class="n">{esc(first.advisor_name)}</span>
  &nbsp;<span class="c">· {esc(first.center)}</span></div>
  <a href="{mailto([email])}">✉️ {esc(email)}</a></div><div class="chips">{chips}</div></div>""",
                                unsafe_allow_html=True)
        st.markdown(legend_html(), unsafe_allow_html=True)


# ================================================================ SHARE
st.session_state.setdefault("form_n", 0)


def on_upload():
    f = st.session_state.get(f"upload_{st.session_state['form_n']}")
    st.session_state["parsed"] = None
    st.session_state["upload_error"] = ""
    st.session_state["saved_msg"] = ""
    if f is None:
        return
    try:
        df = read_assessment(f.name, f.getvalue())
    except FileProblem as e:
        st.session_state["upload_error"] = str(e)
        return
    st.session_state["parsed"] = df
    name = advisor_name_in(df)
    if name and not st.session_state.get("share_name"):
        st.session_state["share_name"] = name


with tab_share:
    st.markdown("""
<div class="callout"><div class="ic">🧭</div><div><div class="ttl">How to share your strengths (2 minutes)</div>
<ol><li>In the <b>Advisor Competency Self-Assessment</b> app, click <b>💾 Download CSV</b> (or the Excel report).</li>
<li>Upload that file below.</li>
<li>Check your name, add your work email and choose your SBDC.</li>
<li>Review the topics that will be shared, then click <b>Share my strengths</b>.</li></ol>
<p style="margin-top:6px">Did your scores change? Upload again with the <b>same email</b> and your old entry is replaced.</p>
</div></div>
<div class="callout private"><div class="ic">🔒</div><div><div class="ttl">Only your strengths are shared</div>
<p>We keep only topics where you are at level <b>2 or higher</b>. Lower scores are never saved,
so no one sees your growth areas.</p></div></div>
""", unsafe_allow_html=True)

    if storage.mode() == "local":
        st.markdown('<div class="callout warn"><div class="ic">⚠️</div><div><div class="ttl">Test mode</div>'
                    '<p>The Google Sheet isn\'t connected yet, so shared strengths are kept only until the app '
                    'restarts. See the README to connect it.</p></div></div>', unsafe_allow_html=True)

    st.file_uploader("Your self-assessment file (CSV or Excel)", type=["csv", "xlsx"],
                     key=f"upload_{st.session_state['form_n']}", on_change=on_upload)
    if st.session_state.get("upload_error"):
        st.error(st.session_state["upload_error"])
    if st.session_state.get("saved_msg"):
        st.success(st.session_state["saved_msg"])

    parsed = st.session_state.get("parsed")
    if parsed is not None:
        scores = topic_scores(parsed, TOPICS)
        strong = strengths_only(scores)
        too_few = int((scores["rated"] < MIN_RATED).sum())

        c1, c2, c3 = st.columns(3)
        name = c1.text_input("Your name", key="share_name")
        email = c2.text_input("Work email", key="share_email", placeholder="name@university.edu")
        center = c3.selectbox("Which SBDC are you from?", CENTER_NAMES, index=None,
                              placeholder="Choose your SBDC", key="share_center")

        st.markdown(f"#### These {len(strong)} topics will be shared")
        if too_few:
            st.caption(f"{too_few} topic(s) had fewer than {MIN_RATED} of 5 skills rated and were skipped. "
                       "Rate more skills in the self-assessment to include them.")
        if strong.empty:
            st.info("None of your topics reached level 2 yet, so there is nothing to share. "
                    "That's OK! Come back after you update your self-assessment.")
        else:
            counts = strong["level"].value_counts()
            st.markdown(" &nbsp; ".join(f'{badge(k)} <b>{counts.get(k, 0)}</b>' for k in (4, 3, 2)),
                        unsafe_allow_html=True)
            rows_html = "".join(
                f'<div class="preview-row"><div><div class="tn">{esc(r.topic)}</div>'
                f'<div class="tc">Tier {r.tier_num} · {esc(r.category)}</div></div>{badge(r.level)}</div>'
                for r in strong.itertuples())
            with st.container(border=True, height=360):
                st.markdown(rows_html, unsafe_allow_html=True)

            agree = st.checkbox("I agree to share my name, email, SBDC and these strong topics with "
                                "advisors in the South-West Texas Border SBDC network.",
                                key=f"agree_{st.session_state['form_n']}")
            problems = []
            if not name.strip():
                problems.append("your name")
            if not EMAIL_RE.match(email.strip()):
                problems.append("a valid work email")
            if not center:
                problems.append("your SBDC")
            if problems:
                st.caption("To share, please add " + ", ".join(problems) + ".")
            if st.button("🤝 Share my strengths", type="primary", disabled=bool(problems) or not agree):
                try:
                    updated = storage.save_advisor(email, name, center, strong)
                except Exception as e:  # noqa: BLE001
                    st.error(f"Saving failed, so please try again in a minute. Details: {e}")
                else:
                    st.session_state["saved_msg"] = (
                        f"{'Updated' if updated else 'Shared'}! {len(strong)} strengths for "
                        f"{name.strip()} ({center}) are now in the co-counseling finder.")
                    st.session_state["parsed"] = None
                    st.session_state["form_n"] += 1  # fresh uploader + checkbox
                    st.rerun()


# ================================================================ COVERAGE
with tab_cov:
    st.markdown("Where is the network strong, and where would a client have trouble finding help? "
                "Each number is **how many advisors** at that center are at the chosen level or higher.")
    cov_level = st.segmented_control("Count advisors at level", LEVEL_OPTIONS, default=3,
                                     format_func=lambda x: LEVEL_FMT[x], key="cov_level") or 3
    sub = DATA[DATA["level"] >= cov_level]
    grid = (sub.groupby(["topic", "center"])["email"].nunique().unstack(fill_value=0)
            if not sub.empty else pd.DataFrame())
    grid = grid.reindex(index=TOPICS["topic"], columns=CENTER_NAMES, fill_value=0).fillna(0).astype(int)
    short_of = {c["name"]: c.get("short") or short_center(c["name"]) for c in CENTERS}
    grid.columns = [short_of[c] for c in grid.columns]
    grid.insert(0, "Network total", sub.groupby("topic")["email"].nunique().reindex(grid.index).fillna(0)
                .astype(int))
    grid.insert(0, "Tier", TOPICS.set_index("topic")["tier_num"].reindex(grid.index).values)
    grid.index.name = "Topic"

    def shade(v):
        if not isinstance(v, (int, float)) or v == 0:
            return "color:#B8C1CF"
        alpha = min(0.15 + 0.2 * v, 0.85)
        return f"background-color: rgba(30,124,134,{alpha}); color: {'#fff' if alpha > .5 else NAVY}; font-weight:600"

    styled = grid.style.map(shade, subset=grid.columns[1:])
    st.dataframe(styled, height=min(38 + 35 * len(grid), 900), width="stretch",
                 column_config={"Tier": st.column_config.NumberColumn(width="small"),
                                "Network total": st.column_config.NumberColumn("Total", width="small")})
    st.caption(" · ".join(f"**{short_of[c]}** = {c}" for c in CENTER_NAMES))

    gaps = grid.index[grid["Network total"] == 0].tolist()
    if gaps:
        st.markdown(f"#### ⚠️ No advisor in the network at this level yet ({len(gaps)} topics)")
        st.markdown("\n".join(f"- {g}" for g in gaps))


# ================================================================ CENTERS
with tab_centers:
    by_center = DATA.groupby("center").agg(advisors=("email", "nunique"), topics=("topic", "nunique"))
    cols = st.columns(3)
    for i, c in enumerate(CENTERS):
        adv = int(by_center["advisors"].get(c["name"], 0)) if not by_center.empty else 0
        tps = int(by_center["topics"].get(c["name"], 0)) if not by_center.empty else 0
        email_line = (f'<div class="ln">✉️ <a href="mailto:{esc(c["email"])}">{esc(c["email"])}</a></div>'
                      if c.get("email") else '<div class="ln" style="color:#9AA5B6">✉️ No email listed</div>')
        phone = str(c.get("phone", ""))
        cols[i % 3].markdown(f"""
<div class="ccard"><div class="n">{esc(c['name'])}</div><div class="city">📍 {esc(c.get('city', ''))}</div>
<div class="ln">📞 <a href="tel:{esc(re.sub(r'[^0-9]', '', phone))}">{esc(phone)}</a></div>{email_line}
<div class="st"><div><b>{adv}</b><span>Advisors sharing</span></div><div><b>{tps}</b><span>Topics covered</span></div></div>
</div>""", unsafe_allow_html=True)


# ================================================================ HELP
with tab_help:
    st.markdown("### What the levels mean")
    st.markdown(legend_html(), unsafe_allow_html=True)
    st.markdown(f"""
Each topic in the self-assessment has 5 skills rated 0–4. A topic's level is the **average of its rated
skills** (it needs at least {MIN_RATED} of the 5 rated):

| Average | Level shown |
|---|---|
| 3.5 – 4.0 | **4 · Can teach** |
| 3.0 – 3.4 | **3 · Uses regularly** |
| 2.0 – 2.9 | **2 · Some experience** |
| below 2.0 | not shared |

### Privacy
- Only topics at level 2 or higher are saved. Lower scores never leave the advisor's computer.
- What's shared: name, work email, SBDC, and each strong topic with its level.
- To update, upload a new file with the same email and it replaces the old entry.
- To be removed, ask the app administrator.

### Tips for co-counseling requests
- Start with **What does your client need?** (for example *Technology, systems & cybersecurity*).
  Each need covers several topics. The list lives in `data/need_areas.yaml` and can be edited.
- Or type a keyword (*cyber*, *CRM*, *SBA loan*, *inventory*). The search also looks inside each topic's
  description and skills.
- Choose **3+** for a solid partner, or **4 · Can teach** when you want to learn alongside the client too.
- Use **✉️ Email all** on a topic card to reach several advisors at once.
""")
