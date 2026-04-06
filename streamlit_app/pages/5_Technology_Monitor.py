from __future__ import annotations

import os

import httpx
import streamlit as st

st.title("Technology Monitor")

api_base = os.getenv("SIP_API_BASE_URL", "http://127.0.0.1:8000")
days = st.slider("Window (days)", min_value=30, max_value=365, value=90, step=5)

try:
	response = httpx.get(
		f"{api_base}/monitor/technology/summary",
		params={"days": days},
		timeout=30.0,
	)
	response.raise_for_status()
	payload = response.json()
except Exception as exc:
	st.error(f"Could not load technology summary: {exc}")
	st.stop()

left, right = st.columns(2)
with left:
	st.subheader("GitHub Momentum")
	github_items = payload.get("github", [])
	if not github_items:
		st.info("No GitHub signal rows found yet.")
	else:
		st.dataframe(github_items, use_container_width=True)

with right:
	st.subheader("Research Momentum")
	research_items = payload.get("research", [])
	if not research_items:
		st.info("No research signal rows found yet.")
	else:
		st.dataframe(research_items, use_container_width=True)
