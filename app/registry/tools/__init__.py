from . import agenda, office, customers, invoices, lookup, notes, orders, products, quotes, reads_more, sales, writes_more

ALL_TOOLS = [t for m in (customers, products, orders, quotes, invoices, agenda, notes, reads_more, writes_more, sales, lookup, office) for t in m.TOOLS]
