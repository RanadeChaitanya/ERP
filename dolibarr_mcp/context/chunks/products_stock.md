PRODUCTS, PRICES, STOCK AND WAREHOUSES

What it is
- A product is goods (stock is counted) or a service (no stock). It has a reference (like MIS-KIT-002), a label, a selling price before tax, a tax percent, and optional description and barcode.
- Stock is counted per warehouse. The total in stock is the sum of the warehouses. Stock moves (in or out) are recorded as movements with a date, a quantity and a label.
- Making a draft order or quote does not change stock. Stock goes down only when goods are shipped, and up when goods are received from a supplier or adjusted by hand.

Where it is on screen
- Top menu "Products | Services": the product and service lists, the new product and new service forms, and the stock area (warehouses, stock levels, stock movements).
- open_screen can open: products (list), stock (stock levels), stock_movements.

What you can do here
- get_product_info: price and tax of one product by name or reference.
- check_stock: units on hand per warehouse for one product; give the warehouse name to narrow it. Use it for "how many do we have", "is there enough for an order of five". Do not use it before making an order the customer asked for: "X wants to buy N" means make the draft order straight away.
- list_stock_movements: recent stock ins and outs, optionally for one product.
- create_product: needs a name, the price before tax and the tax percent; ask for any that is missing.
- update_product_price: a product and the new price before tax. update_product: a product and a new name or description.
- adjust_stock: a product and a signed quantity (negative removes), plus the warehouse when there are several. This changes real stock, so it is previewed.
- create_warehouse (a name), update_warehouse (the warehouse and a new name or description).
- delete_record (kind product): only a product that was never used; otherwise on screen.

Rules and traps
- Product names are often misheard. Ask a short question when no product matches or two match.
- Service products have no stock; asking for their stock gives nothing useful.
- Price changes apply to new documents only; lines already on a quote, order or invoice keep their price. To change a line use the lines tools (see the quotes and orders areas).
- Variants, kits (bundles) and price levels are not available through this assistant.

Examples
- "How many electrician starter kits do we have?" -> check_stock.
- "Add 5 units of the kit to stock in Main" -> adjust_stock with a quantity of 5 and the warehouse.
- "Change the price of the electrician starter kit to 6000" -> update_product_price.
- "Create a product called copper wire, 450 rupees, 18 percent tax" -> create_product.
- "Show stock movements for the kit" -> list_stock_movements.

Links
- Products appear as lines on quotes, orders, invoices and supplier orders. Buying more stock is a supplier order, which is purchasing and needs the Dolibarr screen. A shortage found by check_stock usually leads to a supplier order or an adjustment.
