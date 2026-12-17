"""Which tool groups each role may see. Code only: the model never sees this table.
Deny by default: a tool with no group, or a role with no entry, gets nothing."""
from __future__ import annotations

# tool -> group
TOOL_GROUP: dict[str, str] = {
    "find_customer": "customers", "get_customer_summary": "customers",
    "get_product_info": "catalog", "check_stock": "catalog",
    "list_open_orders": "orders", "get_order": "orders", "create_draft_order": "orders", "validate_order": "orders",
    "create_draft_quote": "quotes",
    "list_unpaid_invoices": "invoicing", "create_invoice_from_order": "invoicing", "record_payment": "invoicing", "validate_invoice": "invoicing",
    "todays_agenda": "agenda", "create_agenda_event": "agenda",
    "add_note_to_record": "notes",
    "create_order_from_quote": "orders", "list_contacts": "customers", "create_contact": "customers", "get_invoice": "invoicing", "list_quotes": "quotes",
    "list_stock_movements": "catalog", "list_supplier_orders": "purchasing", "create_draft_supplier_order": "purchasing",
    "list_projects": "projects", "list_tasks": "projects", "create_task": "projects",
}
ROLE_GROUPS: dict[str, set[str]] = {
    "sales": {"customers", "catalog", "orders", "quotes", "agenda", "notes", "invoicing_read", "projects", "purchasing_read"},
    "warehouse": {"catalog", "orders_read", "agenda"},
    "accountant": {"customers", "catalog", "orders_read", "invoicing", "invoicing_read", "agenda", "purchasing", "purchasing_read"},
    "admin": {"customers", "catalog", "orders", "orders_read", "quotes", "invoicing", "invoicing_read", "agenda", "notes", "projects", "purchasing", "purchasing_read"},
}
# Read-only tools of a group that a "<group>_read" entry allows.
READ_ONLY = {"list_open_orders", "get_order", "list_unpaid_invoices", "get_invoice", "list_supplier_orders"}
READ_GROUP = {"orders": "orders_read", "invoicing": "invoicing_read", "purchasing": "purchasing_read"}


def allowed(role: str, tool: str) -> bool:
    group = TOOL_GROUP.get(tool)
    groups = ROLE_GROUPS.get(role)
    if group is None or groups is None:
        return False
    if group in groups:
        return True
    return tool in READ_ONLY and READ_GROUP.get(group) in groups
