from __future__ import annotations

import os

import httpx
import streamlit as st

st.title("Backtest and Review")

api_base = os.getenv("SIP_API_BASE_URL", "http://127.0.0.1:8000")

try:
	history_response = httpx.get(f"{api_base}/monitor/backtest/history", params={"limit": 300}, timeout=30.0)
	history_response.raise_for_status()
	history_payload = history_response.json()
except Exception as exc:
	st.error(f"Could not load ranking history: {exc}")
	st.stop()

st.subheader("Recent Ranking Snapshots")
history_items = history_payload.get("items", [])
if not history_items:
	st.info("No ranking history found yet. Run ranking refresh to create snapshots.")
else:
	history_rows = [
		{
			"Entity": item["entity_id"],
			"score": item["score"],
			"confidence": item["confidence"],
			"scored_at": item["scored_at"],
		}
		for item in history_items
	]
	st.dataframe(history_rows, use_container_width=True)

st.subheader("Recent Pipeline Runs")
try:
	status_response = httpx.get(f"{api_base}/pipeline/status", timeout=30.0)
	status_response.raise_for_status()
	status_payload = status_response.json()
	st.dataframe(status_payload.get("recent_runs", []), use_container_width=True)
except Exception as exc:
	st.warning(f"Could not load pipeline run logs: {exc}")
