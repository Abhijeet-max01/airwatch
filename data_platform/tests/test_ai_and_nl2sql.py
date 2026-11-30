"""Security & grounding tests for NL-to-SQL AST validation and RAG knowledge retrieval."""

import pytest
from airwatch.ai.knowledge import KnowledgeRetriever
from airwatch.ai.nl2sql import UnsafeSQLError, validate_safe_sql


def test_nl2sql_allows_valid_gold_select_and_enforces_limit():
    safe = validate_safe_sql("SELECT city, avg_pm25 FROM gold.mart_city_leaderboard ORDER BY avg_pm25 DESC")
    assert "LIMIT 100" in safe.upper()


def test_nl2sql_blocks_mutations_and_unauthorized_schemas():
    dangerous_queries = [
        "DROP TABLE gold.mart_city_daily",
        "DELETE FROM ml.forecasts WHERE city = 'Delhi'",
        "SELECT * FROM bronze.raw_aq_measurements LIMIT 10",
        "SELECT * FROM pg_catalog.pg_tables",
        "SELECT pg_sleep(10) FROM gold.mart_city_daily",
        "SELECT * FROM gold.mart_city_daily; SELECT * FROM ml.forecasts",
        "SELECT * FROM gold.mart_city_daily -- comment",
        "SELECT * FROM raw_cities",
    ]
    for bad in dangerous_queries:
        with pytest.raises(UnsafeSQLError):
            validate_safe_sql(bad)


def test_rag_retriever_returns_relevant_domain_docs():
    retriever = KnowledgeRetriever()
    docs = retriever.retrieve("Why does shallow boundary layer height cause winter inversion trapping?")
    assert docs[0].doc_id == "pblh-stagnation-physics"

    docs_naqi = retriever.retrieve("What are India CPCB NAQI and WHO PM2.5 thresholds?")
    assert docs_naqi[0].doc_id == "cpcb-naqi-bands"
