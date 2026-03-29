"""Notebook workspace - chat interface with source sidebar."""

import streamlit as st
from eino_notebook_ui.utils.state import (
    get_current_notebook_id,
    get_chat_response_id,
    set_chat_response_id,
    get_selected_sources,
    set_selected_sources,
    is_add_source_dialog_visible,
    show_add_source_dialog,
    navigate_to_home,
    show_view_source_dialog,
    hide_view_source_dialog,
    get_view_source_id,
    show_delete_source_confirmation,
    get_delete_source_id,
    clear_delete_source_confirmation,
)
from eino_notebook_ui.utils.data import get_notebook_by_id, add_source_to_notebook, delete_notebook, get_source_by_id, delete_source, get_source_icon_for_display, load_conversations
from eino_notebook_ui.utils.chat_api import send_chat, get_response_id


# CSS and JS for resizable sidebar
_RESIZABLE_SIDEBAR = """
<style>
    section[data-testid="stSidebar"] {
        min-width: 280px !important;
        max-width: 600px !important;
    }
    section[data-testid="stSidebar"] > div {
        width: 100% !important;
    }
    /* Resize handle */
    .sidebar-resize-handle {
        position: absolute;
        right: 0;
        top: 0;
        bottom: 0;
        width: 6px;
        cursor: col-resize;
        background: transparent;
        z-index: 1000;
        transition: background 0.2s;
    }
    .sidebar-resize-handle:hover,
    .sidebar-resize-handle.dragging {
        background: rgba(128, 128, 128, 0.3);
    }
    /* Main content adjustment */
    section.main > div {
        padding-left: 1rem !important;
    }
</style>
<script>
(function() {
    // Only initialize once
    if (window.sidebarResizeInitialized) return;
    window.sidebarResizeInitialized = true;

    function initResizeHandle() {
        const sidebar = document.querySelector('section[data-testid="stSidebar"]');
        if (!sidebar) return;

        // Remove existing handle if any
        const existingHandle = sidebar.querySelector('.sidebar-resize-handle');
        if (existingHandle) existingHandle.remove();

        // Create resize handle
        const handle = document.createElement('div');
        handle.className = 'sidebar-resize-handle';
        sidebar.style.position = 'relative';
        sidebar.appendChild(handle);

        // Load saved width
        const savedWidth = localStorage.getItem('streamlitSidebarWidth');
        if (savedWidth) {
            sidebar.style.width = savedWidth + 'px';
        } else {
            sidebar.style.width = '350px';
        }

        let isDragging = false;
        let startX = 0;
        let startWidth = 0;

        handle.addEventListener('mousedown', (e) => {
            isDragging = true;
            startX = e.clientX;
            startWidth = sidebar.offsetWidth;
            handle.classList.add('dragging');
            document.body.style.cursor = 'col-resize';
            document.body.style.userSelect = 'none';
            e.preventDefault();
        });

        document.addEventListener('mousemove', (e) => {
            if (!isDragging) return;
            const deltaX = e.clientX - startX;
            const newWidth = Math.max(280, Math.min(600, startWidth + deltaX));
            sidebar.style.width = newWidth + 'px';
            localStorage.setItem('streamlitSidebarWidth', newWidth);
        });

        document.addEventListener('mouseup', () => {
            if (isDragging) {
                isDragging = false;
                handle.classList.remove('dragging');
                document.body.style.cursor = '';
                document.body.style.userSelect = '';
            }
        });
    }

    // Initialize on load and after Streamlit reruns
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initResizeHandle);
    } else {
        initResizeHandle();
    }

    // Re-initialize after Streamlit reruns (with delay to allow DOM update)
    setTimeout(initResizeHandle, 100);
    setTimeout(initResizeHandle, 500);
})();
</script>
"""


