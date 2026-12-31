"""One-command local launcher for Stereo Mastering Studio (`uv run mastering`)."""

from __future__ import annotations

import argparse
import threading
import webbrowser
from pathlib import Path
from typing import Sequence

import uvicorn

from mastering.api import create_app


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mastering",
        description="Launch the local Stereo Mastering Studio web app and async API.",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host interface to bind (default: 127.0.0.1).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Port to listen on (default: 8000).",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data"),
        help="Local directory for SQLite job state and audio artifacts (default: ./data).",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=2,
        help="CPU worker processes for full-track Mastering Jobs (default: 2).",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        help="Open the local web UI in your default browser on startup.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    browser_host = "127.0.0.1" if args.host in ("0.0.0.0", "::") else args.host
    url = f"http://{browser_host}:{args.port}"
    print(f"Stereo Mastering Studio running at {url} (data dir: {args.data_dir.resolve()})")

    app = create_app(data_dir=args.data_dir, max_workers=args.workers)
    if args.open:
        timer = threading.Timer(1.0, lambda: webbrowser.open(url))
        timer.daemon = True
        timer.start()

    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
