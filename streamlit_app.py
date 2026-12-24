"""
Daten-Agent (Streamlit) – performance-orientiert

Start:
  pip install -r requirements-streamlit.txt
  streamlit run streamlit_app.py

Optimierungen:
  - @st.cache_data für Datei-Parsing, Demo-Daten und Profil
  - Session State für Tabellen & Chat (kein erneutes Einlesen)
  - Nur Vorschau (50 Zeilen) statt voller DataFrame im UI
  - Aggregate für Charts, nicht Rohdaten-Plots
  - LLM bekommt nur Schema + 5 Sample-Zeilen
  - max. 200k Zeilen pro Tabelle
"""

from __future__ import annotations

import io
import json
import re
from urllib import request

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="Daten-Agent",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Session
# ---------------------------------------------------------------------------
if "tables" not in st.session_state:
    st.session_state.tables = {}
if "main" not in st.session_state:
    st.session_state.main = ""
if "messages" not in st.session_state:
    st.session_state.messages = []
if "pipelines" not in st.session_state:
    st.session_state.pipelines = {
        "Monatsbericht": [
            "Überblick: Zeilen, Spalten, Zeitraum",
            "Summen und Mittelwerte der Zahlenspalten",
            "Wichtigste Kennzahl nach Kategorie oder Zeit",
            "Drei auffällige Befunde",
        ],
        "Datenqualität": [
            "Fehlwerte, Duplikate und Ausreißer prüfen",
        ],
        "Vergleich": [
            "Vergleiche geladene Tabellen: Schema und Summen",
        ],
    }