def show():
    """Display the notebook workspace with sidebar and chat interface."""
    notebook_id = get_current_notebook_id()

    # Guard against missing notebook_id
    if not notebook_id:
        st.error("No notebook selected")
        navigate_to_home()
        return

    # Apply resizable sidebar CSS and JS
    st.markdown(_RESIZABLE_SIDEBAR, unsafe_allow_html=True)

    # Show loading state while fetching notebook and sources
    with st.spinner("Loading notebook..."):
        notebook = get_notebook_by_id(notebook_id, include_sources=True)

    if not notebook:
        st.error("Notebook not found")
        navigate_to_home()
        return

    # Initialize selected sources if not already set (default: all usable sources selected)
    # Exclude disabled sources (pending, processing, failed) from initial selection
    sources = notebook.get("sources", [])
    if notebook_id not in st.session_state.get("selected_sources", {}):
        usable_source_ids = {
            s["id"] for s in sources
            if s.get("status", "unknown") not in ("pending", "processing", "failed")
        }
        set_selected_sources(notebook_id, usable_source_ids)

    # Configure page
    st.title(f":material/description: {notebook['name']}")

    # Show notebook metadata
    if notebook.get("description"):
        st.caption(notebook["description"])

    # Show tags if present
    tags = notebook.get("tags", [])
    if tags:
        tag_badges = " ".join([f'`{tag}`' for tag in tags[:5]])
        st.markdown(f":material/label: {tag_badges}")

    st.divider()

    # Sidebar with sources and settings
    with st.sidebar:
        if st.button(":material/arrow_back: Back to Notebooks", use_container_width=True):
            navigate_to_home()

        st.divider()

        # Sources section
        source_count = notebook.get('source_count', 0)
        col_sources_title, col_sources_refresh = st.columns([9.5, 1.5], vertical_alignment="center", width="stretch")
        with col_sources_title:
            st.subheader(f":material/attach_file: Sources ({source_count})")
        with col_sources_refresh:
            if st.button(":material/refresh:", key="refresh_sources", help="Refresh source list"):
                from eino_notebook_ui.utils.api import clear_sources_cache
                clear_sources_cache()
                st.rerun()

        sources = notebook.get("sources", [])
        selected_source_ids = get_selected_sources(notebook_id)

        if sources:
            for source in sources:
                source_id = source["id"]
                source_status = source.get("status", "unknown")
                source_error = source.get("error", "")
                is_selected = source_id in selected_source_ids

                # Determine if source should be disabled (pending, processing, or failed sources can't be used)
                is_disabled = source_status in ("pending", "processing", "failed")

                with st.container():
                    # Status icon, checkbox, title, and delete button on same line
                    col_status, col_check, col_title, col_delete = st.columns([1.5, 0.5, 7.5, 1.5], vertical_alignment="center")

                    with col_status:
                        # Status icon with tooltip - using button for reliable tooltip display
                        status_help = {
                            "pending": "Waiting to process",
                            "processing": "Processing...",
                            "failed": f"Failed: {source_error}" if source_error else "Failed to process",
                            "completed": "Ready"
                        }.get(source_status, "Unknown")

                        status_icon = {
                            "pending": "⏳",
                            "processing": "🔄",
                            "failed": "❌",
                            "completed": "✅"
                        }.get(source_status, "❓")

                        # Use a small button with emoji to get reliable tooltip
                        st.button(
                            status_icon,
                            key=f"status_{source_id}",
                            help=status_help,
                        )

                    with col_check:
                        checkbox_key = f"source_select_{source_id}"
                        # Disable checkbox for pending, processing, or failed sources
                        new_selected = st.checkbox(
                            "Include in chat",
                            value=is_selected and not is_disabled,
                            key=checkbox_key,
                            label_visibility="collapsed",
                            disabled=is_disabled
                        )

                    with col_title:
                        icon = get_source_icon_for_display(source)

                        # Source title without status icons (status is shown in separate column)
                        title_text = f":material/{icon}: {source['name']}"

                        # Make title clickable using button with link appearance
                        # Disable view button for pending, processing, or failed sources
                        view_disabled = is_disabled
                        view_help = None
                        if source_status == "pending":
                            view_help = "Source unavailable - waiting to process"
                        elif source_status == "processing":
                            view_help = "Source unavailable - processing"
                        elif source_status == "failed":
                            view_help = f"Source unavailable - {source_error or 'failed to process'}"
                        else:
                            view_help = "Click to view source content"

                        if st.button(
                            title_text,
                            key=f"view_btn_{source_id}",
                            help=view_help,
                            use_container_width=True,
                            disabled=view_disabled
                        ):
                            if not view_disabled:
                                show_view_source_dialog(source_id)
                                st.rerun()

                    with col_delete:
                        if st.button(":material/delete:", key=f"del_btn_{source_id}", help="Delete source"):
                            show_delete_source_confirmation(source_id)
                            st.rerun()

                    # Update selection state if changed (only for non-disabled sources)
                    if not is_disabled and new_selected != is_selected:
                        from eino_notebook_ui.utils.state import toggle_source_selection
                        toggle_source_selection(notebook_id, source_id, new_selected)
                        selected_source_ids = get_selected_sources(notebook_id)  # Refresh

            # Show selection summary
            selected_count = len(selected_source_ids)
            if selected_count == 0:
                st.warning(":material/warning: No sources selected for chat")
            elif selected_count < len(sources):
                st.caption(f":material/checklist: {selected_count} of {len(sources)} sources selected")
        else:
            st.info(":material/folder_open: No sources added yet.\n\nUpload documents to start chatting!")

        if st.button(":material/upload: Add Source", use_container_width=True):
            st.session_state.show_add_source = True

        st.divider()

        # Notebook settings
        st.subheader(":material/settings: Notebook Settings")

        new_name = st.text_input("Rename notebook", value=notebook["name"] or "", label_visibility="collapsed")
        if st.button(":material/edit: Rename", use_container_width=True):
            from eino_notebook_ui.utils.data import rename_notebook
            # Only rename if name is not empty
            if new_name and new_name != notebook["name"]:
                if rename_notebook(notebook_id, new_name):
                    st.success("Notebook renamed!")
                    st.rerun()

        if st.button(":material/delete: Delete Notebook", type="secondary", use_container_width=True):
            if st.session_state.get("confirm_delete", False):
                if delete_notebook(notebook_id):
                    st.success("Notebook deleted!")
                    st.session_state.confirm_delete = False
                    navigate_to_home()
            else:
                st.session_state.confirm_delete = True
                st.warning("Click again to confirm deletion")

    # Show Add Source dialog if triggered
    if is_add_source_dialog_visible():
        _show_add_source_dialog(notebook_id)
        # If dialog just closed (flag is now False), rerun to refresh the page
        if not st.session_state.get("show_add_source", False):
            st.rerun()

    # Show View Source dialog if triggered
    view_source_id = get_view_source_id()
    if view_source_id:
        _show_view_source_dialog(notebook_id)

    # Show Delete Confirmation dialog if triggered
    delete_source_id = get_delete_source_id()
    if delete_source_id:
        _show_delete_confirmation_dialog(notebook_id)

    # Load conversation history if not already loaded
    if "conversations_loaded" not in st.session_state:
        st.session_state.conversations_loaded = {}

    if notebook_id not in st.session_state.conversations_loaded:
        # Fetch conversations from API
        conversations_data = load_conversations(notebook_id, limit=100)
        conversations = conversations_data.get("conversations", [])

        if conversations:
            # Get the most recent conversation (first in list)
            latest_conv = conversations[0]
            latest_response_id = latest_conv.get("response_id")

            # Set the response_id for conversation continuity
            if latest_response_id:
                set_chat_response_id(notebook_id, latest_response_id)

            # Build chat history from all conversations (in chronological order)
            all_messages = []
            for conv in reversed(conversations):  # Reverse to get oldest first
                all_messages.extend(conv.get("messages", []))

            # Initialize chat history with loaded messages
            if "chat_history" not in st.session_state:
                st.session_state.chat_history = {}
            st.session_state.chat_history[notebook_id] = all_messages

        # Mark as loaded
        st.session_state.conversations_loaded[notebook_id] = True

    # Main chat interface
    _show_chat_interface(notebook_id, sources, notebook)


