"""Data layer for notebooks using the API."""

from typing import Optional

import streamlit as st
from eino_notebook_ui.utils.api import (
    fetch_notebooks,
    fetch_sources,
    get_notebook_by_id as api_get_notebook_by_id,
    create_notebook as api_create_notebook,
    update_notebook as api_update_notebook,
    delete_notebook as api_delete_notebook,
    format_datetime,
    get_source_icon,
)


def load_notebooks(page: int = 1, limit: int = 50, query: str = "", status: Optional[str] = "active") -> list:
    """Load notebooks from the API.

    Args:
        page: Page number for pagination
        limit: Number of items per page
        query: Optional search query
        status: Filter by status (default: "active")

    Returns:
        List of notebook objects with normalized fields for UI compatibility
    """
    try:
        response = fetch_notebooks(page=page, limit=limit, query=query, status=status or "active")

        # Transform API response to match UI expectations
        # API returns: id, title, description, content, status, tags, created_at, updated_at
        # UI expects: id, name, description, source_count, last_updated, tags
        notebooks = []
        for nb in response.get("notebooks", []):
            notebooks.append({
                "id": nb["id"],
                "name": nb["title"],  # Map title -> name for UI compatibility
                "title": nb["title"],  # Keep original title too
                "description": nb.get("description", ""),
                "content": nb.get("content", ""),
                "status": nb.get("status", "active"),
                "tags": nb.get("tags", []),
                "source_count": nb.get("source_count", 0),  # Use API count if available
                "last_updated": format_datetime(nb.get("updated_at", "")),
                "created_at": nb.get("created_at", ""),
                "updated_at": nb.get("updated_at", ""),
            })

        return notebooks
    except Exception as e:
        st.error(f"Failed to load notebooks: {e}")
        return []


def load_sources(notebook_id: str, page: int = 1, limit: int = 50) -> list:
    """Load sources for a notebook from the API.

    Args:
        notebook_id: UUID of the notebook
        page: Page number for pagination (default: 1)
        limit: Number of items per page (default: 50)

    Returns:
        List of source objects with normalized fields for UI compatibility
    """
    try:
        response = fetch_sources(notebook_id, page=page, limit=limit)

        # Transform API response to match UI expectations
        # API returns: id, notebook_id, title, content_type, created_at, updated_at
        # UI expects: id, name, status, error, and icon support
        sources = []
        for src in response.get("sources", []):
            source_id = src["id"]

            sources.append({
                "id": source_id,
                "name": src.get("title", "Untitled"),
                "title": src.get("title", "Untitled"),
                "notebook_id": src.get("notebook_id", ""),
                "content_type": src.get("content_type", "application/octet-stream"),
                "status": src.get("status", "completed"),  # pending, processing, completed, failed
                "error": src.get("error", ""),
                "created_at": src.get("created_at", ""),
                "updated_at": src.get("updated_at", ""),
                "last_updated": format_datetime(src.get("updated_at", "")),
            })

        return sources
    except Exception as e:
        st.error(f"Failed to load sources: {e}")
        return []


def get_notebook_by_id(notebook_id: str, include_sources: bool = True) -> dict | None:
    """Get a notebook by its ID from the API.

    Args:
        notebook_id: UUID of the notebook
        include_sources: Whether to fetch sources for this notebook (default: True)

    Returns normalized notebook object with UI-compatible fields.
    """
    try:
        nb = api_get_notebook_by_id(notebook_id)
        if nb:
            # Load sources if requested
            sources = []
            source_count = 0
            if include_sources:
                sources = load_sources(notebook_id)
                source_count = len(sources)

            return {
                "id": nb["id"],
                "name": nb["title"],
                "title": nb["title"],
                "description": nb.get("description", ""),
                "content": nb.get("content", ""),
                "status": nb.get("status", "active"),
                "tags": nb.get("tags", []),
                "source_count": source_count,
                "sources": sources,  # Include sources in notebook object
                "last_updated": format_datetime(nb.get("updated_at", "")),
                "created_at": nb.get("created_at", ""),
                "updated_at": nb.get("updated_at", ""),
            }
        return None
    except Exception as e:
        st.error(f"Failed to load notebook: {e}")
        return None


