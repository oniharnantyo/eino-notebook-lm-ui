"""NotebookLM Clone - Main entry point."""

import subprocess
import sys

import streamlit as st


def main():
    """CLI entry point - launches Streamlit with this file."""
    # Get the path to this file
    file_path = __file__

    # Build streamlit command
    cmd = ["streamlit", "run", file_path]

    # Add any additional arguments passed to the CLI
    if len(sys.argv) > 1:
        cmd.extend(sys.argv[1:])

    # Run streamlit
    subprocess.run(cmd)


def app():
    """Run the Streamlit app - called by Streamlit when this file is executed."""
    # Configure page - MUST be first Streamlit command
    st.set_page_config(
        page_title="NotebookLM Clone",
        page_icon=":material/description:",
        layout="wide",
        initial_sidebar_state="expanded"
    )

    # Import Streamlit-dependent modules AFTER set_page_config
    # This is required because @st.fragment decorators execute at import time
    from eino_notebook_ui.app_pages import notebook_selection, notebook_workspace
    from eino_notebook_ui.utils.state import init_session_state

    # Initialize session state
    init_session_state()

    # Route based on query parameters
    # URL structure:
    # - / or ?page=home -> Notebook selection
    # - ?page=workspace&notebook_id={id} -> Notebook workspace
    query_params = st.query_params
    page = query_params.get("page", "home")
    notebook_id = query_params.get("notebook_id", None)

    if page == "workspace" and notebook_id:
        # Also sync to session state for compatibility
        st.session_state.current_notebook_id = notebook_id
        notebook_workspace.show()
    else:
        # Clear session state when on home
        st.session_state.current_notebook_id = None
        notebook_selection.show()


# This is executed when Streamlit runs this file
# Check if we're running inside Streamlit by looking for the runtime
def _is_running_in_streamlit() -> bool:
    """Check if this script is being run by Streamlit."""
    try:
        from streamlit.runtime.scriptrunner import get_script_run_ctx
        return get_script_run_ctx() is not None
    except Exception:
        return False


if __name__ == "__main__":
    if _is_running_in_streamlit():
        # When run via streamlit run, execute the app
        app()
    else:
        # When run directly (python script.py), use the CLI entry point
        main()
