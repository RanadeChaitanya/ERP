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
    "search_records": "lookup", "write_report": "lookup", "open_screen": "lookup",
    "create_customer": "customers", "update_customer": "customers", "update_contact": "customers",
    "create_product": "catalog_edit", "update_product_price": "catalog_edit",
    "add_line": "lines", "change_line": "lines", "remove_line": "lines",
    "validate_quote": "quotes", "close_quote": "quotes", "close_order": "orders",
    "reschedule_event": "agenda", "delete_record": "cleanup",
    "create_draft_invoice": "invoicing", "create_pdf": "documents", "adjust_stock": "stock", "reopen_order": "orders", "set_to_draft": "corrections",
    "mark_invoice": "invoicing", "set_delivery_date": "orders",
    "create_warehouse": "stock", "update_warehouse": "stock", "create_bank_account": "bank", "transfer_between_accounts": "bank", "add_bank_entry": "bank", "remove_bank_entry": "bank",
    "set_sales_rep": "customers", "add_customer_discount": "customers", "merge_customers": "admin_data", "mark_order_billed": "orders", "assign_contact": "orders",
    "update_product": "catalog_edit",
    "list_projects": "projects", "list_tasks": "projects", "create_task": "projects",
}
ROLE_GROUPS: dict[str, set[str]] = {
    "sales": {"documents", "corrections", "lookup", "lines", "cleanup", "customers", "catalog", "orders", "quotes", "agenda", "notes", "invoicing_read", "projects", "purchasing_read"},
    "warehouse": {"stock", "lookup", "catalog", "orders_read", "agenda"},
    "accountant": {"bank", "documents", "corrections", "lookup", "cleanup", "customers", "catalog", "orders_read", "invoicing", "invoicing_read", "agenda", "purchasing", "purchasing_read"},
    "admin": {"bank", "admin_data", "documents", "corrections", "stock", "lookup", "catalog_edit", "lines", "cleanup", "customers", "catalog", "orders", "orders_read", "quotes", "invoicing", "invoicing_read", "agenda", "notes", "projects", "purchasing", "purchasing_read"},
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
