"""Turn an advisor's self-assessment file into a list of strong topics.

Only topics at level 2 or higher are kept. Lower scores are never stored,
so other centers can see where an advisor is strong but never their gaps.

Topic level = average of the topic's rated skills (0-4):
    3.5 - 4.0  -> 4  Can teach
    3.0 - 3.49 -> 3  Uses regularly
    2.0 - 2.99 -> 2  Some experience
    below 2.0  -> not shared
A topic needs at least MIN_RATED of its skills rated to count.
"""
from __future__ import annotations

import io
import re
from pathlib import Path

import pandas as pd
import yaml

DATA_DIR = Path(__file__).parent / "data"
MIN_RATED = 3

LEVELS = {
    4: {"short": "Can teach", "long": "Can teach this topic to others",
        "range": "average 3.5 – 4.0", "color": "#0F6B5C", "bg": "#D6F1EA"},
    3: {"short": "Uses regularly", "long": "Uses this regularly with clients",
        "range": "average 3.0 – 3.4", "color": "#1E5FA8", "bg": "#DCE8F7"},
    2: {"short": "Some experience", "long": "Has some hands-on experience",
        "range": "average 2.0 – 2.9", "color": "#8A5A0B", "bg": "#FBEBCB"},
}


def level_for(avg: float) -> int | None:
    if avg >= 3.5:
        return 4
    if avg >= 3.0:
        return 3
    if avg >= 2.0:
        return 2
    return None


def load_yaml(name: str) -> dict:
    with open(DATA_DIR / name, encoding="utf-8") as f:
        return yaml.safe_load(f)


def topics_table(framework: dict) -> pd.DataFrame:
    """One row per topic (sub-competency) with text used for keyword search."""
    rows = []
    for tier in framework["tiers"]:
        for cat in tier["categories"]:
            for sub in cat["sub_competencies"]:
                skills = sub.get("skills", [])
                skill_names = [s["name"] if isinstance(s, dict) else s for s in skills]
                skill_text = " ".join(
                    (s.get("name", "") + " " + s.get("definition", "")) if isinstance(s, dict) else s
                    for s in skills)
                rows.append({
                    "tier_num": tier["tier"],
                    "tier_name": tier["name"],
                    "category": cat["name"],
                    "topic": sub["name"],
                    "definition": sub.get("definition", ""),
                    "why_it_matters": sub.get("why_it_matters", ""),
                    "skills": skill_names,
                    "search_text": " ".join([sub["name"], cat["name"], sub.get("definition", ""),
                                             sub.get("why_it_matters", ""), skill_text]).lower(),
                })
    return pd.DataFrame(rows)


def keyword_match(topics: pd.DataFrame, query: str) -> pd.Series:
    """True for topics whose name, definition or skills mention every word of the query."""
    words = [w for w in re.split(r"[^a-z0-9&]+", query.lower()) if len(w) >= 2]
    if not words:
        return pd.Series(True, index=topics.index)
    mask = pd.Series(True, index=topics.index)
    for w in words:
        stem = w[:-1] if len(w) > 4 and w.endswith("s") else w  # "loans" also finds "loan"
        mask &= topics["search_text"].str.contains(re.escape(stem), regex=True)
    return mask


class FileProblem(ValueError):
    """The uploaded file isn't a self-assessment export."""


def read_assessment(name: str, data: bytes) -> pd.DataFrame:
    """Read the CSV (or Excel report) downloaded from the Advisor Competency app."""
    if name.lower().endswith((".xlsx", ".xls")):
        try:
            df = pd.read_excel(io.BytesIO(data), sheet_name="Skill Ratings")
        except ValueError as e:
            raise FileProblem("This Excel file has no 'Skill Ratings' tab. Please upload the CSV "
                              "or Excel report from the Advisor Competency app.") from e
    else:
        try:
            df = pd.read_csv(io.BytesIO(data))
        except Exception as e:  # noqa: BLE001 - any parse error means wrong file
            raise FileProblem("We couldn't read this file. Please upload the CSV from the "
                              "Advisor Competency app.") from e
    df.columns = [str(c).strip().lower() for c in df.columns]
    if not {"sub_competency", "score"}.issubset(df.columns):
        raise FileProblem("This doesn't look like a self-assessment file. It needs the "
                          "'sub_competency' and 'score' columns that the Advisor Competency app "
                          "puts in its download.")
    df["score"] = pd.to_numeric(df["score"], errors="coerce")
    return df


def advisor_name_in(df: pd.DataFrame) -> str:
    if "advisor_name" in df.columns:
        vals = df["advisor_name"].dropna().astype(str).str.strip()
        vals = vals[(vals != "") & (vals.str.lower() != "advisor")]
        if len(vals):
            return vals.iloc[0]
    return ""


def topic_scores(df: pd.DataFrame, topics: pd.DataFrame) -> pd.DataFrame:
    """Average of rated skills for every topic in the file, with its level (or None)."""
    g = (df.groupby("sub_competency", sort=False)["score"]
           .agg(avg="mean", rated="count", skills="size").reset_index()
           .rename(columns={"sub_competency": "topic"}))
    g = g.merge(topics[["topic", "tier_num", "tier_name", "category"]], on="topic", how="left")
    # Topics not in our framework file: fall back to what the CSV says.
    if g["tier_num"].isna().any():
        extra = df.groupby("sub_competency", sort=False).first()
        for i in g.index[g["tier_num"].isna()]:
            row = extra.loc[g.at[i, "topic"]]
            tier_txt = str(row.get("tier", ""))
            m = re.match(r"Tier\s*(\d+)\s*:?\s*(.*)", tier_txt)
            g.at[i, "tier_num"] = int(m.group(1)) if m else 9
            g.at[i, "tier_name"] = m.group(2) if m else tier_txt
            g.at[i, "category"] = row.get("category", "")
    g["tier_num"] = g["tier_num"].astype(int)
    g["avg"] = g["avg"].fillna(0).round(2)
    g["level"] = [level_for(a) if r >= MIN_RATED else None for a, r in zip(g["avg"], g["rated"])]
    return g


def strengths_only(scores: pd.DataFrame) -> pd.DataFrame:
    s = scores[scores["level"].notna()].copy()
    s["level"] = s["level"].astype(int)
    return s.sort_values(["level", "avg", "tier_num"], ascending=[False, False, True])
