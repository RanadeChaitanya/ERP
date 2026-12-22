"""Tool definitions for invoices and recording payments."""

from ._base import enum, ep, n, obj, reads, s, sensitive, tool

list_unpaid_invoices = tool(
    "list_unpaid_invoices",
    "Use to list customer invoices that are not fully paid, optionally only the overdue ones or one customer's. "
    "Do not use to record a payment or to read a customer's order history.",
    obj({"customer_name": s("Only this customer's invoices. Leave out for all customers", "Acme Traders"),
         "overdue_only": {"type": "boolean", "description": "True to list only invoices past their due date", "examples": [True]},
         "days_overdue_min": n("Only invoices overdue by at least this many days", 30, "integer", minimum=1)}),
    **reads(required_rights=["facture.lire"],
            dolibarr_endpoint=ep("GET", "/invoices"),
            supporting_endpoints=[ep("GET", "/thirdparties")],
            notes="status=unpaid is a real parameter of GET /invoices. Overdue filtering is done on date_lim_reglement by the handler."),
)

create_invoice_from_order = tool(
    "create_invoice_from_order",
    "Use to make a customer invoice from an existing confirmed order. "
    "Do not use to record a payment or to create an order.",
    obj({"order_reference": s("Reference of the order to invoice", "CO2606-0012")}, ["order_reference"]),
    **sensitive(enabled=True, status="callable",
              required_rights=["commande.lire", "facture.creer"],
                dolibarr_endpoint=ep("POST", "/invoices/createfromorder/{orderid}"),
                supporting_endpoints=[ep("GET", "/orders"), ep("GET", "/orders/{id}"), ep("GET", "/thirdparties/{id}")],
                validators=["record_exists", "order_is_validated"],
                preview_template="Create an invoice from order {order_reference} for {customer_name}: total {total}.",
                notes="Creates a draft invoice. Which order statuses Dolibarr accepts is not yet verified (open question in the plan, section 16.2)."),
)

validate_invoice = tool(
    "validate_invoice",
    "Use to validate a draft invoice so that it can be paid. "
    "Do not use to create an invoice or to record a payment.",
    obj({"invoice_reference": s("Reference of the draft invoice", "(PROV45)")}, ["invoice_reference"]),
    **sensitive(enabled=True, status="callable",
              required_rights=["facture.creer"], extra_required_rights=["facture.invoice_advance.validate"],
                dolibarr_endpoint=ep("POST", "/invoices/{id}/validate"),
                supporting_endpoints=[ep("GET", "/invoices"), ep("GET", "/invoices/{id}"), ep("GET", "/thirdparties/{id}")],
                validators=["record_exists"],
                preview_template="Validate invoice {invoice_reference} for {customer_name}: total {total}.",
                notes="Fixes the invoice and gives it its final number. No undo."),
)

record_payment = tool(
    "record_payment",
    "Use to record money received against one existing customer invoice. "
    "Do not use to create or change an invoice.",
    obj({"invoice_reference": s("Reference of the invoice that was paid", "IN2606-0045"),
         "amount": n("Amount received in the company currency", 125000.0, minimum=0.01),
         "payment_date": s("Date received as YYYY-MM-DD. Leave out for today", "2026-12-15"),
         "payment_method": enum("How it was paid", ["bank transfer", "cheque", "cash", "card"]),
         "bank_account": s("Name of the bank account that received it", "HDFC Operating")},
        ["invoice_reference", "amount", "payment_method"]),
    **sensitive(enabled=True, status="callable",
              required_rights=["facture.paiement", "facture.lire", "banque.lire"],
                dolibarr_endpoint=ep("POST", "/invoices/paymentsdistributed"),
                supporting_endpoints=[ep("GET", "/invoices"), ep("GET", "/invoices/{id}"), ep("GET", "/bankaccounts"), ep("GET", "/thirdparties/{id}")],
                validators=["record_exists", "invoice_is_unpaid", "amount_not_above_balance"],
                preview_template="Record a payment of {amount} by {payment_method} on {payment_date} against invoice {invoice_reference} ({customer_name}) into {bank_account}.",
                notes="Required body fields in the spec: datepaye, paymentid, closepaidinvoices, accountid. paymentid is a Dolibarr payment-type id. The dictionary endpoint lives in the blocked setup area, so the method-name to id map comes from deployment config set at install time (ids differ per installation), not from a runtime lookup."),
)
TOOLS = [validate_invoice, list_unpaid_invoices, create_invoice_from_order, record_payment]
