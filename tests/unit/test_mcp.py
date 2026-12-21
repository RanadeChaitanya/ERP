"""The MCP server against a fake Dolibarr. The point that matters: nothing is written without the person's click."""

import dataclasses
import re
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import anyio
import pytest
from mcp import Client

from app.handlers import writes
from app.mcp import __version__
from app.mcp.approval import Approvals
from app.mcp.server import make_server, settings_from_files
from app.mcp.service import EXTRA_TOOLS, Service
from app.mcp.urls import api_url

from .conftest import settings  # noqa: F401
from .test_policy import ALL_RIGHTS, Fake, who


class Person:
    """Stands in for the browser: answers each Confirm page with the next of `answers` (None = never clicks)."""

    def __init__(self, *answers):
        self.answers, self.pages, self.tours = list(answers), [], []

    def __call__(self, url):
        page = urllib.request.urlopen(url, timeout=5).read().decode()
        if "/t/" in url:  # the preview of changes: nothing to click
            self.tours.append(page)
            return
        self.pages.append(page)
        answer = self.answers.pop(0) if self.answers else None
        if answer:
            urllib.request.urlopen(url, urllib.parse.urlencode({"answer": answer}).encode(), timeout=5).read()


@pytest.fixture
def make(settings, tmp_path, monkeypatch):  # noqa: F811
    def prepare(client, tool, args):
        return writes.Prepared(tool, f"Do {tool} for {args.get('last_name', 'x')}.", "POST", "/contacts", {"lastname": args.get("last_name", "x")})

    monkeypatch.setattr(writes, "prepare", prepare)

    def build(*answers, **changes):
        s = settings.model_copy(update={"action_store_path": tmp_path / "actions.db", "dolibarr_advanced_perms": False,
                                        "writes_per_minute": 50, "dolibarr_mcp_no_confirm_steps": 0, "dolibarr_mcp_wait_seconds": 5, "confirm_ttl_seconds": 3, **changes})
        from app.policy.confirmation import Actions

        person, fake = Person(*answers), Fake(ALL_RIGHTS | {"contact.creer"})
        session = dataclasses.replace(who(), rights=frozenset(fake.rights))
        return Service(s, fake, session, Actions(s), Approvals(person)), fake, person

    return build


def args(name):
    return {"customer_name": "Acme", "last_name": name}


def contact(name):
    return {"tool": "create_contact", "arguments": args(name)}


def test_there_is_no_confirm_tool_and_switched_off_tools_are_hidden(make):
    service, _, _ = make()
    names = {t["name"] for t in service.tools}
    assert not any(n.startswith(("confirm", "approve")) for n in names)
    assert "create_task" not in names and "create_contact" in names and {t["name"] for t in EXTRA_TOOLS} <= names


def test_a_change_happens_only_after_the_click(make):
    service, fake, person = make("yes")
    assert "Done." in service.call("create_contact", args("Rao"))
    assert len(fake.writes) == 1 and "Do create_contact for Rao." in person.pages[0]


@pytest.mark.parametrize("answer", ["no", None])
def test_no_click_or_cancel_writes_nothing(make, answer):
    service, fake, _ = make(answer)
    text = service.call("create_contact", args("Rao"))
    assert "Nothing more was done" in text and fake.writes == []


def test_while_waiting_the_model_cannot_get_the_link_or_start_another_change(make):
    service, fake, person = make(None, dolibarr_mcp_wait_seconds=0, confirm_ttl_seconds=30)
    text = service.call("create_contact", args("Rao"))
    assert "Waiting" in text and "http://127.0.0.1" not in text
    assert "already waiting" in service.call("create_contact", args("Other"))
    for _ in range(100):  # until the page has been shown
        if person.pages:
            break
        threading.Event().wait(0.05)
    service.s.dolibarr_mcp_wait_seconds = 5
    assert "Cancelled" in service.call("cancel_pending", {}) and fake.writes == []


def test_one_confirm_covers_the_safe_steps_of_a_plan(make):
    service, fake, person = make("yes")
    text = service.call("run_plan", {"steps": [contact("Rao"), contact("Shah"), contact("Iyer")]})
    assert len(fake.writes) == 3 and len(person.pages) == 1 and text.count("Done.") == 3 and len(person.tours) == 1
    assert "2. create contact (customer name: Acme, last name: Shah)" in person.pages[0]  # the person saw the whole list first


def test_a_risky_step_in_a_plan_asks_again_and_no_leaves_the_rest_undone(make, monkeypatch):
    service, fake, person = make("yes", "no")
    monkeypatch.setattr(service.actions, "may_follow", lambda *_: False)
    text = service.call("run_plan", {"steps": [contact("Rao"), contact("Shah"), contact("Iyer")]})
    assert len(fake.writes) == 1 and len(person.pages) == 2 and "Not done:\n2." in text and "3. create contact" in text


def test_a_plan_with_an_unknown_tool_does_nothing(make):
    service, fake, person = make("yes")
    text = service.call("run_plan", {"steps": [contact("Rao"), {"tool": "delete_user", "arguments": {}}]})
    assert "Nothing was done" in text and fake.writes == [] and person.pages == []


