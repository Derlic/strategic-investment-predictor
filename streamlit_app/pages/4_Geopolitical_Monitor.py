from __future__ import annotations

import os

import httpx
import streamlit as st

st.title("Geopolitical Monitor")

api_base = os.getenv("SIP_API_BASE_URL", "http://127.0.0.1:8000")
days = st.slider("Window (days)", min_value=7, max_value=180, value=30, step=1)

try:
	response = httpx.get(
		f"{api_base}/monitor/geopolitical/summary",
		params={"days": days},
		timeout=30.0,
	)
	response.raise_for_status()
	payload = response.json()
except Exception as exc:
	st.error(f"Could not load geopolitical summary: {exc}")
	st.stop()

st.subheader("Country/Event Summary")
items = payload.get("items", [])
if not items:
	st.info("No geopolitical rows found yet. This page will populate once GDELT ingestion is added.")
else:
	st.dataframe(items, use_container_width=True)
