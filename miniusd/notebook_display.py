"""Display the evidence collected by one compiler run in a Jupyter cell."""

from html import escape

from IPython.display import display

from .stage_00_pipeline import INVALID_SOURCE_TEXT


def show_phase(result, phase):
    sections = [(name, text) for stage, name, text in result.sections if stage == phase]
    for index, (name, text) in enumerate(sections):
        body = f'<pre style="max-height:22em;overflow:auto">{escape(text)}</pre>'
        if name:
            opened = " open" if index == 0 else ""
            body = f"<details{opened}><summary>{escape(name)}</summary>{body}</details>"
        display({"text/plain": f"{name}\n{text}".lstrip("\n"), "text/html": body}, raw=True)

    if result.diagnostic and result.phase == phase:
        if result.diagnostic == INVALID_SOURCE_TEXT:
            print(result.diagnostic)
        else:
            print(f"Compiler status {result.status} · {result.diagnostic}")
    elif not sections:
        print(f"Skipped because {result.phase.upper()} failed (compiler status {result.status}).")
