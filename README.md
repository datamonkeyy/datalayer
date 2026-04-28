# Semantic Analytics Prototype

A Streamlit prototype demonstrating LLM-aided data analysis
with a **bespoke semantic mapping layer** — the core IP of the product.

---

## What this demonstrates

**The problem with generic text-to-SQL:**
The LLM doesn't know that "revenue" means `order_status = 'completed'`
or that joining orders to items creates a fanout risk. It guesses.

**What the semantic layer adds:**
- Metric registry with business definitions and SQL templates
- Relationship map with join paths and fanout warnings
- Business glossary for term disambiguation
- Deep-dive templates for common analytical patterns

---

## Setup

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Seed the database
cd data && python seed.py && cd ..

# 3. Run the app
streamlit run app/app.py
```

Add your Anthropic API key in the sidebar when the app opens.

---

## Project structure

```
semantic_analytics/
├── data/
│   ├── seed.py          # DB seed script (3000 orders, retail schema)
│   └── retail.db        # SQLite database (auto-created)
├── semantic/
│   └── layer.yaml       # THE CORE IP — bespoke semantic context
├── app/
│   ├── app.py           # Streamlit UI
│   └── semantic_engine.py  # Layer loader + prompt builder
└── requirements.txt
```

---

## The semantic layer (layer.yaml)

This is what you'd build for each client. It contains:

**Metric registry** — business definitions with SQL templates, grain declarations, and caveats. Example: `revenue` = `SUM(line_revenue)` from `completed` orders only, with a note that shipping cost is excluded.

**Relationship map** — join paths between tables with cardinality and fanout risk flags. The LLM uses this to avoid double-counting.

**Business glossary** — term disambiguation. When a VP says "sales", they mean `revenue`. When they say "active customer", they mean 90-day window.

**Deep-dive templates** — pre-built SQL for common analytical patterns. Run with one click, no prompting required.

---

## Extending for a real client

1. Replace `data/seed.py` with a connector to their actual warehouse (Snowflake, BigQuery, Redshift)
2. Build `semantic/layer.yaml` through the consulting engagement — this is the billable, high-value work
3. Add more deep-dive templates as the team identifies recurring questions
4. Layer in a caching / materialization step for slow queries

---

## Architecture

```
User question (natural language)
        ↓
Semantic layer (YAML) → enriched system prompt
        ↓
LLM (Claude) → JSON {thinking, sql, interpretation_guide}
        ↓
SQL execution → results dataframe
        ↓
Auto-visualisation + interpretation
```
