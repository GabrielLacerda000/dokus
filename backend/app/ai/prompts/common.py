def render_pages(pages: list[str]) -> str:
    """Document text with 1-based page markers, so the model can cite pages."""
    return "\n\n".join(f"--- Page {number} ---\n{text}" for number, text in enumerate(pages, 1))