@st.dialog("Add Source to Notebook", width="large")
def _show_add_source_dialog(notebook_id: str) -> None:
    """Show the Add Source dialog with upload options."""
    # Early return if dialog should not be shown
    if not st.session_state.get("show_add_source", False):
        return

    st.write("Choose how you want to add content to your notebook:")

    # Tab selection for different input methods
    tab1, tab2, tab3 = st.tabs([":material/upload_file: Upload File", ":material/link: From URL", ":material/edit: Paste Text"])

    with tab1:
        # File upload
        uploaded_file = st.file_uploader(
            "Choose a file",
            type=["pdf", "txt", "md", "doc", "docx", "csv", "json"],
            help="Supported formats: PDF, TXT, MD, DOC, DOCX, CSV, JSON"
        )

        title_file = st.text_input("Title (optional)", help="Leave blank to use filename")

        col_file_cancel, col_file_submit = st.columns(2)

        with col_file_cancel:
            if st.button("Cancel", use_container_width=True, key="cancel_file"):
                show_add_source_dialog(False)
                st.rerun()

        with col_file_submit:
            submit_file = st.button("Add File", type="primary", use_container_width=True, disabled=not uploaded_file)

            if submit_file and uploaded_file:
                # Prepare file data
                filename = uploaded_file.name
                file_bytes = uploaded_file.getvalue()
                content_type = uploaded_file.type or "application/octet-stream"

                # Submit the source
                result = add_source_to_notebook(
                    notebook_id=notebook_id,
                    file_data=(filename, file_bytes, content_type),
                    title=title_file or None
                )

                if result:
                    # Clear sources cache to ensure new source appears
                    from eino_notebook_ui.utils.api import clear_sources_cache
                    clear_sources_cache()

                    # Close dialog by setting flag and rerunning
                    show_add_source_dialog(False)
                    st.toast(f"Source added successfully!", icon=":material/check_circle:")
                    st.rerun()

    with tab2:
        # URL input
        url_input = st.text_input("Enter URL", placeholder="https://example.com/article")
        title_url = st.text_input("Title (optional)", help="Leave blank to auto-generate from URL")

        col_url_cancel, col_url_submit = st.columns(2)

        with col_url_cancel:
            if st.button("Cancel", use_container_width=True, key="cancel_url"):
                show_add_source_dialog(False)
                st.rerun()

        with col_url_submit:
            submit_url = st.button("Add URL", type="primary", use_container_width=True, disabled=not url_input)

            if submit_url and url_input:
                result = add_source_to_notebook(
                    notebook_id=notebook_id,
                    url=url_input,
                    title=title_url or None,
                    source_type="website"
                )

                if result:
                    # Clear sources cache to ensure new source appears
                    from eino_notebook_ui.utils.api import clear_sources_cache
                    clear_sources_cache()

                    # Close dialog by setting flag and rerunning
                    show_add_source_dialog(False)
                    st.toast(f"Source added successfully!", icon=":material/check_circle:")
                    st.rerun()

    with tab3:
        # Text content input
        content_text = st.text_area(
            "Paste your content",
            height=200,
            placeholder="Paste text or markdown content here...",
            help="Supports plain text and markdown formatting"
        )
        title_text = st.text_input("Title (optional)", help="Leave blank to use first line as title")

        col_text_cancel, col_text_submit = st.columns(2)

        with col_text_cancel:
            if st.button("Cancel", use_container_width=True, key="cancel_text"):
                show_add_source_dialog(False)
                st.rerun()

        with col_text_submit:
            submit_text = st.button("Add Content", type="primary", use_container_width=True, disabled=not content_text)

            if submit_text and content_text:
                result = add_source_to_notebook(
                    notebook_id=notebook_id,
                    content=content_text,
                    title=title_text or None,
                    source_type="text"
                )

                if result:
                    # Clear sources cache to ensure new source appears
                    from eino_notebook_ui.utils.api import clear_sources_cache
                    clear_sources_cache()

                    # Close dialog by setting flag and rerunning
                    show_add_source_dialog(False)
                    st.toast(f"Source added successfully!", icon=":material/check_circle:")
                    st.rerun()


