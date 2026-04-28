"""
semantic_engine.py
Loads the semantic layer YAML and builds enriched prompts for the LLM.
This is the core IP module — the part that would be bespoke per client.
"""
import sqlite3
import yaml
import json
import os
from pathlib import Path


def load_semantic_layer(yaml_path: str = "semantic/layer.yaml") -> dict:
    with open(yaml_path) as f:
        return yaml.safe_load(f)


def get_schema_summary(db_path: str) -> str:
    """Extract actual table schemas from SQLite for the LLM."""
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = [r[0] for r in cur.fetchall()]
    lines = []
    for tbl in tables:
        cur.execute(f"PRAGMA table_info({tbl})")
        cols = cur.fetchall()
        col_defs = ", ".join(f"{c[1]} ({c[2]})" for c in cols)
        lines.append(f"  {tbl}: {col_defs}")
    conn.close()
    return "\n".join(lines)


def build_system_prompt(layer: dict, db_path: str) -> str:
    """
    Constructs the enriched system prompt from the semantic layer.
    This is what separates contextual analysis from generic text-to-SQL.
    """
    schema = get_schema_summary(db_path)

    # Metric definitions
    metric_context = []
    for key, m in layer.get("metrics", {}).items():
        caveats = "\n        - ".join(m.get("caveats", []))
        metric_context.append(f"""
  [{key}] {m['label']}
    Definition: {m['definition'].strip()}
    Grain: {m['grain']}
    Caveats: {("- " + caveats) if caveats else "none"}""")

    # Relationship warnings
    rel_context = []
    for rel in layer.get("relationships", []):
        rel_context.append(
            f"  {rel['left']} → {rel['right']}: "
            f"JOIN ON {rel['join']} "
            f"[{rel['cardinality']}, fanout_risk={rel['fanout_risk']}]"
            + (f"\n    NOTE: {rel['note'].strip()}" if rel.get("note") else "")
        )

    # Glossary
    glossary_lines = []
    for term, defn in layer.get("glossary", {}).items():
        if isinstance(defn, dict):
            maps = defn.get("maps_to", "")
            d = defn.get("definition", defn.get("context", ""))
            glossary_lines.append(f'  "{term}" → {maps or d}')
        else:
            glossary_lines.append(f'  "{term}" → {defn}')

    prompt = f"""You are a senior data analyst with deep knowledge of this organisation's data.
You have access to a retail analytics database and a semantic layer that defines 
exactly what metrics mean in this business context.

═══════════════════════════════════
DATABASE SCHEMA
═══════════════════════════════════
{schema}

═══════════════════════════════════
METRIC REGISTRY (business definitions)
═══════════════════════════════════
{"".join(metric_context)}

═══════════════════════════════════
TABLE RELATIONSHIPS & JOIN PATHS
═══════════════════════════════════
{chr(10).join(rel_context)}

═══════════════════════════════════
BUSINESS GLOSSARY
═══════════════════════════════════
{chr(10).join(glossary_lines)}

═══════════════════════════════════
INSTRUCTIONS
═══════════════════════════════════
1. When answering questions, ALWAYS write valid SQLite SQL.
2. Always apply the business definitions above — e.g. revenue = completed orders only.
3. Flag fanout risks before they corrupt results.
4. Return your response as JSON with this structure:
   {{
     "thinking": "brief explanation of your approach and any caveats",
     "sql": "the SQL query to run",
     "interpretation_guide": "how to read the results in business terms"
   }}
5. If the question is ambiguous, note the assumption you're making in "thinking".
6. The database dialect is SQLite — use DATE(), strftime(), etc accordingly.
"""
    return prompt


def run_query(sql: str, db_path: str) -> tuple[list[dict], list[str]]:
    """Execute SQL and return (rows_as_dicts, column_names)."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    try:
        cur.execute(sql)
        rows = cur.fetchall()
        cols = [d[0] for d in cur.description] if cur.description else []
        return [dict(r) for r in rows], cols
    except Exception as e:
        return [], []
    finally:
        conn.close()


def get_deepdive_sql(name: str, layer: dict) -> str | None:
    """Look up a pre-built deep-dive query by name."""
    return layer.get("deepdives", {}).get(name, {}).get("sql")
