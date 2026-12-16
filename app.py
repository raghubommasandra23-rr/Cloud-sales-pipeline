# app.py
# Streamlit app: upload a sales CSV, run the pipeline, view the results.
# Start it with:  streamlit run app.py

import time
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from pipeline.cleaning import read_sales_file, clean_data, check_columns
from pipeline import storage

load_dotenv()  # reads BUCKET_NAME and AWS keys from the .env file

st.set_page_config(page_title="Sales Data Pipeline", layout="wide")
st.title("Automated Cloud Data Pipeline")
st.write("Upload a retail sales CSV. The file is stored in S3 (raw/), cleaned with "
         "pandas and DuckDB SQL, and the results are saved back to S3 (processed/).")

uploaded = st.file_uploader("Choose a sales CSV file", type=["csv"])

if uploaded is not None:
    file_bytes = uploaded.getvalue()
    st.write(f"File: **{uploaded.name}** ({len(file_bytes) / 1_000_000:.1f} MB)")

    if st.button("Run pipeline", type="primary"):
        start = time.time()
        try:
            with st.spinner("Uploading to S3 raw/ ..."):
                raw_key = storage.upload_raw(file_bytes, uploaded.name)

            with st.spinner("Reading from S3 and cleaning ..."):
                df = read_sales_file(storage.download_file(raw_key))
                missing = check_columns(df)
                if missing:
                    st.error("This file is missing required columns: " + ", ".join(missing))
                    st.stop()
                clean, rejected, summary = clean_data(df)

            with st.spinner("Saving results to S3 processed/ ..."):
                keys = storage.save_results(clean, rejected, summary, uploaded.name)

            summary["total_seconds"] = round(time.time() - start, 2)
            st.session_state["clean"] = clean
            st.session_state["rejected"] = rejected
            st.session_state["summary"] = summary
            st.session_state["keys"] = keys
            st.success(f"Done in {summary['total_seconds']} seconds.")
        except Exception as e:
            st.error(f"The pipeline could not run: {e}")

if "summary" in st.session_state:
    clean = st.session_state["clean"]
    rejected = st.session_state["rejected"]
    summary = st.session_state["summary"]

    st.header("Data quality summary")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Rows in", f"{summary['rows_in']:,}")
    c2.metric("Clean rows", f"{summary['rows_clean']:,}")
    c3.metric("Rejected rows", f"{summary['rows_rejected']:,} ({summary['rejected_percent']}%)")
    c4.metric("Missing customer ID (kept)", f"{summary['missing_customer_id_kept']:,}")

    st.subheader("Rows removed per rule")
    per_rule = pd.Series(summary["rows_removed_per_rule"], name="rows")
    st.bar_chart(per_rule)

    st.write("Files saved in S3:")
    st.json(st.session_state["keys"])

    st.header("Sales charts (clean data)")
    clean["Month"] = clean["InvoiceDate"].dt.to_period("M").astype(str)

    st.subheader("Revenue by month")
    st.line_chart(clean.groupby("Month")["Revenue"].sum())

    col_a, col_b = st.columns(2)
    with col_a:
        st.subheader("Top 10 products by revenue")
        top_products = (clean.groupby("Description")["Revenue"].sum()
                        .sort_values(ascending=False).head(10))
        st.bar_chart(top_products, horizontal=True)
    with col_b:
        st.subheader("Top 10 countries by revenue")
        top_countries = (clean.groupby("Country")["Revenue"].sum()
                         .sort_values(ascending=False).head(10))
        st.bar_chart(top_countries, horizontal=True)

    with st.expander("See rejected rows (first 200)"):
        st.dataframe(rejected.head(200))
