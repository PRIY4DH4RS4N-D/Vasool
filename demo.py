"""Isolated public demonstration. Local account storage is never mounted."""

from tempfile import TemporaryDirectory
from pathlib import Path

from flask import abort, request
from waitress import serve

from app import create_app


def create_demo(directory, hosted=False):
    app = create_app(
        {
            "DATABASE": str(Path(directory) / "sample.sqlite"),
            "SESSION_COOKIE_SECURE": True,
            "PUBLIC_DEMO": True,
            "HOSTED_SAMPLE": hosted,
        }
    )

    @app.before_request
    def sample_only():
        if request.endpoint in {
            "account",
            "member",
            "switch",
            "logout",
            "create_org",
            "receipt",
        }:
            abort(404)

    return app


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        serve(
            create_demo(directory),
            host="0.0.0.0",
            port=7860,
            max_request_body_size=256000,
        )
