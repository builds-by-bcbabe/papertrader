"""Append-only daily decision journal in journal/<date>.md."""
from datetime import date, datetime
from pathlib import Path


def log(entry: str, folder: str = "journal") -> Path:
    path = Path(folder) / f"{date.today().isoformat()}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(f"# Trading journal: {date.today().isoformat()} (PAPER)\n\n")
    with path.open("a") as f:
        f.write(f"- {datetime.now().strftime('%H:%M')} {entry}\n")
    return path