def create_notebook(title: str, description: str = "", tags: list[str] | None = None) -> dict | None:
    """Create a new notebook via the API.

    Returns normalized notebook object or None on failure.
    """
    try:
        nb = api_create_notebook(title=title, description=description, tags=tags)
        return {
            "id": nb["id"],
            "name": nb["title"],
            "title": nb["title"],
            "description": nb.get("description", ""),
            "content": nb.get("content", ""),
            "status": nb.get("status", "active"),
            "tags": nb.get("tags", []),
            "source_count": 0,
            "sources": [],
            "last_updated": format_datetime(nb.get("updated_at", "")),
            "created_at": nb.get("created_at", ""),
            "updated_at": nb.get("updated_at", ""),
        }
    except Exception as e:
        st.error(f"Failed to create notebook: {e}")
        return None


def rename_notebook(notebook_id: str, new_title: str) -> bool:
    """Rename an existing notebook.

    Returns True on success, False on failure.
    """
    try:
        api_update_notebook(notebook_id, title=new_title)
        return True
    except Exception as e:
        st.error(f"Failed to rename notebook: {e}")
        return False


def delete_notebook(notebook_id: str) -> bool:
    """Delete a notebook.

    Returns True on success, False on failure.
    Also clears chat history for this notebook.
    """
    try:
        api_delete_notebook(notebook_id)

        # Clear chat history for this notebook
        if "chat_history" in st.session_state and notebook_id in st.session_state.chat_history:
            del st.session_state.chat_history[notebook_id]

        return True
    except Exception as e:
        st.error(f"Failed to delete notebook: {e}")
        return False


def add_source_to_notebook(
    notebook_id: str,
    file_data: tuple[str, bytes, str] | None = None,
    url: str | None = None,
    content: str | None = None,
    title: str | None = None,
    source_type: str | None = None
) -> dict | None:
    """Add a source to a notebook via async knowledge API.

    Args:
        notebook_id: UUID of the notebook
        file_data: Optional tuple of (filename, file_bytes, content_type)
        url: Optional URL to scrape
        content: Optional direct text/markdown content
        title: Optional title for the source
        source_type: Optional source type (document, website, text, api, other)

    Returns:
        Dict with source_id, status, and status_stream_url, or None on failure
    """
    try:
        from eino_notebook_ui.utils.api import create_knowledge_async
        result = create_knowledge_async(
            notebook_id=notebook_id,
            file_data=file_data,
            url=url,
            content=content,
            title=title,
            source_type=source_type
        )

        # Clear sources cache so new source appears after processing
        from eino_notebook_ui.utils.api import clear_sources_cache
        clear_sources_cache()

        return {
            "source_id": result["source_id"],
            "status": result["status"],
            "status_stream_url": result.get("status_stream_url", ""),
        }
    except Exception as e:
        st.error(f"Failed to add source: {e}")
        return None


def stream_source_status(notebook_id: str, source_id: str):
    """Stream status updates for a source being processed.

    Args:
        notebook_id: UUID of the notebook
        source_id: UUID of the source

    Yields:
        Status event dicts with keys: source_id, status, error, updated_at
    """
    from eino_notebook_ui.utils.api import stream_knowledge_status
    try:
        yield from stream_knowledge_status(notebook_id, source_id)
    except Exception as e:
        yield {
            "source_id": source_id,
            "status": "failed",
            "error": str(e),
            "updated_at": None
        }


def get_source_icon_for_display(source: dict) -> str:
    """Get the appropriate icon for a source.

    Args:
        source: Source object with content_type and title/name fields

    Returns:
        Material icon name string
    """
    content_type = source.get("content_type", "application/octet-stream")
    filename = source.get("title") or source.get("name", "")
    return get_source_icon(content_type, filename)


