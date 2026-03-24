"""Notebook selection screen - displays notebooks as cards."""

import streamlit as st
from utils.state import get_current_notebook_id, set_current_notebook
from utils.data import load_notebooks, create_notebook as create_notebook_api
from utils.api import clear_notebooks_cache


@st.fragment
def create_new_notebook_card():
    """Display a card for quickly creating a new notebook.

    Creates a notebook named "New Notebook" without any sources
    and immediately redirects to it.
    """
    with st.container(border=True):
        # Empty space to match notebook card height
        st.write("")  # Spacing for visual alignment

        # Centered icon and label
        st.markdown(
            "<div style='text-align: center; padding: 20px 0;'>"
            "<span style='font-size: 48px;'>➕</span>"
            "</div>",
            unsafe_allow_html=True
        )
        st.markdown(
            "<div style='text-align: center;'>"
            "<strong>New Notebook</strong>"
            "</div>",
            unsafe_allow_html=True
        )
        st.write("")  # Spacing

        # Create button
        if st.button(
            ":material/add: Create",
            key="quick_create_notebook",
            use_container_width=True,
            type="primary"
        ):
            result = create_notebook_api(
                title="New Notebook",
                description="",
                tags=None
            )

            if result:
                # Clear cache to refresh notebook list
                clear_notebooks_cache()
                # Set the current notebook and navigate to workspace
                set_current_notebook(result["id"])
                st.rerun()
            else:
                st.error(":material/error: Failed to create notebook. Please try again.")


@st.fragment
def notebook_card(notebook: dict):
    """Display a single notebook card.

    Args:
        notebook: Notebook object with id, name, description, tags, etc.
    """
    with st.container(border=True):
        # Title and status
        title_col, status_col = st.columns([4, 1])
        with title_col:
            st.subheader(notebook.get("title", notebook.get("name", "Untitled")))
        with status_col:
            status = notebook.get("status", "active")
            if status == "active":
                st.markdown('<span style="color:green">●</span> Active', unsafe_allow_html=True)
            else:
                st.markdown(f'<span style="color:gray">●</span> {status}', unsafe_allow_html=True)

        # Description
        if notebook.get("description"):
            st.caption(notebook["description"])

        # Tags
        tags = notebook.get("tags", [])
        if tags:
            tag_badges = " ".join([f'`{tag}`' for tag in tags[:5]])  # Show max 5 tags
            st.markdown(f":material/label: {tag_badges}")

        # Metadata
        st.caption(
            f":material/schedule: {notebook.get('last_updated', 'Unknown')}"
        )

        # Source count
        source_count = notebook.get("source_count", 0)
        if source_count > 0:
            st.caption(f":material/attach_file: {source_count} source{'s' if source_count > 1 else ''}")

        # Open button
        if st.button(
            ":material/open_in_new: Open Notebook",
            key=f"open_{notebook['id']}",
            use_container_width=True,
            type="primary"
        ):
            # Set the current notebook and navigate to workspace
            set_current_notebook(notebook["id"])
            st.rerun()


def show():
    """Display the notebook selection screen."""
    st.title(":material/description: Your Notebooks")
    st.caption("Choose a notebook to work with or create a new one")

    # Search and filter controls
    with st.container(border=False):
        search_col, filter_col, refresh_col = st.columns([3, 2, 1])

        with search_col:
            query = st.text_input(
                ":material/search:",
                placeholder="Search notebooks...",
                label_visibility="collapsed",
                key="notebook_search"
            )

        with filter_col:
            status_filter = st.selectbox(
                "Status",
                options=["active", "all", "archived"],
                format_func=lambda x: {"active": "Active", "all": "All", "archived": "Archived"}.get(x, x),
                label_visibility="collapsed"
            )

        with refresh_col:
            if st.button(":material/refresh: Refresh", use_container_width=True):
                clear_notebooks_cache()
                st.rerun()

    # Load notebooks with current filters
    status = status_filter if status_filter != "all" else None
    notebooks = load_notebooks(page=1, limit=50, query=query, status=status)

    if not notebooks:
        if query or status != "active":
            st.info(":material/search_off: No notebooks match your search. Try different filters.")
        else:
            # Show create card even when no notebooks exist
            st.info(":material/folder_open: No notebooks yet. Create your first notebook!")
            create_new_notebook_card()
    else:
        # Display notebooks in a grid (3 columns)
        # Insert the create card at the first position
        cols = st.columns(3)

        # First card: Create New Notebook
        with cols[0]:
            create_new_notebook_card()

        # Remaining cards: Existing notebooks (start from column 1)
        for i, notebook in enumerate(notebooks):
            col = cols[(i + 1) % 3]  # Start from column 1
            with col:
                notebook_card(notebook)

