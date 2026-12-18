"""Each new read tool's call shape, executed against the throwaway instance. None (404) means 'no rows', not an error."""


import pytest


def rows(c, path, **kw):
    return c.get(path, limit=kw.pop("limit", 3), **kw) or []


def test_list_contacts(test_client):
    r = rows(test_client, "/contacts")
    assert r and rows(test_client, "/contacts", thirdparty_ids=r[0]["socid"])[0]["socid"] == r[0]["socid"]


def test_get_invoice_by_number(test_client):
    ref = rows(test_client, "/invoices", sqlfilters="(t.fk_statut:=:1)")[0]["ref"]
    found = rows(test_client, "/invoices", sqlfilters=f"(t.ref:=:'{ref}')")
    assert [x["ref"] for x in found] == [ref]
    assert test_client.get(f"/invoices/{found[0]['id']}")["lines"] is not None


def test_list_quotes(test_client):
    r = rows(test_client, "/proposals", sortfield="t.rowid", sortorder="DESC")
    assert r and rows(test_client, "/proposals", thirdparty_ids=r[0]["socid"])


def test_list_stock_movements(test_client):
    r = rows(test_client, "/stockmovements", sortfield="t.rowid", sortorder="DESC")
    pid = r[0]["product_id"]
    mine = rows(test_client, "/stockmovements", sqlfilters=f"(t.fk_product:=:{pid})")
    assert mine and all(x["product_id"] == pid for x in mine)


@pytest.mark.skip(reason="module switched off in the sales-flow MVP")
def test_list_supplier_orders(test_client):
    r = rows(test_client, "/supplierorders")
    assert r and rows(test_client, "/supplierorders", thirdparty_ids=r[0]["socid"])


@pytest.mark.skip(reason="module switched off in the sales-flow MVP")
def test_list_projects_and_tasks(test_client):
    t = rows(test_client, "/tasks")
    assert t
    p = test_client.get(f"/projects/{t[0]['fk_project']}")
    assert rows(test_client, "/projects", sqlfilters=f"(t.ref:=:'{p['ref']}')")[0]["id"] == p["id"]
    assert all(x["fk_project"] == p["id"] for x in rows(test_client, "/tasks", sqlfilters=f"(t.fk_projet:=:{p['id']})"))