def get_source_by_id(notebook_id: str, source_id: str) -> dict | None:
    """Get a source by its ID from the API.

    Args:
        notebook_id: UUID of the notebook
        source_id: UUID of the source

    Returns:
        Normalized source object with UI-compatible fields, or None if not found
    """
    try:
        from eino_notebook_ui.utils.api import get_source_by_id as api_get_source_by_id
        src = api_get_source_by_id(notebook_id, source_id)
        if src:
            return {
                "id": src["id"],
                "notebook_id": src.get("notebook_id", ""),
                "name": src.get("title", "Untitled"),
                "title": src.get("title", "Untitled"),
                "uri": src.get("uri", ""),
                "content_type": src.get("content_type", "application/octet-stream"),
                "content": src.get("content", ""),
                "chunk_count": src.get("chunk_count", 0),
                "total_size": src.get("total_size", 0),
                "metadata": src.get("metadata", {}),
                "status": src.get("status", "unknown"),
                "error": src.get("error", ""),
                "created_at": src.get("created_at", ""),
                "updated_at": src.get("updated_at", ""),
            }
        return None
    except Exception as e:
        st.error(f"Failed to load source: {e}")
        return None


def delete_source(notebook_id: str, source_id: str) -> bool:
    """Delete a source from a notebook.

    Args:
        notebook_id: UUID of the notebook
        source_id: UUID of the source to delete

    Returns:
        True on success, False on failure
    """
    try:
        from eino_notebook_ui.utils.api import delete_source as api_delete_source
        api_delete_source(notebook_id, source_id)

        # Clear sources cache
        from eino_notebook_ui.utils.api import clear_sources_cache
        clear_sources_cache()

        # Remove from selected sources if present
        if "selected_sources" in st.session_state and notebook_id in st.session_state.selected_sources:
            st.session_state.selected_sources[notebook_id].discard(source_id)

        return True
    except Exception as e:
        st.error(f"Failed to delete source: {e}")
        return False


def load_conversations(
    notebook_id: str,
    page: int = 1,
    limit: int = 10,
    model: str | None = None,
    previous_response_id: str | None = None
) -> dict:
    """Load conversations for a notebook from the API.

    Args:
        notebook_id: UUID of the notebook
        page: Page number for pagination (default: 1)
        limit: Number of items per page (default: 10)
        model: Optional filter by model name
        previous_response_id: Optional filter by parent response ID

    Returns:
        Dict with conversations list and pagination metadata:
        {
            "conversations": [...],  # List of conversation objects with messages
            "total": 42,
            "page": 1,
            "limit": 10,
            "total_pages": 5
        }
    """
    try:
        from eino_notebook_ui.utils.api import fetch_conversations
        response = fetch_conversations(
            notebook_id=notebook_id,
            page=page,
            limit=limit,
            model=model,
            previous_response_id=previous_response_id
        )

        # Transform API response to match UI expectations
        conversations = []
        for conv in response.get("conversations", []):
            # Parse request_input (user messages) and response_message (assistant message)
            request_input = conv.get("request_input", [])
            response_message = conv.get("response_message", {})

            # Build message list for chat history
            messages = []
            for msg in request_input:
                messages.append({
                    "role": msg.get("role", "user"),
                    "content": msg.get("content", "")
                })

            # Add assistant response if present
            if response_message and response_message.get("content"):
                messages.append({
                    "role": response_message.get("role", "assistant"),
                    "content": response_message.get("content", "")
                })

            conversations.append({
                "id": conv["id"],
                "response_id": conv.get("response_id"),
                "previous_response_id": conv.get("previous_response_id"),
                "messages": messages,  # Full conversation messages
                "created_at": conv.get("created_at", ""),
                "formatted_time": format_datetime(conv.get("created_at", "")),
            })

        return {
            "conversations": conversations,
            "total": response.get("total", 0),
            "page": response.get("page", 1),
            "limit": response.get("limit", limit),
            "total_pages": response.get("total_pages", 0),
        }
    except Exception as e:
        st.error(f"Failed to load conversations: {e}")
        return {
            "conversations": [],
            "total": 0,
            "page": 1,
            "limit": limit,
            "total_pages": 0,
        }
