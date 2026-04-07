from __future__ import annotations

import os
from urllib.parse import quote

import httpx
import streamlit as st

st.title("Theme Explorer")

api_base = os.getenv("SIP_API_BASE_URL", "http://127.0.0.1:8000")
horizon = st.selectbox("Horizon", options=["short", "medium", "long"], index=1)

if st.button("Refresh Rankings", use_container_width=True):
	with st.spinner("Refreshing deterministic rankings..."):
		try:
			refresh_response = httpx.post(f"{api_base}/rankings/refresh", timeout=30.0)
			refresh_response.raise_for_status()
			st.success("Ranking refresh completed.")
		except Exception as exc:
			st.error(f"Failed to refresh rankings: {exc}")

try:
	rankings_response = httpx.get(
		f"{api_base}/rankings",
		params={"entity_type": "theme", "horizon": horizon, "limit": 500},
		timeout=30.0,
	)
	rankings_response.raise_for_status()
	rankings_payload = rankings_response.json()
	theme_items = rankings_payload.get("items", [])
except Exception as exc:
	st.error(f"Could not load theme rankings: {exc}")
	st.stop()

st.subheader("Rankings")
if not theme_items:
	st.info("No theme rankings found. Run ingestion, feature refresh, and ranking refresh first.")
	st.stop()

query_col, page_size_col = st.columns([3, 1])
search_query = query_col.text_input("Search themes", placeholder="Type part of a theme name...").strip().lower()
page_size = page_size_col.selectbox("Rows", options=[10, 20, 50, 100], index=1)

filtered_items = [
	item
	for item in theme_items
	if not search_query or search_query in str(item["entity_id"]).lower()
]

if not filtered_items:
	st.info("No themes match your search.")
	st.stop()

total_pages = max(1, (len(filtered_items) + page_size - 1) // page_size)
page_number = st.number_input("Page", min_value=1, max_value=total_pages, value=1, step=1)
start = (int(page_number) - 1) * page_size
end = start + page_size
paged_items = filtered_items[start:end]
st.caption(f"Showing {start + 1}-{min(end, len(filtered_items))} of {len(filtered_items)} themes")

theme_rows = [
	{
		"Theme": item["entity_id"],
		"score": item["score"],
		"confidence": item["confidence"],
		"scored_at": item["scored_at"],
	}
	for item in paged_items
]
st.dataframe(theme_rows, use_container_width=True)

theme_ids = [str(item["entity_id"]) for item in filtered_items]
selected_theme = st.selectbox("Select Theme", options=theme_ids)

explain_cols = st.columns(2)
explanation_type = explain_cols[0].selectbox("Explanation Type", ["summary", "bull_bear", "catalyst_risk"])
use_cache = explain_cols[1].checkbox("Use cached explanation", value=True)

if st.button("Generate Explanation", use_container_width=True):
	with st.spinner("Generating grounded explanation..."):
		try:
			theme_path = quote(selected_theme, safe="")
			explain_response = httpx.get(
				f"{api_base}/explain/theme/{theme_path}",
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
