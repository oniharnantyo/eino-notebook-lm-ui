"""Mock AI responses for placeholder functionality."""

from typing import Dict, List


def mock_ai_response(prompt: str, sources: List[Dict]) -> Dict:
    """Generate a mock AI response based on the prompt and available sources.

    Args:
        prompt: The user's question/prompt
        sources: List of available source documents

    Returns:
        Dict with 'response' (str) and optionally 'sources' (List[str])
    """
    prompt_lower = prompt.lower()

    # Template responses based on common questions
    responses = {
        "what is": (
            "Based on your sources, this appears to be a key concept. "
            "The documents explain this as a fundamental principle that underpins "
            "much of the work in this area. Would you like me to elaborate on "
            "specific aspects?"
        ),
        "how": (
            "According to your sources, this process involves several steps:\n"
            "1. Initial setup and preparation\n"
            "2. Core processing and analysis\n"
            "3. Output generation and validation\n\n"
            "Each step builds on the previous one to achieve the final result."
        ),
        "explain": (
            "Your sources provide comprehensive coverage of this topic. The key "
            "points include understanding the foundational concepts, applying "
            "appropriate techniques, and validating outcomes against expected results."
        ),
        "summarize": (
            "Here's a summary based on your sources:\n\n"
            "The main themes revolve around effective approaches and best practices. "
            "The documents emphasize practical applications and theoretical foundations, "
            "providing a complete picture of the subject matter."
        ),
    }

    # Try to match a template
    response = None
    for key, template_response in responses.items():
        if key in prompt_lower:
            response = template_response
            break

    # Default response
    if response is None:
        response = (
            "I've analyzed your question in the context of your sources. "
            "The documents provide relevant information that addresses your inquiry. "
            "Is there a specific aspect you'd like me to explore in more detail?"
        )

    # Include sources if available
    cited_sources = []
    if sources:
        cited_sources = [src["name"] for src in sources[:2]]  # Cite up to 2 sources

    return {
        "response": response,
        "sources": cited_sources if cited_sources else None
    }
