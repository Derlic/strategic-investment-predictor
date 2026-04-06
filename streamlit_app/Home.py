from __future__ import annotations

import streamlit as st

st.set_page_config(page_title="Strategic Investment Predictor", page_icon="SIP", layout="wide")

st.title("Strategic Investment Predictor")
st.caption("Local-first, explainable investment intelligence")

st.markdown("### V1 Status")
st.info("Platform scaffold initialized. Data ingestion and scoring modules are next.")

col1, col2, col3 = st.columns(3)
col1.metric("Universe", "S&P 500")
col2.metric("Refresh", "Nightly + On-demand")
col3.metric("LLM", "Ollama Local")

st.markdown("### Next Build Steps")
st.write("1. Ingestion connectors (FRED, SEC)")
st.write("2. Feature engineering + deterministic scoring")
st.write("3. Explanations + dashboards")
