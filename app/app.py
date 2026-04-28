"""
Semantic Analytics Prototype
Streamlit app demonstrating LLM-aided data analysis
with a bespoke semantic mapping layer.
"""
import streamlit as st
import pandas as pd
import json
import os
import sys
import anthropic
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path

# ── path setup ──────────────────────────────────────────────
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "app"))
os.chdir(ROOT)

from semantic_engine import (
    load_semantic_layer,
    build_system_prompt,
    run_query,
    get_deepdive_sql,
)

# ── config ───────────────────────────────────────────────────
st.set_page_config(
    page_title="Semantic Analytics",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── load semantic layer ──────────────────────────────────────
@st.cache_resource
def load_layer():
    return load_semantic_layer("semantic/layer.yaml")

@st.cache_resource
def get_system_prompt(layer):
    return build_system_prompt(layer, layer["database"]["path"])

layer = load_layer()
system_prompt = get_system_prompt(layer)
DB_PATH = layer["database"]["path"]

# ── styles ───────────────────────────────────────────────────
st.markdown("""
<style>
.metric-card {
    background: #f8f9fa;
    border-left: 3px solid #0066cc;
    padding: 12px 16px;
    border-radius: 6px;
    margin: 4px 0;
}
.thinking-box {
    background: #fffbea;
    border-left: 3px solid #f59e0b;
    padding: 12px 16px;
    border-radius: 6px;
    font-size: 0.9em;
    color: #78350f;
}
.sql-box {
    background: #f0f4f8;
    border-left: 3px solid #6366f1;
    padding: 12px 16px;
    border-radius: 6px;
}
.interpret-box {
    background: #f0fdf4;
    border-left: 3px solid #22c55e;
    padding: 12px 16px;
    border-radius: 6px;
    font-size: 0.9em;
}
</style>
""", unsafe_allow_html=True)

# ── sidebar ──────────────────────────────────────────────────
with st.sidebar:
    st.image("https://via.placeholder.com/200x60/0066cc/ffffff?text=SemanticAI", width=160)
    st.markdown("### 🧠 Semantic Analytics")
    st.caption("LLM + bespoke context layer prototype")
    st.divider()

    api_key = st.text_input(
        "Anthropic API Key",
        type="password",
        help="Your key — never stored.",
        placeholder="sk-ant-..."
    )

    st.divider()
    st.markdown("**📐 Semantic layer**")

    with st.expander("Metric registry", expanded=False):
        for key, m in layer["metrics"].items():
            st.markdown(f"**{m['label']}**")
            st.caption(m["definition"][:120].strip() + "…")

    with st.expander("Business glossary", expanded=False):
        for term, defn in layer["glossary"].items():
            d = defn.get("context", defn.get("definition", "")) if isinstance(defn, dict) else str(defn)
            st.markdown(f'`{term}` → {d[:80]}')

    with st.expander("Relationship map", expanded=False):
        for rel in layer["relationships"]:
            risk_color = "🔴" if rel["fanout_risk"] == "high" else "🟢"
            st.markdown(f"{risk_color} **{rel['name']}**")
            st.caption(f"{rel['left']} ↔ {rel['right']} [{rel['cardinality']}]")

    st.divider()
    show_sql = st.toggle("Show generated SQL", value=True)
    show_thinking = st.toggle("Show LLM reasoning", value=True)

# ── main UI ───────────────────────────────────────────────────
st.markdown("## Semantic Analytics Prototype")
st.caption("Ask business questions in plain English — the semantic layer ensures accurate, context-aware SQL.")

# ── example questions ────────────────────────────────────────
EXAMPLE_QUESTIONS = [
    "What is total revenue and gross margin by product category?",
    "Which customer segments have the highest AOV this year?",
    "Show me monthly revenue trend for 2023 broken down by region",
    "What's our return rate by store type?",
    "Which acquisition channels are driving the most revenue from Corporate customers?",
    "Compare private label vs branded product margins",
]

tabs = st.tabs(["💬 Ask a question", "📊 Deep-dive templates", "🔍 Schema explorer"])

# ────────────────────────────────────────────────────────────
# TAB 1: Conversational query
# ────────────────────────────────────────────────────────────
with tabs[0]:
    st.markdown("#### Ask your data a question")

    col1, col2 = st.columns([3, 1])
    with col1:
        # Quick picks
        st.markdown("**Quick picks:**")
        cols = st.columns(3)
        for i, q in enumerate(EXAMPLE_QUESTIONS[:6]):
            if cols[i % 3].button(q[:55] + ("…" if len(q) > 55 else ""), key=f"q{i}", use_container_width=True):
                st.session_state["query_input"] = q

    query = st.text_area(
        "Your question",
        value=st.session_state.get("query_input", ""),
        placeholder="e.g. What is our revenue by category for 2023?",
        height=80,
        key="query_box"
    )

    run_btn = st.button("▶ Analyse", type="primary", disabled=not api_key)
    if not api_key:
        st.caption("↑ Add your Anthropic API key in the sidebar to enable analysis")

    if run_btn and query and api_key:
        with st.spinner("Consulting semantic layer and generating analysis…"):
            try:
                client = anthropic.Anthropic(api_key=api_key)

                response = client.messages.create(
                    model="claude-opus-4-5",
                    max_tokens=1500,
                    system=system_prompt,
                    messages=[{"role": "user", "content": query}]
                )

                raw = response.content[0].text.strip()

                # Parse JSON response
                if "```json" in raw:
                    raw = raw.split("```json")[1].split("```")[0].strip()
                elif "```" in raw:
                    raw = raw.split("```")[1].split("```")[0].strip()

                result = json.loads(raw)

                # ── Show reasoning ──
                if show_thinking and result.get("thinking"):
                    st.markdown(f"""<div class="thinking-box">
                    💭 <strong>Analyst reasoning:</strong><br>{result['thinking']}
                    </div>""", unsafe_allow_html=True)
                    st.write("")

                # ── Show SQL ──
                if show_sql and result.get("sql"):
                    with st.expander("📝 Generated SQL", expanded=True):
                        st.code(result["sql"].strip(), language="sql")

                # ── Run query ──
                if result.get("sql"):
                    rows, cols = run_query(result["sql"].strip(), DB_PATH)

                    if rows:
                        df = pd.DataFrame(rows)
                        st.markdown("#### Results")
                        st.dataframe(df, use_container_width=True, height=300)

                        # Auto-chart heuristic
                        num_cols = df.select_dtypes(include="number").columns.tolist()
                        str_cols = df.select_dtypes(include="object").columns.tolist()

                        if len(num_cols) >= 1 and len(str_cols) >= 1 and len(df) <= 30:
                            st.markdown("#### Visualisation")
                            chart_col = str_cols[0]
                            val_col = num_cols[0]

                            if len(df) <= 10:
                                fig = px.bar(df, x=chart_col, y=val_col,
                                           color_discrete_sequence=["#0066cc"],
                                           template="plotly_white")
                            else:
                                fig = px.line(df, x=chart_col, y=val_col,
                                            color_discrete_sequence=["#0066cc"],
                                            template="plotly_white")
                            fig.update_layout(margin=dict(t=20, b=20))
                            st.plotly_chart(fig, use_container_width=True)

                        # ── Interpretation ──
                        if result.get("interpretation_guide"):
                            st.markdown(f"""<div class="interpret-box">
                            📖 <strong>How to read this:</strong><br>{result['interpretation_guide']}
                            </div>""", unsafe_allow_html=True)
                    else:
                        st.warning("Query returned no results. The SQL may need adjustment.")

            except json.JSONDecodeError:
                st.error("LLM returned non-JSON. Raw response:")
                st.code(raw)
            except Exception as e:
                st.error(f"Error: {e}")


# ────────────────────────────────────────────────────────────
# TAB 2: Deep-dive templates
# ────────────────────────────────────────────────────────────
with tabs[1]:
    st.markdown("#### Pre-built deep-dive analyses")
    st.caption("These are bespoke analytical templates defined in the semantic layer — ready to run without prompting.")

    deepdives = layer.get("deepdives", {})
    dd_cols = st.columns(len(deepdives))

    for i, (name, dd) in enumerate(deepdives.items()):
        with dd_cols[i]:
            st.markdown(f"**{name.replace('_', ' ').title()}**")
            st.caption(dd.get("description", ""))
            if st.button(f"▶ Run", key=f"dd_{name}", use_container_width=True):
                st.session_state[f"dd_run_{name}"] = True

    st.divider()

    for name, dd in deepdives.items():
        if st.session_state.get(f"dd_run_{name}"):
            st.markdown(f"### {name.replace('_', ' ').title()}")
            sql = dd.get("sql", "").strip()
            if show_sql:
                with st.expander("SQL", expanded=False):
                    st.code(sql, language="sql")

            rows, cols = run_query(sql, DB_PATH)
            if rows:
                df = pd.DataFrame(rows)
                st.dataframe(df, use_container_width=True)

                num_cols = df.select_dtypes(include="number").columns.tolist()
                str_cols = df.select_dtypes(include="object").columns.tolist()

                if name == "revenue_by_category" and "category" in df.columns:
                    fig = px.bar(df, x="category", y="revenue",
                               color="margin_pct",
                               color_continuous_scale="Blues",
                               template="plotly_white",
                               labels={"margin_pct": "Margin %"})
                    st.plotly_chart(fig, use_container_width=True)

                elif name == "cohort_revenue" and "month" in df.columns:
                    fig = px.line(df, x="month", y="revenue",
                                color="acquisition_channel",
                                template="plotly_white")
                    st.plotly_chart(fig, use_container_width=True)

                elif name == "store_performance" and "store_name" in df.columns:
                    fig = px.scatter(df, x="aov", y="return_rate_pct",
                                   size="revenue", color="store_type",
                                   hover_name="store_name",
                                   template="plotly_white",
                                   labels={"aov": "AOV ($)", "return_rate_pct": "Return Rate (%)"})
                    st.plotly_chart(fig, use_container_width=True)


# ────────────────────────────────────────────────────────────
# TAB 3: Schema explorer
# ────────────────────────────────────────────────────────────
with tabs[2]:
    st.markdown("#### Schema explorer")
    st.caption("Live introspection of the underlying database schema.")

    import sqlite3 as _sqlite3
    conn = _sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = [r[0] for r in cur.fetchall()]

    selected = st.selectbox("Select table", tables)
    if selected:
        cur.execute(f"PRAGMA table_info({selected})")
        cols_info = cur.fetchall()
        df_schema = pd.DataFrame(cols_info, columns=["cid","name","type","notnull","default","pk"])
        st.dataframe(df_schema[["name","type","pk","notnull"]], use_container_width=True)

        cur.execute(f"SELECT COUNT(*) FROM {selected}")
        row_count = cur.fetchone()[0]
        st.caption(f"{row_count:,} rows in `{selected}`")

        if st.button("Preview 10 rows"):
            cur.execute(f"SELECT * FROM {selected} LIMIT 10")
            preview = cur.fetchall()
            col_names = [d[0] for d in cur.description]
            st.dataframe(pd.DataFrame(preview, columns=col_names), use_container_width=True)

    conn.close()
