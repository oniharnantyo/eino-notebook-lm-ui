"""Eino Notebook UI - A NotebookLM clone built with Streamlit."""

__version__ = "0.1.0"

from eino_notebook_ui.app_pages import notebook_selection, notebook_workspace
from eino_notebook_ui.utils.state import init_session_state

__all__ = [
    "notebook_selection",
    "notebook_workspace",
    "init_session_state",
    "__version__",
]
