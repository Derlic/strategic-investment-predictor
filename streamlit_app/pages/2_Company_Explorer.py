from __future__ import annotations

import os

import httpx
import streamlit as st

st.title("Company Explorer")

api_base = os.getenv("SIP_API_BASE_URL", "http://127.0.0.1:8000")
horizon = st.selectbox("Horizon", options=["short", "medium", "long"], index=1)

try:
	rankings_response = httpx.get(
		f"{api_base}/rankings",
		params={"entity_type": "company", "horizon": horizon, "limit": 100},
		timeout=30.0,
	)
	rankings_response.raise_for_status()
	rankings_payload = rankings_response.json()
	company_items = rankings_payload.get("items", [])
except Exception as exc:
	st.error(f"Could not load company rankings: {exc}")
	st.stop()

st.subheader("Company Rankings")
if not company_items:
	st.info("No company rankings found. Run SEC ingestion, feature refresh, and ranking refresh first.")
	st.stop()

company_rows = [
	{
		"Company": item["entity_id"],
		"score": item["score"],
		"confidence": item["confidence"],
		"scored_at": item["scored_at"],
	}
	for item in company_items
]
st.dataframe(company_rows, use_container_width=True)

tickers = [str(item["entity_id"]) for item in company_items]
selected_ticker = st.selectbox("Select Company", options=tickers)

left, right = st.columns(2)
explanation_type = left.selectbox("Explanation Type", ["summary", "bull_bear", "catalyst_risk"])
use_cache = right.checkbox("Use cached explanation", value=True)

if st.button("Generate Company Explanation", use_container_width=True):
	with st.spinner("Generating grounded explanation..."):
		try:
			explain_response = httpx.get(
				f"{api_base}/explain/company/{selected_ticker}",
				params={
					"horizon": horizon,
					"explanation_type": explanation_type,
					"use_cache": use_cache,
				},
				timeout=60.0,
			)
			explain_response.raise_for_status()
			explain_payload = explain_response.json()

			st.markdown("### Grounded Explanation")
			st.caption(
				f"Model: {explain_payload.get('model_name')} | "
				f"Cached: {explain_payload.get('cached')} | "
				f"Generated: {explain_payload.get('generated_at')}"
			)
			st.text_area("Explanation", explain_payload.get("text", ""), height=320)
		except Exception as exc:
			st.error(f"Failed to generate explanation: {exc}")

try:
	feature_response = httpx.get(
		f"{api_base}/features/company/{selected_ticker}",
		params={"limit": 20},
		timeout=30.0,
	)
	feature_response.raise_for_status()
	feature_payload = feature_response.json()
	st.markdown("### Company Features")
	st.dataframe(feature_payload.get("items", []), use_container_width=True)
except Exception as exc:
	st.warning(f"Could not load company features: {exc}")
