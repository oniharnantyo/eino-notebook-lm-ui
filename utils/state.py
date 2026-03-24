"""Session state management for the app."""

import streamlit as st


def init_session_state():
    """Initialize all session state variables."""
    # Current notebook context
    if "current_notebook_id" not in st.session_state:
        st.session_state.current_notebook_id = None

    # Chat history for each notebook (keyed by notebook_id)
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = {}

    # Search query for notebook filtering
    if "notebook_search_query" not in st.session_state:
        st.session_state.notebook_search_query = ""

    # Current page for pagination
    if "notebook_page" not in st.session_state:
        st.session_state.notebook_page = 1

    # Response IDs for conversation continuity (keyed by notebook_id)
    if "chat_response_ids" not in st.session_state:
        st.session_state.chat_response_ids = {}

    # Selected sources for chat (keyed by notebook_id, contains set of source_ids)
    if "selected_sources" not in st.session_state:
        st.session_state.selected_sources = {}


def get_selected_sources(notebook_id: str) -> set:
    """Get the set of selected source IDs for a notebook.

    Args:
        notebook_id: UUID of the notebook

    Returns:
        Set of selected source IDs (empty set if none selected)
    """
    return st.session_state.selected_sources.get(notebook_id, set())


def set_selected_sources(notebook_id: str, source_ids: set) -> None:
    """Set the selected sources for a notebook.

    Args:
        notebook_id: UUID of the notebook
        source_ids: Set of source IDs to select
    """
    st.session_state.selected_sources[notebook_id] = source_ids


def toggle_source_selection(notebook_id: str, source_id: str, selected: bool) -> None:
    """Toggle a single source's selection status.

    Args:
        notebook_id: UUID of the notebook
        source_id: UUID of the source
        selected: True to select, False to deselect
    """
    if notebook_id not in st.session_state.selected_sources:
        st.session_state.selected_sources[notebook_id] = set()

    if selected:
        st.session_state.selected_sources[notebook_id].add(source_id)
    else:
        st.session_state.selected_sources[notebook_id].discard(source_id)


def get_current_notebook_id() -> str | None:
    """Get the current notebook ID from session state."""
    return st.session_state.get("current_notebook_id")


def set_current_notebook(notebook_id: str):
    """Set the current notebook and navigate to workspace."""
    st.session_state.current_notebook_id = notebook_id


def clear_current_notebook():
    """Clear the current notebook and return to selection screen."""
    st.session_state.current_notebook_id = None


def get_chat_response_id(notebook_id: str) -> str | None:
    """Get the last response ID for a notebook.

    Args:
        notebook_id: UUID of the notebook

    Returns:
        The last response_id or None if no conversation yet
    """
    return st.session_state.chat_response_ids.get(notebook_id)


def set_chat_response_id(notebook_id: str, response_id: str) -> None:
    """Set the response ID for a notebook.

    Args:
        notebook_id: UUID of the notebook
        response_id: The response ID from the chat API
    """
    st.session_state.chat_response_ids[notebook_id] = response_id
