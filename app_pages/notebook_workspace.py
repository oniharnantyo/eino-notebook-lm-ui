"""Notebook workspace - chat interface with source sidebar."""

import streamlit as st
from utils.state import get_current_notebook_id, get_chat_response_id, set_chat_response_id, get_selected_sources, set_selected_sources
from utils.data import get_notebook_by_id, add_source_to_notebook, delete_notebook, get_source_icon_for_display, load_conversations
from utils.chat_api import send_chat, get_response_id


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

    # Apply resizable sidebar CSS and JS
    st.markdown(_RESIZABLE_SIDEBAR, unsafe_allow_html=True)

    # Show loading state while fetching notebook and sources
    with st.spinner("Loading notebook..."):
        notebook = get_notebook_by_id(notebook_id, include_sources=True)

    if not notebook:
        st.error("Notebook not found")
        st.session_state.current_notebook_id = None
        st.rerun()
        return

    # Initialize selected sources if not already set (default: all sources selected)
    sources = notebook.get("sources", [])
    if notebook_id not in st.session_state.get("selected_sources", {}):
        all_source_ids = {s["id"] for s in sources}
        set_selected_sources(notebook_id, all_source_ids)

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
            st.session_state.current_notebook_id = None
            st.rerun()

        st.divider()

        # Sources section
        source_count = notebook.get('source_count', 0)
        st.subheader(f":material/attach_file: Sources ({source_count})")

        sources = notebook.get("sources", [])
        selected_source_ids = get_selected_sources(notebook_id)

        if sources:
            for source in sources:
                source_id = source["id"]
                is_selected = source_id in selected_source_ids

                with st.container(border=True):
                    # Checkbox and title on same line
                    col_check, col_title = st.columns([0.5, 9.5], vertical_alignment="center")

                    with col_check:
                        checkbox_key = f"source_select_{source_id}"
                        new_selected = st.checkbox(
                            "Include in chat",
                            value=is_selected,
                            key=checkbox_key,
                            label_visibility="collapsed"
                        )

                    with col_title:
                        icon = get_source_icon_for_display(source)
                        st.markdown(f":material/{icon}: **{source['name']}**")

                    # Update selection state if changed
                    if new_selected != is_selected:
                        from utils.state import toggle_source_selection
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

        new_name = st.text_input("Rename notebook", value=notebook["name"], label_visibility="collapsed")
        if st.button(":material/edit: Rename", use_container_width=True):
            from utils.data import rename_notebook
            if rename_notebook(notebook_id, new_name):
                st.success("Notebook renamed!")
                st.rerun()

        if st.button(":material/delete: Delete Notebook", type="secondary", use_container_width=True):
            if st.session_state.get("confirm_delete", False):
                if delete_notebook(notebook_id):
                    st.success("Notebook deleted!")
                    st.session_state.current_notebook_id = None
                    st.rerun()
            else:
                st.session_state.confirm_delete = True
                st.warning("Click again to confirm deletion")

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

        # Get only selected source IDs for RAG
        selected_source_ids = get_selected_sources(notebook_id)
        source_ids = [s["id"] for s in sources if s["id"] in selected_source_ids] if sources else []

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
