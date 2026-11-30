"""Curated Environmental & Data Engineering Knowledge Base with TF-IDF Retrieval (RAG)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


@dataclass(frozen=True)
class KnowledgeDoc:
    doc_id: str
    title: str
    category: str
    content: str


KNOWLEDGE_BASE: list[KnowledgeDoc] = [
    KnowledgeDoc(
        doc_id="cpcb-naqi-bands",
        title="India CPCB National Air Quality Index (NAQI) Standards",
        category="standards",
        content=(
            "India's Central Pollution Control Board (CPCB) defines 6 NAQI categories: "
            "Good (0-50, minimal impact), Satisfactory (51-100, minor breathing discomfort to sensitive people), "
            "Moderate (101-200, breathing discomfort to people with lung/heart disease), "
            "Poor (201-300, breathing discomfort to most people on prolonged exposure), "
            "Very Poor (301-400, respiratory illness on prolonged exposure), and "
            "Severe (401-500, affects healthy people and seriously impacts those with existing disease). "
            "India's 24-hour National Ambient Air Quality Standard (NAAQS) for PM2.5 is 60 ug/m3 and for PM10 is 100 ug/m3. "
            "The WHO 2021 24-hour guideline for PM2.5 is 15 ug/m3 (annual 5 ug/m3)."
        ),
    ),
    KnowledgeDoc(
        doc_id="pblh-stagnation-physics",
        title="Planetary Boundary Layer Height (PBLH) and Winter Inversion Trapping",
        category="meteorology",
        content=(
            "Atmospheric dispersion of PM2.5 depends heavily on wind speed and Planetary Boundary Layer Height (PBLH). "
            "During cool nights and winter mornings in the Indo-Gangetic Plain (Delhi, Lucknow, Kanpur, Patna, Ludhiana), "
            "radiative cooling creates a shallow thermal inversion with PBLH dropping below 300-400 meters and wind speeds below 2 m/s. "
            "This shrinks the vertical mixing volume, trapping vehicular, biomass, and industrial emissions near the surface. "
            "Afternoon solar heating raises PBLH above 1000-1500 meters, diluting concentrations—producing the classic diurnal trough around 14:00-16:00 IST."
        ),
    ),
    KnowledgeDoc(
        doc_id="satellite-vs-ground",
        title="Copernicus CAMS Atmospheric Composition vs. Ground Sensors",
        category="methodology",
        content=(
            "AirWatch pairs ground-truth OpenAQ government sensors with Copernicus CAMS modelled/satellite-assimilated "
            "hourly atmospheric composition. When ground PM2.5 significantly exceeds CAMS (>1.5x), it indicates localized "
            "urban street-canyon, traffic, or industrial emissions below CAMS ~40km grid resolution. When CAMS exceeds ground readings "
            "or shows elevated desert dust (cams_dust), it often reflects regional dust transport or elevated plumes."
        ),
    ),
    KnowledgeDoc(
        doc_id="sensor-anomaly-dq",
        title="AirWatch Sensor Quality Scoring & Anomaly Detection Methodology",
        category="data_engineering",
        content=(
            "Real government air quality sensors occasionally freeze (repeating identical readings for 12+ hours) or emit "
            "physically implausible spikes (>500-1000 ug/m3). AirWatch preserves every raw row in bronze.raw_aq_measurements "
            "for auditability, runs a multi-detector ensemble (Hampel rolling MAD z-score > 6, consecutive stuck-sensor run detection, "
            "and Isolation Forest gated by |z| > 3), scores station reliability (0-100) in silver.int_station_quality, "
            "and excludes unusable stations from gold analytics."
        ),
    ),
    KnowledgeDoc(
        doc_id="ml-forecasting-methodology",
        title="Chronological Walk-Forward Forecasting & Uncertainty",
        category="machine_learning",
        content=(
            "AirWatch forecasts 24h and 48h city PM2.5 using leak-free causal features (lagged PM2.5/PM10/NO2/O3, rolling 6h/24h/7d stats, "
            "boundary layer height, wind speed, humidity, temperature, CAMS PM2.5, and cyclic target hour). "
            "Models (Ridge, HistGradientBoosting, LightGBM) are evaluated via strict chronological TimeSeriesSplit against a "
            "persistence baseline (tomorrow equals current value). Prediction intervals represent +/- 1.28 * validation RMSE (~80% empirical band)."
        ),
    ),
]


class KnowledgeRetriever:
    """Lightweight TF-IDF retriever over curated AirWatch environmental & methodology docs."""

    def __init__(self, docs: list[KnowledgeDoc] | None = None) -> None:
        self.docs = docs or KNOWLEDGE_BASE
        self.vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        corpus = [f"{d.title} {d.content}" for d in self.docs]
        self.matrix = self.vectorizer.fit_transform(corpus)

    def retrieve(self, query: str, top_k: int = 2) -> list[KnowledgeDoc]:
        if not query.strip():
            return self.docs[:top_k]
        q_vec = self.vectorizer.transform([query])
        sims = cosine_similarity(q_vec, self.matrix).ravel()
        top_idx = np.argsort(sims)[::-1][:top_k]
        return [self.docs[int(i)] for i in top_idx if sims[int(i)] > 0.02] or self.docs[:1]
