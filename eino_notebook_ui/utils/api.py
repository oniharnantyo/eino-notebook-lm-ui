"""API client for notebook backend."""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Generator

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


def _extract_error_message(error: requests.HTTPError) -> str:
    """Extract error message from API response.

    Args:
        error: The HTTPError exception from a failed request

    Returns:
        The error message from the response body, or a generic error message
    """
    try:
        error_data = error.response.json()
        # Try common error message fields
        return error_data.get("message") or error_data.get("error") or str(error)
    except (json.JSONDecodeError, AttributeError):
        return str(error)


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
    try:
        response.raise_for_status()
        return response.json()
    except requests.HTTPError as e:
        st.error(_extract_error_message(e))
        raise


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
    try:
        response.raise_for_status()
    except requests.HTTPError as e:
        st.error(_extract_error_message(e))
        raise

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
    try:
        response.raise_for_status()
    except requests.HTTPError as e:
        st.error(_extract_error_message(e))
        raise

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
    try:
        response.raise_for_status()
    except requests.HTTPError as e:
        st.error(_extract_error_message(e))
        raise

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


# ============================================================================
# Async Knowledge Ingestion API
# ============================================================================

def create_knowledge_async(
    notebook_id: str,
    file_data: tuple[str, bytes, str] | None = None,
    url: str | None = None,
    content: str | None = None,
    title: str | None = None,
    source_type: str | None = None,
    metadata: dict[str, Any] | None = None,
    sub_indexes: list[str] | None = None
) -> dict[str, Any]:
    """Create a knowledge source asynchronously.

    Args:
        notebook_id: UUID of the notebook
        file_data: Optional tuple of (filename, file_bytes, content_type) for file upload
        url: Optional URL to scrape
        content: Optional direct text/markdown content
        title: Optional title for the source
        source_type: Optional source type (document, website, text, api, other)
        metadata: Optional JSON metadata dict
        sub_indexes: Optional list of sub-index names

    Returns:
        API response with source_id, status, and status_stream_url:
        {
            "source_id": "uuid",
            "status": "pending",
            "status_stream_url": "/api/v1/..."
        }

    Raises:
        ValueError: If none of file_data, url, or content are provided
    """
    if not any([file_data, url, content]):
        raise ValueError("At least one of file_data, url, or content must be provided")

    session = get_api_session()

    # Build multipart form data
    # Note: notebook_id is already in the URL path, so we don't include it in form_data
    # This avoids duplication issues, especially with file uploads
    form_data = {
        "async": "true"
    }

    files = {}
    if file_data:
        filename, file_bytes, content_type = file_data
        files["file"] = (filename, file_bytes, content_type)

    if url:
        form_data["url"] = url

    if content:
        form_data["content"] = content

    if title:
        form_data["title"] = title

    if source_type:
        form_data["source_type"] = source_type

    if metadata:
        form_data["metadata"] = json.dumps(metadata)

    if sub_indexes:
        form_data["sub_indexes"] = json.dumps(sub_indexes)

    config = _get_request_config()
    # Increase timeout for file uploads
    upload_timeout = config["timeout"] * 6 if files else config["timeout"]

    response = session.post(
        f"{session.base_url}/notebooks/{notebook_id}/knowledges",
        data=form_data,
        files=files if files else None,
        timeout=upload_timeout,
        **{k: v for k, v in config.items() if k != "timeout"}
    )
    try:
        response.raise_for_status()
    except requests.HTTPError as e:
        st.error(_extract_error_message(e))
        raise
    return response.json()


def stream_knowledge_status(
    notebook_id: str,
    source_id: str
) -> Generator[dict[str, Any], None, None]:
    """Stream status updates for a knowledge source via SSE.

    Args:
        notebook_id: UUID of the notebook
        source_id: UUID of the source to track

    Yields:
        Status event dicts:
        {
            "source_id": "uuid",
            "status": "pending|processing|completed|failed",
            "error": null | "error message",
            "updated_at": "ISO datetime"
        }

    The generator stops when status reaches "completed" or "failed".
    """
    session = get_api_session()
    url = f"{session.base_url}/notebooks/{notebook_id}/knowledges/status/{source_id}/stream"

    try:
        with session.get(
            url,
            headers={"Accept": "text/event-stream"},
            stream=True,
            timeout=300  # 5 minutes for processing
        ) as response:
            response.raise_for_status()

            for line in response.iter_lines():
                if not line:
                    continue

                line_str = line.decode('utf-8')

                # SSE format: "data: {json}"
                if line_str.startswith("data: "):
                    data_str = line_str[6:]  # Remove "data: " prefix

                    try:
                        event = json.loads(data_str)
                        status = event.get("status")

                        yield event

                        # Stop streaming on terminal states
                        if status in ("completed", "failed"):
                            return

                    except json.JSONDecodeError:
                        continue

    except requests.exceptions.RequestException as e:
        # Yield error event and stop
        yield {
            "source_id": source_id,
            "status": "failed",
            "error": f"Connection error: {e}",
            "updated_at": datetime.now().isoformat()
        }


