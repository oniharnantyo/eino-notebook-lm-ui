"""NotebookLM Clone - Main entry point."""

import streamlit as st
from app_pages import notebook_selection, notebook_workspace
from utils.state import init_session_state

# Configure page
st.set_page_config(
    page_title="NotebookLM Clone",
    page_icon=":material/description:",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state
init_session_state()

# Route based on current notebook
if st.session_state.get("current_notebook_id") is None:
    notebook_selection.show()
else:
    notebook_workspace.show()