# ---------------------------------------------------------------------------
# Gecachte, teure Schritte
# ---------------------------------------------------------------------------
def _de_number_series(s: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(s):
        return s
    as_str = s.astype("string")
    de = as_str.str.replace(r"\.", "", regex=True).str.replace(",", ".", regex=False)
    num = pd.to_numeric(de, errors="coerce")
    if num.notna().mean() >= 0.7:
        return num
    return s


def _normalize_df(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return df
    df = df.copy()
    new_cols = []
    for i, c in enumerate(df.columns):
        name = str(c).strip() if c is not None else ""
        if not name or re.match(r"^(_|field|column|spalte)?\d+$", name, re.I) or name.lower() == "undefined":
            name = f"Spalte_{i + 1}"
        new_cols.append(name)
    df.columns = new_cols
    for c in df.columns:
        if df[c].dtype == object or str(df[c].dtype) == "string":
            df[c] = _de_number_series(df[c])
    return df


@st.cache_data(show_spinner=False, max_entries=32, ttl=3600)
def parse_bytes(name: str, raw: bytes) -> dict[str, pd.DataFrame]:
    lower = name.lower()
    out: dict[str, pd.DataFrame] = {}
    if lower.endswith((".xlsx", ".xls")):
        xl = pd.read_excel(io.BytesIO(raw), sheet_name=None)
        for sheet, df in xl.items():
            if df is not None and not df.empty:
                key = f"{name}:{sheet}" if len(xl) > 1 else name
                out[key] = _normalize_df(df)
    elif lower.endswith(".json"):
        data = json.loads(raw.decode("utf-8", errors="replace"))
        if not isinstance(data, list):
            raise ValueError("JSON muss eine Liste von Objekten sein.")
        out[name] = _normalize_df(pd.DataFrame(data))
    else:
        sample = raw[:4096].decode("utf-8", errors="replace")
        sep = ";" if sample.count(";") > sample.count(",") else ","
        df = pd.read_csv(io.BytesIO(raw), sep=sep, engine="c", low_memory=False)
        out[name] = _normalize_df(df)
    for k, df in list(out.items()):
        if len(df) > 200_000:
            out[k] = df.iloc[:200_000].copy()
    return out


@st.cache_data(show_spinner=False, max_entries=64)
def profile_df(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for c in df.columns:
        s = df[c]
        extra = ""
        if pd.api.types.is_numeric_dtype(s):
            extra = f"min {s.min(skipna=True)} · max {s.max(skipna=True)}"
        rows.append(
            {
                "Spalte": c,
                "Typ": str(s.dtype),
                "Fehlend": int(s.isna().sum()),
                "Verschieden": int(s.nunique(dropna=True)),
                "Details": extra,
            }
        )
    return pd.DataFrame(rows)


@st.cache_data(show_spinner=False)
def demo_year(year: int, seed: int, scale: float) -> pd.DataFrame:
    import numpy as np

    rng = np.random.default_rng(seed)
    prices = {"Laptop": 899, "Handy": 599, "Kopfhörer": 89}
    regions = ["Nord", "Süd", "West", "Ost"]
    rows = []
    for m in range(1, 13):
        for p, price in prices.items():
            for g in regions:
                q = max(1, int(round((20 + (rng.random() - 0.5) * 14) * (1 + 0.03 * m) * scale)))
                rows.append(
                    {
                        "datum": f"{year}-{m:02d}-15",
                        "produkt": p,
                        "region": g,
                        "menge": q,
                        "umsatz": q * price,
                    }
                )
    return pd.DataFrame(rows)


def add_tables(parsed: dict[str, pd.DataFrame], replace: bool = False) -> None:
    if replace:
        st.session_state.tables = {}
    for k, df in parsed.items():
        key, n = k, 2
        while key in st.session_state.tables:
            key = f"{k} ({n})"
            n += 1
        st.session_state.tables[key] = df
    if not st.session_state.main or st.session_state.main not in st.session_state.tables:
        st.session_state.main = next(iter(st.session_state.tables))


def main_df() -> pd.DataFrame | None:
    name = st.session_state.main
    if not name or name not in st.session_state.tables:
        return None
    return st.session_state.tables[name]


def local_answer(question: str, data: pd.DataFrame) -> str:
    q = question.lower()
    num_cols = [c for c in data.columns if pd.api.types.is_numeric_dtype(data[c])]
    lines = [f"**Lokal analysiert** · `{st.session_state.main}` · {len(data):,} Zeilen".replace(",", ".")]
    if any(w in q for w in ("überblick", "overview", "zeilen", "spalten", "zeitraum")):
        lines.append(f"- Spalten: {', '.join(map(str, data.columns))}")
        lines.append(f"- Fehlende Werte gesamt: {int(data.isna().sum().sum())}")
    if num_cols and any(w in q for w in ("summe", "mittel", "kennzahl", "umsatz", "statistik", "mittelwert")):
        for c in num_cols[:5]:
            s = data[c]
            su = f"{s.sum(skipna=True):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
            me = f"{s.mean(skipna=True):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
            lines.append(f"- **{c}**: Summe {su}, Mittel {me}")
    if any(w in q for w in ("qualität", "fehl", "ausreißer", "duplikat")):
        lines.append(f"- Duplikate: {int(data.duplicated().sum())}")
        for c in num_cols[:3]:
            lines.append(f"- {c}: fehlend {int(data[c].isna().sum())}")
    if any(w in q for w in ("vergleich", "schema")) and len(st.session_state.tables) > 1:
        names = list(st.session_state.tables.keys())
        lines.append(f"- Tabellen: {', '.join(names)}")
        a, b = st.session_state.tables[names[0]], st.session_state.tables[names[1]]
        common = [c for c in a.columns if c in b.columns]
        lines.append(f"- Gemeinsame Spalten: {', '.join(common) or '–'}")
    if len(lines) == 1:
        lines.append("Nutze z. B. „Summe und Mittelwert“ oder die Pipeline **Monatsbericht**.")
        if num_cols:
            lines.append(f"Zahlenspalten: {', '.join(map(str, num_cols[:8]))}")
    return "\n".join(lines)


def llm_answer(question: str, data: pd.DataFrame, key: str, model: str) -> str:
    sample = data.head(5).to_dict(orient="records")
    schema = {c: str(data[c].dtype) for c in data.columns}
    payload = {
        "model": model,
        "temperature": 0.2,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Du bist Daten-Analyst. Antworte kurz auf Deutsch. "
                    f"Schema: {schema}. Sample: {json.dumps(sample, default=str)[:4000]}"
                ),
            },
            {"role": "user", "content": question},
        ],
    }
    req = request.Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "User-Agent": "daten-agent/1.0",
        },
        method="POST",
    )
    with request.urlopen(req, timeout=60) as resp:
        body = json.loads(resp.read().decode())
    return body["choices"][0]["message"]["content"]


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.title("Daten-Agent")
    st.caption("Streamlit · Cache & Session State")

    up = st.file_uploader(
        "Datei wählen",
        type=["csv", "tsv", "txt", "xlsx", "xls", "json"],
        accept_multiple_files=True,
    )
    if up and st.button("Daten übernehmen", type="primary"):
        merged = {}
        for f in up:
            merged.update(parse_bytes(f.name, f.getvalue()))
        add_tables(merged, replace=True)
        st.success(f"{len(merged)} Tabelle(n) geladen")
        st.rerun()

    up2 = st.file_uploader(
        "Vergleichsdatei",
        type=["csv", "tsv", "txt", "xlsx", "xls", "json"],
        accept_multiple_files=True,
        key="up2",
    )
    if up2 and st.button("Als Vergleich hinzufügen"):
        merged = {}
        for f in up2:
            merged.update(parse_bytes(f.name, f.getvalue()))
        add_tables(merged, replace=False)
        st.rerun()

    c1, c2 = st.columns(2)
    if c1.button("Beispiel 2026"):
        add_tables({"Beispiel 2026": demo_year(2026, 7, 1.0)}, replace=not st.session_state.tables)
        st.rerun()
    if c2.button("+ 2025 Vergleich"):
        add_tables(
            {
                "Beispiel 2026": demo_year(2026, 7, 1.0),
                "Beispiel 2025": demo_year(2025, 13, 0.88),
            },
            replace=True,
        )
        st.rerun()

    if st.session_state.tables:
        opts = list(st.session_state.tables.keys())
        idx = opts.index(st.session_state.main) if st.session_state.main in opts else 0
        st.session_state.main = st.selectbox("Haupttabelle", options=opts, index=idx)
        st.markdown("**Geladene Tabellen**")
        for name, dfi in st.session_state.tables.items():
            mark = "•" if name == st.session_state.main else "◦"
            st.caption(f"{mark} {name}: {len(dfi):,} × {dfi.shape[1]}".replace(",", "."))

    st.divider()
    st.subheader("KI (optional)")
    use_llm = st.toggle("Groq API nutzen", value=False)
    api_key = st.text_input("API-Key", type="password", disabled=not use_llm)
    model = st.text_input("Modell", value="llama-3.3-70b-versatile", disabled=not use_llm)
    st.caption("Standard: lokale Analyse ohne Netzwerk – schnell und kostenlos.")