@st.dialog("View Source", width="large")
def _show_view_source_dialog(notebook_id: str) -> None:
    """Show the View Source dialog with content display.

    Args:
        notebook_id: UUID of the notebook
    """
    view_source_id = get_view_source_id()

    # Only show dialog if we have a source to view
    if not view_source_id:
        return

    # Fetch source details
    source = get_source_by_id(notebook_id, view_source_id)

    if not source:
        st.error("Source not found")
        hide_view_source_dialog()
        return

    # Title header
    st.markdown(f"### {source['name']}")

    st.divider()

    # Source content
    content = source.get("content", "")

    if content:
        with st.container(height=500):
            st.markdown(content)
    else:
        st.info(":material/info: No content available for this source.")

    st.divider()

    # Close button
    if st.button("Close", use_container_width=True, key="close_view"):
        hide_view_source_dialog()
        st.rerun()


@st.dialog("Delete Source")
def _show_delete_confirmation_dialog(notebook_id: str) -> None:
    """Show delete confirmation dialog."""
    delete_source_id = get_delete_source_id()

    if not delete_source_id:
        return

    source = get_source_by_id(notebook_id, delete_source_id)

    if not source:
        st.error("Source not found")
        clear_delete_source_confirmation()
        return

    st.warning(f":material/warning: Are you sure you want to delete **{source['name']}**?")
    st.caption("This action cannot be undone.")

    col_cancel, col_confirm = st.columns(2)

    with col_cancel:
        if st.button("Cancel", use_container_width=True, key="cancel_delete"):
            clear_delete_source_confirmation()
            st.rerun()

    with col_confirm:
        if st.button("Delete", type="primary", use_container_width=True, key="confirm_delete"):
            if delete_source(notebook_id, delete_source_id):
                st.success("Source deleted successfully!")
                clear_delete_source_confirmation()
                st.rerun()
            else:
                st.error("Failed to delete source")
                clear_delete_source_confirmation()
                st.rerun()


