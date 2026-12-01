"""Install the Rosetta workflow in an existing Git repository."""

from importlib.resources import files
from pathlib import Path

from .verify import git


def initialize(directory: Path) -> tuple[Path, dict[str, str]]:
    root = Path(git(directory.resolve(), "rev-parse", "--show-toplevel"))
    templates = files("agent_rosetta").joinpath("templates")
    settings = root / ".rosetta"
    agents = root / "AGENTS.md"
    if settings.is_symlink() or agents.is_symlink():
        raise ValueError("AGENTS.md and .rosetta must be local to the target repository.")
    if agents.exists() and not agents.is_file():
        raise ValueError("AGENTS.md exists and is not a file.")
    if settings.exists() and not settings.is_dir():
        raise ValueError(".rosetta exists and is not a directory.")

    settings.mkdir(exist_ok=True)
    statuses = {}
    for name in ("task-template.md", "verify.json"):
        target = settings / name
        try:
            with target.open("xb") as output:
                output.write(templates.joinpath(name).read_bytes())
        except FileExistsError:
            statuses[f".rosetta/{name}"] = "kept"
        else:
            statuses[f".rosetta/{name}"] = "created"

    managed = templates.joinpath("agents.md").read_bytes()
    try:
        with agents.open("xb") as output:
            output.write(b"# AGENTS.md\n\n" + managed)
    except FileExistsError:
        existing = agents.read_bytes()
        if b"<!-- rosetta:begin -->" in existing.splitlines():
            statuses["AGENTS.md"] = "kept"
        else:
            newline = b"\r\n" if b"\r\n" in existing else b"\n"
            separator = newline if existing.endswith(newline) else newline * 2
            with agents.open("ab") as output:
                output.write((separator if existing else b"") + managed.replace(b"\n", newline))
            statuses["AGENTS.md"] = "updated"
    else:
        statuses["AGENTS.md"] = "created"
    return root, statuses
