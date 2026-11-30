# ADR-005: Chronological ML Evaluation & Grounded AI Safeguards

**Date:** 29 November 2026
**Status:** Accepted

## Context
The earlier dashboard fit a single-variable `LinearRegression` on `day_num` against daily PM2.5 in UI code without train/test splitting, baseline comparison, or weather features. Meanwhile, adding AI chat and NL-to-SQL requires strict safeguards against hallucinated environmental statistics and unsafe SQL execution.

## Decision
1. **Leak-Free Chronological ML Pipeline (`airwatch.ml`):**
   - Build strictly causal lag/rolling features, cyclic target timestamps, meteorology, and CAMS covariates in `ml/features.py`.
   - Benchmark `Ridge`, `HistGradientBoostingRegressor`, and `LightGBM` against a persistence baseline (`t + H = y_t`) using `TimeSeriesSplit`, logging all runs in `ml.model_runs` and publishing 24h/48h forecasts with `±1.28 * RMSE` empirical confidence intervals to `ml.forecasts`.
   - Add a 24h NAAQS exceedance classifier (`ml/risk.py`) and `KMeans` city pollution regime clustering.
2. **Grounded AI & AST-Validated NL-to-SQL (`airwatch.ai`):**
   - Ground conversational answers in live `gold`, `ml`, and `ops` queries plus a curated TF-IDF knowledge base (`ai/knowledge.py`), explicitly separating observed facts from ML predictions.
   - Validate all NL-to-SQL queries with `sqlglot` (`ai/nl2sql.py`) to enforce single-statement `SELECT`, allowlisted schemas (`gold`, `silver`, `ml`, `ops`), forbidden function checks, bounded `LIMIT`, and PostgreSQL `BEGIN READ ONLY` transactions.

## Consequences
- Every ML model's real validation RMSE/MAE is persisted and visible in the UI alongside baseline metrics.
- Even without an LLM API key configured, the platform provides deterministic data-grounded answers and template-backed read-only SQL queries.
