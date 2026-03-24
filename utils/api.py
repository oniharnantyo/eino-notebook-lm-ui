"""API client for notebook backend."""

import os
from datetime import datetime
from pathlib import Path
from typing import Any

import requests
import streamlit as st
from dotenv import load_dotenv


def _load_env():
    """Load environment variables from .env file."""
    env_path = Path(".env")
    if env_path.exists():
        load_dotenv(env_path)


# Load environment variables on module import
_load_env()


def _get_env(key: str, default: str = "") -> str:
    """Get environment variable with fallback to default."""
    return os.getenv(key, default)


@st.cache_resource
def get_api_session() -> requests.Session:
    """Get a cached requests session for API calls.

    Using @st.cache_resource ensures the session is reused across all reruns
    without serialization overhead (sessions can't be pickled).
    """
    session = requests.Session()
    session.base_url = _get_env("EINO_API_BASE_URL", "http://localhost:8080/api/v1")

    # Set default headers for authentication if provided
    api_key = _get_env("EINO_API_KEY")
    if api_key:
        session.headers.update({"X-API-Key": api_key})

    api_token = _get_env("EINO_API_TOKEN")
    if api_token:
        session.headers.update({"Authorization": f"Bearer {api_token}"})

    return session


def _get_request_config() -> dict[str, Any]:
    """Get common request configuration from environment."""
    return {
        "timeout": int(_get_env("EINO_API_TIMEOUT", "10")),
        "verify": _get_env("EINO_SSL_VERIFY", "true").lower() == "true"
    }


@st.cache_data(ttl=int(_get_env("EINO_CACHE_TTL", "5")) * 60)
def fetch_notebooks(
    page: int = 1,
    limit: int = 50,
    query: str = "",
    status: str | None = None
) -> dict[str, Any]:
    """Fetch notebooks from the API.

    Args:
        page: Page number for pagination (default: 1)
        limit: Number of items per page (default: 50)
        query: Optional search query string
        status: Optional status filter (e.g., 'active', 'archived')

    Returns:
        API response dict with notebooks list and pagination metadata
    """
    session = get_api_session()
    params = {"page": page, "limit": limit, "q": query}

    if status:
        params["status"] = status

    config = _get_request_config()
    response = session.get(
        f"{session.base_url}/notebooks",
        params=params,
        **config
    )
    response.raise_for_status()
    return response.json()


def clear_notebooks_cache():
    """Clear the notebooks cache."""
    fetch_notebooks.clear()


def create_notebook(title: str, description: str = "", content: str = "", tags: list[str] | None = None) -> dict[str, Any]:
    """Create a new notebook via the API."""
    session = get_api_session()
    payload = {
        "title": title,
        "description": description,
        "content": content,
        "tags": tags or []
    }

    config = _get_request_config()
    response = session.post(
        f"{session.base_url}/notebooks",
        json=payload,
        **config
    )
    response.raise_for_status()

    clear_notebooks_cache()
    return response.json()


def get_notebook_by_id(notebook_id: str) -> dict[str, Any] | None:
    """Fetch a single notebook by ID."""
    session = get_api_session()

    try:
        config = _get_request_config()
        response = session.get(
            f"{session.base_url}/notebooks/{notebook_id}",
            **config
        )
        response.raise_for_status()
        return response.json()
    except requests.HTTPError as e:
        if e.response.status_code == 404:
            return None
        raise


def update_notebook(
    notebook_id: str,
    title: str | None = None,
    description: str | None = None,
    content: str | None = None,
    tags: list[str] | None = None,
    status: str | None = None
) -> dict[str, Any]:
    """Update an existing notebook."""
    session = get_api_session()
    payload = {}

    if title is not None:
        payload["title"] = title
    if description is not None:
        payload["description"] = description
    if content is not None:
        payload["content"] = content
    if tags is not None:
        payload["tags"] = tags
    if status is not None:
        payload["status"] = status

    config = _get_request_config()
    response = session.patch(
        f"{session.base_url}/notebooks/{notebook_id}",
        json=payload,
        **config
    )
    response.raise_for_status()

    clear_notebooks_cache()
    return response.json()


def delete_notebook(notebook_id: str) -> None:
    """Delete a notebook by ID."""
    session = get_api_session()
    config = _get_request_config()
    response = session.delete(
        f"{session.base_url}/notebooks/{notebook_id}",
        **config
    )
    response.raise_for_status()

    clear_notebooks_cache()


def format_datetime(dt_string: str) -> str:
    """Format ISO datetime string for display."""
    try:
        dt = datetime.fromisoformat(dt_string.replace("Z", "+00:00"))
        now = datetime.now(dt.tzinfo)

        delta = now - dt

        if delta.seconds < 60:
            return "Just now"
        elif delta.seconds < 3600:
            minutes = delta.seconds // 60
            return f"{minutes} minute{'s' if minutes > 1 else ''} ago"
        elif delta.seconds < 86400:
            hours = delta.seconds // 3600
            return f"{hours} hour{'s' if hours > 1 else ''} ago"
        elif delta.days == 1:
            return "Yesterday"
        elif delta.days < 7:
            return f"{delta.days} days ago"
        else:
            return dt.strftime("%b %d, %Y")
    except (ValueError, AttributeError):
        return dt_string


