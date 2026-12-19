"""Settings load, fail loudly when wrong, and never print secrets."""

import json
import subprocess
import sys

import pytest
from cryptography.fernet import Fernet

from app.config import ROOT, ConfigError, Settings, load_settings

GOOD = {"key_encryption_secret": Fernet.generate_key().decode(), "session_secret": "s" * 48}


def test_missing_required_settings_fail_and_name_them():
    with pytest.raises(ConfigError, match="KEY_ENCRYPTION_SECRET, SESSION_SECRET"):
        load_settings(_env_file=None)


@pytest.mark.parametrize(
    "name,value",
    [("key_encryption_secret", "not-a-fernet-key"), ("session_secret", "short"), ("dolibarr_base_url", "not a url"), ("llm_temperature", 3), ("confirm_ttl_seconds", 0)],
)
def test_malformed_values_fail_without_echoing_them(name, value):
    with pytest.raises(ConfigError) as e:
        load_settings(_env_file=None, **{**GOOD, name: value})
    assert name.upper() in str(e.value)
    if isinstance(value, str) and name.endswith("secret"):
        assert value not in str(e.value)


def test_defaults_match_the_spec():
    s = load_settings(_env_file=None, **GOOD)
    assert s.llm_temperature == 0 and s.confirm_ttl_seconds == 300
    assert not any(getattr(s, f) for f in Settings.model_fields if f.startswith("feature_"))


def test_the_dump_masks_secrets():
    out = json.dumps(load_settings(_env_file=None, **GOOD).model_dump(mode="json"))
    assert GOOD["key_encryption_secret"] not in out and GOOD["session_secret"] not in out


def test_env_example_lists_every_setting():
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    missing = [f for f in Settings.model_fields if f.upper() + "=" not in text]
    assert not missing, missing


def test_the_service_refuses_to_start_without_configuration(tmp_path):
    env = {k: v for k, v in __import__("os").environ.items() if k not in ("KEY_ENCRYPTION_SECRET", "SESSION_SECRET")}
    code = "from app.config import load_settings; load_settings(_env_file=None)"
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, check=False, capture_output=True, text=True)
    assert r.returncode != 0 and "Missing required settings" in r.stderr
