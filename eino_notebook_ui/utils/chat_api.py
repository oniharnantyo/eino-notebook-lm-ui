"""Chat API client for /v1/responses endpoint."""

import json
import os
from typing import Generator

import requests
import streamlit as st


# Configuration
CHAT_BASE_URL = os.getenv("CHAT_BASE_URL", "http://localhost:8080")
CHAT_TIMEOUT = int(os.getenv("CHAT_TIMEOUT", "60"))


def _extract_error_message(error: requests.RequestException) -> str:
    """Extract error message from API response.

    Args:
        error: The RequestException from a failed request

    Returns:
        The error message from the response body, or a generic error message
    """
    try:
        if hasattr(error, 'response') and error.response is not None:
            error_data = error.response.json()
            # Try common error message fields
            return error_data.get("message") or error_data.get("error") or str(error)
        return str(error)
    except (json.JSONDecodeError, AttributeError):
        return str(error)


@st.cache_resource
def get_chat_session() -> requests.Session:
    """Get cached session for chat API.

    Using @st.cache_resource ensures the session is reused across all reruns
    without serialization overhead (sessions can't be pickled).
    """
    session = requests.Session()
    session.headers.update({"Content-Type": "application/json"})
    return session


def send_chat(
    input: str,
    notebook_id: str,
    source_ids: list[str] | None = None,
    previous_response_id: str | None = None,
    stream: bool = True
) -> dict | Generator:
    """Send chat request to API.

    Args:
        input: User's chat message
        notebook_id: UUID of the current notebook
        source_ids: List of source UUIDs for RAG context
        previous_response_id: ID of previous response for conversation continuity
        stream: Whether to stream the response (default: True)

    Returns:
        - For non-streaming: dict with response data
        - For streaming: Generator that yields text chunks (with .response_id attribute)
    """
    session = get_chat_session()

    payload = {
        "input": input,
        "notebook_id": notebook_id,
        "stream": stream
    }

    if source_ids:
        payload["source_ids"] = source_ids

    if previous_response_id:
        payload["previous_response_id"] = previous_response_id

    url = f"{CHAT_BASE_URL}/v1/responses"

    try:
        if stream:
            response = session.post(
                url,
                json=payload,
                stream=True,
                timeout=CHAT_TIMEOUT
            )
            response.raise_for_status()
            return parse_streaming_response(response)
        else:
            response = session.post(
                url,
                json=payload,
                stream=False,
                timeout=CHAT_TIMEOUT
            )
            response.raise_for_status()
            return response.json()

    except requests.exceptions.RequestException as e:
        error_msg = _extract_error_message(e)
        st.error(f"Chat API error: {error_msg}")
        if stream:
            # Return generator that yields error message
            def error_gen():
                yield f"Error: {error_msg}"
            error_gen.response_id = None
            return error_gen()
        return None


def parse_streaming_response(response: requests.Response) -> Generator[str, None, str | None]:
    """Parse SSE stream and yield text deltas.

    Args:
        response: requests.Response object with stream=True

    Yields:
        Text chunks as they arrive

    Returns:
        The final response_id when stream completes (also stored as .response_id attribute)
    """

    class StreamingGenerator:
        """Wrapper to store response_id and provide generator interface."""
        def __init__(self, response_obj):
            self.response_obj = response_obj
            self.response_id = None
            self.debug_lines = []

        def __iter__(self):
            return self._generate()

        def _generate(self):
            try:
                for line in self.response_obj.iter_lines():
                    if not line:
                        continue

                    line_str = line.decode('utf-8')

                    # Store first 5 non-empty lines for debugging
                    if len(self.debug_lines) < 5:
                        self.debug_lines.append(line_str)

                    # SSE format: "data: {json}"
                    if line_str.startswith("data: "):
                        data_str = line_str[6:]  # Remove "data: " prefix

                        try:
                            event = json.loads(data_str)
                            event_type = event.get("type")

                            # Handle all known event types silently
                            if event_type == "response.output_text.delta":
                                # Yield the text chunk for streaming display
                                delta = event.get("delta", "")
                                if delta:
                                    yield delta

                            elif event_type == "response.created":
                                # Response started - capture response_id if available
                                response_data = event.get("response", {})
                                self.response_id = response_data.get("id")

                            elif event_type == "response.completed":
                                # Response finished - capture response_id if not already set
                                if not self.response_id:
                                    response_data = event.get("response", {})
                                    self.response_id = response_data.get("id")

                            # Silently ignore other event types:
                            # - response.in_progress: Response generation started
                            # - response.output_item.added: New output item (e.g., text block)
                            # - response.content_part.added: New content part
                            # - response.output_text.done: Text streaming complete
                            # - response.content_part.done: Content part complete
                            # - response.output_item.done: Output item complete

                        except json.JSONDecodeError:
                            # Skip malformed JSON lines
                            continue

            except requests.exceptions.ChunkedEncodingError:
                # Connection closed prematurely
                yield "\n\n[Connection interrupted]"

            except requests.exceptions.RequestException as e:
                yield f"\n\n[Stream error: {e}]"

    gen = StreamingGenerator(response)
    return gen


def get_response_id(generator) -> str | None:
    """Extract the response_id from a completed streaming generator.

    Args:
        generator: A generator returned by parse_streaming_response

    Returns:
        The response_id if available, None otherwise
    """
    return getattr(generator, 'response_id', None)