def get_source_by_id(notebook_id: str, source_id: str) -> dict[str, Any] | None:
    """Fetch a single source by ID.

    Args:
        notebook_id: UUID of the notebook
        source_id: UUID of the source

    Returns:
        Source object with keys: id, notebook_id, title, uri, content_type,
        content, chunk_count, total_size, metadata, status, error,
        created_at, updated_at. Returns None if not found (404).
    """
    session = get_api_session()

    try:
        config = _get_request_config()
        response = session.get(
            f"{session.base_url}/notebooks/{notebook_id}/sources/{source_id}",
            **config
        )
        response.raise_for_status()
        return response.json()
    except requests.HTTPError as e:
        if e.response.status_code == 404:
            return None
        raise


def delete_source(notebook_id: str, source_id: str) -> bool:
    """Delete a source by ID.

    Args:
        notebook_id: UUID of the notebook
        source_id: UUID of the source to delete

    Returns:
        True on success (204 No Content)

    Raises:
        requests.HTTPError: If deletion fails (e.g., 500 error)
    """
    session = get_api_session()
    config = _get_request_config()
    response = session.delete(
        f"{session.base_url}/notebooks/{notebook_id}/sources/{source_id}",
        **config
    )
    try:
        response.raise_for_status()
    except requests.HTTPError as e:
        st.error(_extract_error_message(e))
        raise

    clear_sources_cache()
    return True


# ============================================================================
# Mindmap Artifacts API
# ============================================================================

def create_mindmap(
    notebook_id: str,
    source_ids: list[str],
    title: str | None = None
) -> dict[str, Any]:
    """Generate a mindmap from selected sources.

    Args:
        notebook_id: UUID of the notebook
        source_ids: List of source IDs to include in the mindmap (min 1)
        title: Optional title for the mindmap (defaults to "Mindmap")

    Returns:
        API response with artifact_id, status, and created_at:
        {
            "artifact_id": "uuid",
            "status": "pending",
            "created_at": "2024-03-29T11:30:00Z"
        }

    Raises:
        ValueError: If source_ids is empty
        requests.HTTPError: If API request fails
    """
    if not source_ids:
        raise ValueError("At least one source_id must be provided")

    session = get_api_session()
    payload = {
        "source_ids": source_ids,
        "title": title or "Mindmap"
    }

    config = _get_request_config()
    response = session.post(
        f"{session.base_url}/notebooks/{notebook_id}/mindmap",
        json=payload,
        **config
    )
    try:
        response.raise_for_status()
    except requests.HTTPError as e:
        st.error(_extract_error_message(e))
        raise

    # Clear artifacts cache to ensure new artifact appears
    list_artifacts.clear()
    return response.json()


@st.cache_data(ttl=int(_get_env("EINO_CACHE_TTL", "5")) * 60)
def list_artifacts(
    notebook_id: str,
    artifact_type: str | None = None,
    status: str | None = None,
    page: int = 1,
    limit: int = 10
) -> dict[str, Any]:
    """Fetch artifacts for a notebook from the API.

    Args:
        notebook_id: UUID of the notebook
        artifact_type: Optional filter by type (mindmap, podcast, slides)
        status: Optional filter by status (pending, processing, completed, failed)
        page: Page number for pagination (default: 1)
        limit: Number of items per page (default: 10, max: 100)

    Returns:
        API response dict with artifacts list and pagination metadata:
        {
            "artifacts": [...],
            "total": 25,
            "page": 1,
            "limit": 10,
            "total_pages": 3
        }
    """
    session = get_api_session()
    params = {"page": page, "limit": min(limit, 100)}

    if artifact_type:
        params["type"] = artifact_type
    if status:
        params["status"] = status

    config = _get_request_config()
    response = session.get(
        f"{session.base_url}/notebooks/{notebook_id}/artifacts",
        params=params,
        **config
    )
    response.raise_for_status()
    return response.json()


def clear_artifacts_cache():
    """Clear the artifacts cache."""
    list_artifacts.clear()


def get_artifact_by_id(notebook_id: str, artifact_id: str) -> dict[str, Any] | None:
    """Fetch a single artifact by ID.

    Args:
        notebook_id: UUID of the notebook
        artifact_id: UUID of the artifact

    Returns:
        Artifact object with keys: id, notebook_id, title, type, status,
        format, content, source_ids, metadata, error, created_at, updated_at.
        Returns None if not found (404).
    """
    session = get_api_session()

    try:
        config = _get_request_config()
        response = session.get(
            f"{session.base_url}/notebooks/{notebook_id}/artifacts/{artifact_id}",
            **config
        )
        response.raise_for_status()
        return response.json()
    except requests.HTTPError as e:
        if e.response.status_code == 404:
            return None
        raise
