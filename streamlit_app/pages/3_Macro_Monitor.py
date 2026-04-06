from __future__ import annotations

import os

import httpx
import streamlit as st

st.title("Macro Monitor")

api_base = os.getenv("SIP_API_BASE_URL", "http://127.0.0.1:8000")

if st.button("Run Full Pipeline", use_container_width=True):
	with st.spinner("Running ingest -> features -> rankings pipeline..."):
		try:
			run_response = httpx.post(f"{api_base}/pipeline/run", timeout=120.0)
			run_response.raise_for_status()
			st.success("Pipeline execution finished.")
			st.json(run_response.json())
		except Exception as exc:
			st.error(f"Pipeline run failed: {exc}")

status_col, macro_col = st.columns(2)

with status_col:
	st.subheader("Pipeline Status")
	try:
		status_response = httpx.get(f"{api_base}/pipeline/status", timeout=30.0)
		status_response.raise_for_status()
		status_payload = status_response.json()
		st.write(f"Scheduler Enabled: {status_payload.get('scheduler_enabled')}")
		st.write(f"Scheduler Cron: {status_payload.get('scheduler_cron')}")
		st.markdown("#### Source Freshness")
		st.dataframe(status_payload.get("sources", []), use_container_width=True)
	except Exception as exc:
		st.error(f"Could not load pipeline status: {exc}")

with macro_col:
	st.subheader("Latest Macro Raw Series")
	try:
		macro_response = httpx.get(f"{api_base}/monitor/macro/latest", params={"limit": 150}, timeout=30.0)
		macro_response.raise_for_status()
		macro_payload = macro_response.json()
		st.dataframe(macro_payload.get("items", []), use_container_width=True)
	except Exception as exc:
		st.error(f"Could not load macro data: {exc}")