# ---------------------------------------------------------------------------
# Hauptbereich
# ---------------------------------------------------------------------------
df = main_df()
if df is None:
    st.info("Links Daten laden oder Beispieldaten nutzen.")
    st.stop()

n_rows, n_cols = df.shape
miss = int(df.isna().sum().sum())
m1, m2, m3, m4 = st.columns(4)
m1.metric("Zeilen", f"{n_rows:,}".replace(",", "."))
m2.metric("Spalten", n_cols)
m3.metric("Fehlende Werte", f"{miss:,}".replace(",", "."))
m4.metric("Tabellen", len(st.session_state.tables))

tab_preview, tab_profile, tab_compare, tab_chat = st.tabs(
    ["Vorschau", "Profil", "Vergleich", "Analyse / Chat"]
)

with tab_preview:
    st.dataframe(df.head(50), use_container_width=True, height=360)
    st.caption("Vorschau: erste 50 Zeilen (Performance).")

with tab_profile:
    st.dataframe(profile_df(df), use_container_width=True, hide_index=True)

with tab_compare:
    names = list(st.session_state.tables.keys())
    if len(names) < 2:
        st.warning("Mindestens zwei Tabellen laden (Vergleichsdatei oder + 2025).")
    else:
        a = st.selectbox("Tabelle A", names, index=0, key="ca")
        b = st.selectbox("Tabelle B", names, index=min(1, len(names) - 1), key="cb")
        da, db = st.session_state.tables[a], st.session_state.tables[b]
        common = [c for c in da.columns if c in db.columns]
        st.write(f"Gemeinsam: {common or '–'}")
        st.write(
            f"Nur A: {[c for c in da.columns if c not in db.columns] or '–'} · "
            f"Nur B: {[c for c in db.columns if c not in da.columns] or '–'}"
        )
        num_common = [
            c
            for c in common
            if pd.api.types.is_numeric_dtype(da[c]) and pd.api.types.is_numeric_dtype(db[c])
        ]
        if num_common:
            rows = []
            for c in num_common:
                sa, sb = float(da[c].sum(skipna=True)), float(db[c].sum(skipna=True))
                rows.append(
                    {
                        "Spalte": c,
                        f"Summe {a}": round(sa, 2),
                        f"Summe {b}": round(sb, 2),
                        "Differenz": round(sa - sb, 2),
                        "Δ %": round((sa - sb) / sb * 100, 1) if sb else None,
                    }
                )
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
            chart_df = pd.DataFrame(
                {
                    "Tabelle": [a, b],
                    num_common[0]: [
                        float(da[num_common[0]].sum(skipna=True)),
                        float(db[num_common[0]].sum(skipna=True)),
                    ],
                }
            ).set_index("Tabelle")
            st.bar_chart(chart_df)

with tab_chat:
    st.markdown("**Pipelines (ein Klick)**")
    pcols = st.columns(min(3, len(st.session_state.pipelines)))
    for i, (pname, steps) in enumerate(st.session_state.pipelines.items()):
        if pcols[i % len(pcols)].button(f"▶ {pname}", key=f"pipe_{pname}"):
            for step in steps:
                st.session_state.messages.append({"role": "user", "content": step})
                st.session_state.messages.append({"role": "assistant", "content": local_answer(step, df)})
            st.rerun()

    for msg in st.session_state.messages[-30:]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    prompt = st.chat_input("Frage zu den Daten …")
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        answer = local_answer(prompt, df)
        if use_llm and api_key:
            try:
                answer = llm_answer(prompt, df, api_key, model)
            except Exception as e:
                answer = f"API-Fehler: {e}\n\nLokale Antwort:\n{answer}"
        st.session_state.messages.append({"role": "assistant", "content": answer})
        st.rerun()

    if st.session_state.messages and st.button("Gespräch leeren"):
        st.session_state.messages = []
        st.rerun()