def test_undo_needs_a_click_too(make):
    service, fake, _ = make("yes", "no", "yes")
    service.call("create_contact", args("Rao"))
    assert "Cancelled" in service.call("undo_last", {}) and len(fake.writes) == 1
    assert "Undid create contact" in service.call("undo_last", {}) and fake.writes[-1][0] == "DELETE"


def test_the_confirm_page_refuses_other_sites_and_wrong_addresses():
    seen = {}

    def visit(url):
        for headers in ({"Origin": "http://evil.example"}, {"Host": "evil.example"}):
            try:
                urllib.request.urlopen(urllib.request.Request(url, b"answer=yes", headers), timeout=5)
            except urllib.error.HTTPError as e:
                seen.setdefault("refused", []).append(e.code)
        try:
            urllib.request.urlopen(url.rsplit("/", 1)[0] + "/guess", b"answer=yes", timeout=5)
        except urllib.error.HTTPError as e:
            seen["guess"] = e.code

    ask = Approvals(visit).ask("Pay 10", 1)
    assert ask.answer is None and seen == {"refused": [404, 404], "guess": 404}


def test_the_mcp_protocol_end_to_end(make):
    service, fake, _ = make("yes")

    async def talk():
        async with Client(make_server(service)) as client:
            tools = (await client.list_tools()).tools
            resources = (await client.list_resources()).resources
            note = await client.read_resource(resources[0].uri)
            result = await client.call_tool("create_contact", args("Rao"))
            return tools, note, result

    tools, note, result = anyio.run(talk)
    assert {t.name for t in tools} == {t["name"] for t in service.tools}
    assert note.contents[0].text and "Done." in result.content[0].text and len(fake.writes) == 1


@pytest.mark.parametrize("typed", ["localhost:8081", "http://localhost:8081/", "http://localhost:8081/index.php", "http://localhost:8081/api/index.php"])
def test_setup_accepts_the_ways_people_type_an_address(typed):
    assert re.fullmatch(r"http://localhost:8081/api/index\.php", api_url(typed))


def test_tool_names_follow_the_mcp_rules(make):
    service, _, _ = make()
    names = [t["name"] for t in service.tools]
    # the specification allows 128 characters of A-Z a-z 0-9 _ - . ; some clients stop at 64 with their own prefix
    assert len(names) == len(set(names)) and all(re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", n) for n in names)


def test_a_key_from_the_client_needs_no_stored_secrets(monkeypatch):
    monkeypatch.setattr("app.mcp.server.ENV_FILES", ())
    for name in ("KEY_ENCRYPTION_SECRET", "SESSION_SECRET"):
        monkeypatch.delenv(name, raising=False)
    assert settings_from_files(dolibarr_api_key="k").key_encryption_secret is None


def test_the_release_files_agree_with_each_other():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
    import export_mcp

    manifest, entry = export_mcp.manifest(), export_mcp.server_json("0" * 64)
    assert manifest["version"] == entry["version"] == __version__ and len(entry["description"]) <= 100
    assert "mcp" in entry["packages"][0]["identifier"] and f"mcp-name: {entry['name']}" in export_mcp._docs("mcp.md").decode()
    env = manifest["server"]["mcp_config"]["env"]
    assert all(f"${{user_config.{key}}}" in env.values() for key in manifest["user_config"])
    assert not [n for n, _ in export_mcp.bundle_files() if n.endswith((".env", ".db", ".log"))]


def test_a_small_reversible_request_is_not_asked_and_can_be_previewed(make):
    service, fake, person = make(dolibarr_mcp_no_confirm_steps=3)
    assert "not asked" in service.call("create_contact", args("Rao")) and len(fake.writes) == 1 and person.pages == []
    assert "open" in service.call("show_changes", {}) and "/contact/card.php?id=100" in person.tours[0]
    assert "No changed record" in service.call("show_changes", {})  # each change is shown once


def test_a_longer_request_still_asks_once(make):
    service, fake, person = make("yes", dolibarr_mcp_no_confirm_steps=2)
    service.call("run_plan", {"steps": [contact("Rao"), contact("Shah"), contact("Iyer")]})
    assert len(person.pages) == 1 and len(fake.writes) == 3 and person.tours[0].count("Open in Dolibarr") == 3


def test_a_risky_change_is_asked_however_small_the_request(make, monkeypatch):
    service, fake, person = make("no", dolibarr_mcp_no_confirm_steps=3)
    monkeypatch.setattr(service.actions, "may_follow", lambda *_: False)
    service.call("create_contact", args("Rao"))
    assert len(person.pages) == 1 and fake.writes == []


def test_an_undone_change_leaves_the_preview(make):
    service, _, _ = make("yes", dolibarr_mcp_no_confirm_steps=3)
    service.call("create_contact", args("Rao"))
    service.call("undo_last", {})
    assert "No changed record" in service.call("show_changes", {})
