from pathlib import Path

import pandas as pd
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
REFERENCES_DIR = BASE_DIR / "references"
README_PATH = REFERENCES_DIR / "README.md"
SOURCES_PATH = REFERENCES_DIR / "sources.csv"


@st.cache_data
def load_references_readme() -> str:
    if not README_PATH.exists():
        return ""
    return README_PATH.read_text(encoding="utf-8")


@st.cache_data
def load_references_sources() -> pd.DataFrame:
    if not SOURCES_PATH.exists():
        return pd.DataFrame()
    return pd.read_csv(SOURCES_PATH)


def render_references_tab() -> None:
    readme_text = load_references_readme()
    with st.container(border=True):
        st.subheader("Reference Notes", anchor=False)
        if readme_text.strip():
            st.markdown(readme_text)
        else:
            st.info("Add references/README.md to display reference notes here.")

    sources_df = load_references_sources()
    with st.container(border=True):
        st.subheader("Source Dataset", anchor=False)
        if not sources_df.empty:
            column_config = {}
            if "car" in sources_df.columns:
                column_config["car"] = st.column_config.TextColumn("Car")
            if "source" in sources_df.columns:
                column_config["source"] = st.column_config.TextColumn("Source")
            if "url" in sources_df.columns:
                column_config["url"] = st.column_config.LinkColumn("URL")
            if "information" in sources_df.columns:
                column_config["information"] = st.column_config.TextColumn("Details")
            st.dataframe(
                sources_df,
                width="stretch",
                hide_index=True,
                column_config=column_config,
            )
        else:
            st.info("Add references/sources.csv to display source records here.")