def _show_chat_interface(notebook_id: str, sources: list, notebook: dict):
    """Display the chat interface."""
    # Initialize chat history for this notebook
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = {}
    if notebook_id not in st.session_state.chat_history:
        st.session_state.chat_history[notebook_id] = []

    # Get selected sources count
    selected_source_ids = get_selected_sources(notebook_id)
    selected_count = len(selected_source_ids)

    # Show welcome message if no chat history
    if not st.session_state.chat_history[notebook_id]:
        if sources and selected_count > 0:
            st.info(f":material/psychology: I have access to **{selected_count} selected source{'s' if selected_count > 1 else ''}**. Ask me anything about them!")
        elif sources and selected_count == 0:
            st.warning(":material/psychology: No sources selected. Select at least one source in the sidebar to start chatting!")
        else:
            st.warning(":material/psychology: No sources in this notebook yet. Add some documents to start chatting!")

    # Display existing messages
    for msg in st.session_state.chat_history[notebook_id]:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])
            if msg.get("sources"):
                with st.expander(":material/attach_file: Sources"):
                    for source in msg["sources"]:
                        st.caption(f"• {source}")

    # Handle new input - disabled if no sources or no sources selected
    has_sources = sources and selected_count > 0
    chat_input_placeholder = "Ask about your selected sources..." if has_sources else "Select sources to start chatting..."
    if prompt := st.chat_input(chat_input_placeholder, disabled=not has_sources):
        # Add user message
        st.session_state.chat_history[notebook_id].append({
            "role": "user",
            "content": prompt
        })
        with st.chat_message("user"):
            st.write(prompt)

        # Get only selected source IDs for RAG (exclude disabled sources as safeguard)
        selected_source_ids = get_selected_sources(notebook_id)
        source_ids = [
            s["id"] for s in sources
            if s["id"] in selected_source_ids
            and s.get("status", "unknown") not in ("pending", "processing", "failed")
        ] if sources else []

        # Get previous response ID for conversation continuity
        previous_id = get_chat_response_id(notebook_id)

        # Generate AI response using real API
        with st.chat_message("assistant"):
            # Create placeholder for loading state and response
            response_placeholder = st.empty()

            # Show initial loading state
            response_placeholder.info(":material/smart_toy: Thinking...")

            # Start the stream
            response_gen = send_chat(
                input=prompt,
                notebook_id=notebook_id,
                source_ids=source_ids,
                previous_response_id=previous_id,
                stream=True
            )

            # Stream the response token by token
            full_response = ""
            first_chunk = True

            for chunk in response_gen:
                if chunk:
                    # Clear loading state on first chunk
                    if first_chunk:
                        response_placeholder.empty()
                        first_chunk = False

                    full_response += chunk
                    # Render each chunk immediately as it arrives
                    response_placeholder.markdown(full_response)

            # Extract response_id from the completed generator
            response_id = get_response_id(response_gen)

        # Update response ID for next turn (conversation continuity)
        if response_id:
            set_chat_response_id(notebook_id, response_id)

        # Add assistant message
        st.session_state.chat_history[notebook_id].append({
            "role": "assistant",
            "content": full_response,
            "sources": []  # Sources would be included in the response if available
        })
