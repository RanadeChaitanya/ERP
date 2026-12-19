"""Runs the browser speech tests with Node."""

import shutil
import subprocess

import pytest

from app.config import ROOT


def test_the_speech_interface_and_the_yes_no_rules():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    r = subprocess.run([node, "--test", "tests/speech.test.mjs"], cwd=ROOT, check=False, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout[-2000:]