@st.cache_data(ttl=int(_get_env("EINO_CACHE_TTL", "5")) * 60)
def fetch_sources(
    notebook_id: str,
    page: int = 1,
    limit: int = 50
) -> dict[str, Any]:
    """Fetch sources for a notebook from the API.

    Args:
        notebook_id: UUID of the notebook
        page: Page number for pagination (default: 1)
        limit: Number of items per page (default: 50)

    Returns:
        API response dict with sources list and pagination metadata:
        {
            "sources": [...],
            "total": 10,
            "page": 1,
            "limit": 50,
            "total_pages": 1
        }
    """
    session = get_api_session()
    params = {"page": page, "limit": limit}

    config = _get_request_config()
    response = session.get(
        f"{session.base_url}/notebooks/{notebook_id}/sources",
        params=params,
        **config
    )
    response.raise_for_status()
    return response.json()


def clear_sources_cache():
    """Clear the sources cache."""
    fetch_sources.clear()


def get_source_icon(content_type: str, filename: str = "") -> str:
    """Get appropriate icon for source based on content type or filename.

    Args:
        content_type: MIME type (e.g., "application/pdf")
        filename: Optional filename as fallback

    Returns:
        Material icon name string
    """
    # First try content type mapping
    content_type_map = {
        # Documents
        "application/pdf": "article",
        "application/msword": "description",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "description",
        "application/vnd.oasis.opendocument.text": "description",
        "application/rtf": "description",

        # Text & Markdown
        "text/markdown": "notes",
        "text/plain": "subject",
        "text/csv": "table_chart",

        # Spreadsheets
        "application/vnd.ms-excel": "table_chart",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "table_chart",
        "application/vnd.oasis.opendocument.spreadsheet": "table_chart",

        # Presentations
        "application/vnd.ms-powerpoint": "slideshow",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation": "slideshow",
        "application/vnd.oasis.opendocument.presentation": "slideshow",

        # Images
        "image/jpeg": "image",
        "image/png": "image",
        "image/gif": "image",
        "image/svg+xml": "image",
        "image/webp": "image",

        # Audio
        "audio/mpeg": "music_note",
        "audio/wav": "music_note",
        "audio/flac": "music_note",

        # Video
        "video/mp4": "movie",
        "video/quicktime": "movie",
        "video/x-msvideo": "movie",

        # Archives
        "application/zip": "folder_zip",
        "application/x-tar": "folder_zip",
        "application/gzip": "folder_zip",

        # JSON/Data
        "application/json": "data_object",
        "application/xml": "code",

        # Default for octet-stream (unknown binary)
        "application/octet-stream": "insert_drive_file",
    }

    icon = content_type_map.get(content_type)

    # Fallback to filename-based detection if content type is generic
    if not icon or content_type == "application/octet-stream":
        if filename:
            return _get_icon_from_filename(filename)

    return icon or "insert_drive_file"


def _get_icon_from_filename(filename: str) -> str:
    """Get icon based on filename extension.

    Args:
        filename: The filename to extract extension from

    Returns:
        Material icon name string
    """
    ext = filename.split(".")[-1].lower() if "." in filename else ""

    icon_map = {
        # Documents
        "pdf": "article",
        "doc": "description", "docx": "description",
        "odt": "description", "rtf": "description",

        # Text & Markdown
        "md": "notes", "markdown": "notes",
        "txt": "subject", "text": "subject", "log": "subject",

        # Spreadsheets
        "xls": "table_chart", "xlsx": "table_chart",
        "csv": "table_chart", "ods": "table_chart",

        # Presentations
        "ppt": "slideshow", "pptx": "slideshow", "key": "slideshow",
        "odp": "slideshow",

        # Code files
        "py": "code", "js": "javascript", "ts": "code",
        "jsx": "code", "tsx": "code", "html": "code",
        "css": "code", "scss": "code", "json": "data_object",
        "yaml": "data_object", "yml": "data_object", "xml": "code",

        # Images
        "jpg": "image", "jpeg": "image", "png": "image",
        "gif": "image", "svg": "image", "webp": "image",

        # Audio
        "mp3": "music_note", "wav": "music_note", "flac": "music_note",
        "aac": "music_note", "ogg": "music_note", "m4a": "music_note",

        # Video
        "mp4": "movie", "avi": "movie", "mkv": "movie",
        "mov": "movie", "webm": "movie", "m4v": "movie",

        # Archives
        "zip": "folder_zip", "rar": "folder_zip",
        "7z": "folder_zip", "tar": "folder_zip",
        "gz": "folder_zip", "bz2": "folder_zip", "xz": "folder_zip",
    }

    return icon_map.get(ext, "insert_drive_file")


@st.cache_data(ttl=int(_get_env("EINO_CACHE_TTL", "5")) * 60)
def fetch_conversations(
    notebook_id: str,
    page: int = 1,
    limit: int = 10,
    model: str | None = None,
    previous_response_id: str | None = None
) -> dict[str, Any]:
    """Fetch conversations for a notebook from the API.

    Args:
        notebook_id: UUID of the notebook
        page: Page number for pagination (default: 1)
        limit: Number of items per page (default: 10, max: 100)
        model: Optional filter by model name (e.g., "gpt-4")
        previous_response_id: Optional filter by parent response ID

    Returns:
        API response dict with conversations list and pagination metadata:
        {
            "conversations": [...],
            "total": 42,
            "page": 1,
            "limit": 10,
            "total_pages": 5
        }
    """
    session = get_api_session()
    params = {"page": page, "limit": min(limit, 100)}  # Enforce max limit of 100

    if model:
        params["model"] = model
    if previous_response_id:
        params["previous_response_id"] = previous_response_id

    config = _get_request_config()
    response = session.get(
        f"{session.base_url}/notebooks/{notebook_id}/conversations",
        params=params,
        **config
    )
    response.raise_for_status()
    return response.json()


def clear_conversations_cache():
    """Clear the conversations cache."""
    fetch_conversations.clear()
