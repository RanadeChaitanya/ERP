from . import agenda, customers, invoices, notes, orders, products, quotes, reads_more, writes_more

ALL_TOOLS = [t for m in (customers, products, orders, quotes, invoices, agenda, notes, reads_more, writes_more) for t in m.TOOLS]
