"""Where shared strengths are kept.

* Google Sheet (permanent) - used when the app's Secrets contain
  [gcp_service_account] and [gsheet] spreadsheet_url. See README.
* Local file data/submissions.csv - used otherwise. Fine for testing on your
  computer, but on Streamlit Cloud it is wiped whenever the app restarts.

Only strengths (level 2-4) are ever written. One row per advisor + topic.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

COLUMNS = ["email", "advisor_name", "center", "tier_num", "tier_name", "category",
           "topic", "avg_score", "level", "submitted_at"]
LOCAL_FILE = Path(__file__).parent / "data" / "submissions.csv"
TZ = ZoneInfo("America/Chicago")


def _secrets_ok() -> bool:
    try:
        return "gcp_service_account" in st.secrets and "gsheet" in st.secrets
    except Exception:  # noqa: BLE001 - no secrets file at all
        return False


def mode() -> str:
    return "google" if _secrets_ok() else "local"


@st.cache_resource
def _worksheet():
    import gspread
    gc = gspread.service_account_from_dict(dict(st.secrets["gcp_service_account"]))
    sh = gc.open_by_url(st.secrets["gsheet"]["spreadsheet_url"])
    ws = sh.sheet1
    if ws.row_values(1) != COLUMNS:
        ws.clear()
        ws.update([COLUMNS], "A1")
    return ws


def _clean(df: pd.DataFrame) -> pd.DataFrame:
    for c in COLUMNS:
        if c not in df.columns:
            df[c] = None
    df = df[COLUMNS].copy()
    if len(df):
        df["email"] = df["email"].astype(str).str.strip().str.lower()
        df["tier_num"] = pd.to_numeric(df["tier_num"], errors="coerce").fillna(9).astype(int)
        df["level"] = pd.to_numeric(df["level"], errors="coerce").fillna(0).astype(int)
        df["avg_score"] = pd.to_numeric(df["avg_score"], errors="coerce").fillna(0.0)
    return df


@st.cache_data(ttl=60, show_spinner=False)
def load_all() -> pd.DataFrame:
    if mode() == "google":
        records = _worksheet().get_all_records()
        df = pd.DataFrame(records)
    elif LOCAL_FILE.exists():
        df = pd.read_csv(LOCAL_FILE)
    else:
        df = pd.DataFrame(columns=COLUMNS)
    return _clean(df)


def _write_all(df: pd.DataFrame) -> None:
    df = _clean(df)
    if mode() == "google":
        ws = _worksheet()
        values = [COLUMNS] + df.astype(object).where(df.notna(), "").values.tolist()
        ws.clear()
        ws.update(values, "A1")
    else:
        LOCAL_FILE.parent.mkdir(exist_ok=True)
        df.to_csv(LOCAL_FILE, index=False)
    load_all.clear()


def save_advisor(email: str, name: str, center: str, strengths: pd.DataFrame) -> bool:
    """Replace this advisor's previous strengths with the new ones. Returns True if it was an update."""
    email = email.strip().lower()
    current = load_all()
    existed = bool((current["email"] == email).any())
    keep = current[current["email"] != email]
    now = datetime.now(TZ).strftime("%Y-%m-%d %H:%M")
    new = pd.DataFrame({
        "email": email,
        "advisor_name": name.strip(),
        "center": center,
        "tier_num": strengths["tier_num"].values,
        "tier_name": strengths["tier_name"].values,
        "category": strengths["category"].values,
        "topic": strengths["topic"].values,
        "avg_score": strengths["avg"].values,
        "level": strengths["level"].values,
        "submitted_at": now,
    })
    _write_all(pd.concat([keep, new], ignore_index=True))
    return existed
