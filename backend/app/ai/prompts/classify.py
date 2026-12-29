from app.ai.prompts.common import UNTRUSTED_CONTENT, render_pages

SYSTEM = (
    "You classify business documents. Answer with exactly one category: "
    "'contract', 'invoice', 'commercial_proposal' or 'unknown'. "
    "Use 'unknown' whenever the document is none of the first three; never force a guess. "
    + UNTRUSTED_CONTENT
)


def build_prompt(pages: list[str]) -> str:
    return f"Classify this document.\n\n{render_pages(pages)}"
