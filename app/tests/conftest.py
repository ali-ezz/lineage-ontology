"""Shared fixtures: one reasoned knowledge base for the whole test session.

HermiT takes a few seconds per run, so the app is created once; tests that
edit the ontology call /api/reset when they are done.
"""

import hashlib
import sys
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1]
ROOT = APP.parent
sys.path.insert(0, str(APP))

from server import create_app  # noqa: E402

ONTOLOGY_FILES = sorted((ROOT / "ontology").glob("*"))


def digest() -> dict:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in ONTOLOGY_FILES}


@pytest.fixture(scope="session")
def files_before():
    return digest()


@pytest.fixture(scope="session")
def app(files_before):
    return create_app()


@pytest.fixture()
def client(app):
    c = app.test_client()
    yield c
    if app.config["KB"].edits:
        c.post("/api/reset")
