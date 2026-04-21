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

    # Source upload tracking (keyed by source_id, contains status dicts)
    if "source_uploads" not in st.session_state:
        st.session_state.source_uploads = {}

    # Show add source dialog flag
    if "show_add_source" not in st.session_state:
        st.session_state.show_add_source = False

    # View source dialog - track which source to view
    if "view_source_id" not in st.session_state:
        st.session_state.view_source_id = None

    # Delete source confirmation flag
    if "confirm_delete_source" not in st.session_state:
        st.session_state.confirm_delete_source = False

    # Delete source ID for confirmation dialog
    if "delete_source_id" not in st.session_state:
        st.session_state.delete_source_id = None

    # View mindmap dialog - track which mindmap artifact to view
    if "view_mindmap_id" not in st.session_state:
        st.session_state.view_mindmap_id = None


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


# ============================================================================
# Source Upload State Management
# ============================================================================

def track_source_upload(source_id: str, status: str, title: str = "") -> None:
    """Track a source upload in session state.

    Args:
        source_id: UUID of the source being uploaded
        status: Current status (pending, processing, completed, failed)
        title: Optional title of the source
    """
    if source_id not in st.session_state.source_uploads:
        st.session_state.source_uploads[source_id] = {
            "id": source_id,
            "title": title,
            "status": status,
            "error": None
        }
    else:
        st.session_state.source_uploads[source_id]["status"] = status


def update_source_upload_status(source_id: str, status: str, error: str | None = None) -> None:
    """Update the status of a tracked source upload.

    Args:
        source_id: UUID of the source
        status: New status
        error: Optional error message if status is "failed"
    """
    if source_id in st.session_state.source_uploads:
        st.session_state.source_uploads[source_id]["status"] = status
        if error:
            st.session_state.source_uploads[source_id]["error"] = error


def get_source_upload_status(source_id: str) -> dict | None:
    """Get the status of a tracked source upload.

    Args:
        source_id: UUID of the source

    Returns:
        Upload status dict or None if not tracked
    """
    return st.session_state.source_uploads.get(source_id)


def get_pending_uploads() -> list[dict]:
    """Get all source uploads that are not yet completed.

    Returns:
        List of upload status dicts for non-completed uploads
    """
    return [
        upload for upload in st.session_state.source_uploads.values()
        if upload["status"] not in ("completed", "failed")
    ]


def remove_source_upload(source_id: str) -> None:
    """Remove a source upload from tracking.

    Args:
        source_id: UUID of the source to remove
    """
    if source_id in st.session_state.source_uploads:
        del st.session_state.source_uploads[source_id]


def show_add_source_dialog(show: bool = True) -> None:
    """Show or hide the add source dialog.

    Args:
        show: True to show, False to hide
    """
    st.session_state.show_add_source = show


def is_add_source_dialog_visible() -> bool:
    """Check if the add source dialog is currently visible.

    Returns:
        True if dialog should be shown
    """
    return st.session_state.get("show_add_source", False)


# ============================================================================
# View Source Dialog State Management
# ============================================================================

def show_view_source_dialog(source_id: str) -> None:
    """Show the view source dialog for a specific source.

    Args:
        source_id: UUID of the source to view
    """
    # Clear any existing delete confirmation to avoid conflicts
    st.session_state.delete_source_id = None
    st.session_state.confirm_delete_source = False
    st.session_state.view_source_id = source_id


def hide_view_source_dialog() -> None:
    """Hide the view source dialog."""
    st.session_state.view_source_id = None
    st.session_state.confirm_delete_source = False


def get_view_source_id() -> str | None:
    """Get the ID of the source currently being viewed.

    Returns:
        Source ID or None if no source is being viewed
    """
    return st.session_state.get("view_source_id")


def show_delete_source_confirmation(source_id: str) -> None:
    """Show delete confirmation for a specific source.

    Args:
        source_id: UUID of the source to delete
    """
    # Clear any existing view state to avoid conflicts
    st.session_state.view_source_id = None
    st.session_state.confirm_delete_source = True
    st.session_state.delete_source_id = source_id


def get_delete_source_id() -> str | None:
    """Get the ID of the source pending deletion.

    Returns:
        Source ID or None if no deletion pending
    """
    return st.session_state.get("delete_source_id")


def clear_delete_source_confirmation() -> None:
    """Clear the delete source confirmation state."""
    st.session_state.confirm_delete_source = False
    st.session_state.delete_source_id = None


# ============================================================================
# URL Navigation Helpers
# ============================================================================

def navigate_to_workspace(notebook_id: str) -> None:
    """Navigate to a notebook workspace using URL query parameters.

    Args:
        notebook_id: UUID of the notebook to open
    """
    st.query_params["page"] = "workspace"
    st.query_params["notebook_id"] = notebook_id
    st.rerun()


def navigate_to_home() -> None:
    """Navigate to the home page (notebook selection)."""
    # Clear dialog state to prevent dialogs from reopening on return
    st.session_state.view_source_id = None
    st.session_state.confirm_delete_source = False
    st.session_state.delete_source_id = None
    st.session_state.show_add_source = False
    # Clear all query parameters
    st.query_params.clear()
    st.rerun()


def get_current_notebook_id_from_url() -> str | None:
    """Get the current notebook ID from URL query parameters.

    Returns:
        The notebook ID from URL, or None if not on workspace page
    """
    query_params = st.query_params
    if query_params.get("page") == "workspace":
        return query_params.get("notebook_id")
    return None


# ============================================================================
# Mindmap Dialog State Management
# ============================================================================

def show_mindmap_dialog(artifact_id: str) -> None:
    """Show the mindmap visualization dialog for a specific artifact.

    Args:
        artifact_id: UUID of the mindmap artifact to view
    """
    st.session_state.view_mindmap_id = artifact_id


def hide_mindmap_dialog() -> None:
    """Hide the mindmap visualization dialog."""
    st.session_state.view_mindmap_id = None


def get_view_mindmap_id() -> str | None:
    """Get the ID of the mindmap artifact currently being viewed.

    Returns:
        Artifact ID or None if no mindmap is being viewed
    """
    return st.session_state.get("view_mindmap_id")
