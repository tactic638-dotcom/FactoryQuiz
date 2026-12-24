import os
from pathlib import Path

from huey import SqliteHuey

default_path = Path(__file__).resolve().parents[2] / "data" / "huey.sqlite3"
path = Path(os.getenv("CONTENT_QUEUE_PATH", str(default_path)))
path.parent.mkdir(parents=True, exist_ok=True)
huey = SqliteHuey("content-processor", filename=str(path), results=False)
