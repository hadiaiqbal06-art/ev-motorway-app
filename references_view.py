from pathlib import Path
import pandas as pd
import streamlit as st

REFERENCES_DIR = Path("references")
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
    st.markdown(
        '<div class="section-heading">Section E — References &amp; Sources</div>',
        unsafe_allow_html=True,
    )

    readme_text = load_references_readme()
    with st.container(border=True):
        st.subheader("Reference Notes (README.md)")
        if readme_text.strip():
            st.markdown(readme_text)
        else:
            st.info("Add `references/README.md` to display notes here.")

    sources_df = load_references_sources()
    with st.container(border=True):
        st.subheader("Source Dataset (sources.csv)")
        if not sources_df.empty:
            st.dataframe(sources_df, use_container_width=True, hide_index=True)
        else:
            st.info("Add `references/sources.csv` to display sources here.")
