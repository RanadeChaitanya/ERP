"""All tool definitions, one file per area. Importing this package registers them."""

from . import agenda, customers, invoices, lookup, navigate, notes, office, orders, products, quotes, reads_more, sales, writes_more

ALL_TOOLS = [t for m in (customers, products, orders, quotes, invoices, agenda, notes, reads_more, writes_more, sales, lookup, office, navigate) for t in m.TOOLS]
