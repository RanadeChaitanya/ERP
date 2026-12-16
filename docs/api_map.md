# API map: tool to Dolibarr endpoint

Dolibarr 24.0.4 on the local instance. Spec = in the live swagger (`map/swagger.json`, fetched from `/api/index.php/explorer/swagger.json`). Live = exercised by tests/live_reads, tests/live_writes or scripts/verify_endpoints.py (writes only on the throwaway database dolibarr_test). Source = rights read in the API class.

| Tool | Risk | Status | Method and path | In spec | Live read | Rights (as the API checks them) | Source checked |
|---|---|---|---|---|---|---|---|
| find_customer | R0 | callable | `GET /thirdparties` | yes | yes (test) | societe.lire | societe/class/api_thirdparties.class.php index(): hasRight('societe','lire') |
| get_customer_summary | R0 | callable | `GET /thirdparties/{id}` | yes | yes (test) | societe.lire | api_thirdparties get(); access via _checkAccessToResource('societe') |
| get_customer_summary (supporting) | R0 | callable | `GET /thirdparties` | yes | yes (test) |  | societe/class/api_thirdparties.class.php index(): hasRight('societe','lire') |
| get_customer_summary (supporting) | R0 | callable | `GET /thirdparties/{id}/outstandinginvoices` | yes | yes (test) |  | api_thirdparties getOutStandingInvoices(): hasRight('societe','lire') |
| get_customer_summary (supporting) | R0 | callable | `GET /orders` | yes | yes (test) |  | commande/class/api_orders.class.php index(): hasRight('commande','lire') |
| get_product_info | R0 | callable | `GET /products/ref/{ref}` | yes | yes (test) | produit.lire | product/class/api_products.class.php getByRef(): hasRight('produit','lire') |
| get_product_info (supporting) | R0 | callable | `GET /products` | yes | yes (test) |  | api_products index(): hasRight('produit','lire') and ('stock','lire') for stock data |
| check_stock | R0 | callable | `GET /products/{id}/stock` | yes | yes (test) | produit.lire, stock.lire | api_products getStock(): hasRight('produit','lire') |
| check_stock (supporting) | R0 | callable | `GET /products` | yes | yes (test) |  | api_products index(): hasRight('produit','lire') and ('stock','lire') for stock data |
| check_stock (supporting) | R0 | callable | `GET /warehouses` | yes | yes (test) |  | product/stock/class/api_warehouses.class.php: ('stock','lire') |
| list_open_orders | R0 | callable | `GET /orders` | yes | yes (test) | commande.lire | commande/class/api_orders.class.php index(): hasRight('commande','lire') |
| list_open_orders (supporting) | R0 | callable | `GET /thirdparties` | yes | yes (test) |  | societe/class/api_thirdparties.class.php index(): hasRight('societe','lire') |
| get_order | R0 | callable | `GET /orders/{id}` | yes | yes (test) | commande.lire | api_orders get(): ('commande','lire') |
| get_order (supporting) | R0 | callable | `GET /orders` | yes | yes (test) |  | commande/class/api_orders.class.php index(): hasRight('commande','lire') |
| create_draft_order | R1 | callable | `POST /orders` | yes | yes (test) | commande.creer | api_orders.class.php:329 post(): hasRight('commande','creer') |
| create_draft_order (supporting) | R1 | callable | `GET /products/ref/{ref}` | yes | yes (test) |  | product/class/api_products.class.php getByRef(): hasRight('produit','lire') |
| create_draft_order (supporting) | R1 | callable | `GET /products/{id}` | yes | yes (test) |  | - |
| create_draft_order (supporting) | R1 | callable | `GET /thirdparties/{id}` | yes | yes (test) |  | api_thirdparties get(); access via _checkAccessToResource('societe') |
| create_draft_order (supporting) | R1 | callable | `GET /thirdparties` | yes | yes (test) |  | societe/class/api_thirdparties.class.php index(): hasRight('societe','lire') |
| create_draft_order (supporting) | R1 | callable | `GET /products` | yes | yes (test) |  | api_products index(): hasRight('produit','lire') and ('stock','lire') for stock data |
| create_draft_order (supporting) | R1 | callable | `GET /products/{id}/stock` | yes | yes (test) |  | api_products getStock(): hasRight('produit','lire') |
| validate_order | R2 | callable | `POST /orders/{id}/validate` | yes | yes (test) | commande.creer | api_orders.class.php:969 validate(): hasRight('commande','creer') |
| validate_order (supporting) | R2 | callable | `GET /orders` | yes | yes (test) |  | commande/class/api_orders.class.php index(): hasRight('commande','lire') |
| validate_order (supporting) | R2 | callable | `GET /orders/{id}` | yes | yes (test) |  | api_orders get(): ('commande','lire') |
| validate_order (supporting) | R2 | callable | `GET /thirdparties/{id}` | yes | yes (test) |  | api_thirdparties get(); access via _checkAccessToResource('societe') |
| create_draft_quote | R1 | callable | `POST /proposals` | yes | yes (test) | propal.creer | comm/propal/class/api_proposals.class.php:313 post(): hasRight('propal','creer') |
| create_draft_quote (supporting) | R1 | callable | `GET /products/ref/{ref}` | yes | yes (test) |  | product/class/api_products.class.php getByRef(): hasRight('produit','lire') |
| create_draft_quote (supporting) | R1 | callable | `GET /products/{id}` | yes | yes (test) |  | - |
| create_draft_quote (supporting) | R1 | callable | `GET /thirdparties` | yes | yes (test) |  | societe/class/api_thirdparties.class.php index(): hasRight('societe','lire') |
| create_draft_quote (supporting) | R1 | callable | `GET /products` | yes | yes (test) |  | api_products index(): hasRight('produit','lire') and ('stock','lire') for stock data |
| list_unpaid_invoices | R0 | callable | `GET /invoices` | yes | yes (test) | facture.lire | compta/facture/class/api_invoices.class.php:218 index(): hasRight('facture','lire') |
| list_unpaid_invoices (supporting) | R0 | callable | `GET /thirdparties` | yes | yes (test) |  | societe/class/api_thirdparties.class.php index(): hasRight('societe','lire') |
| create_invoice_from_order | R2 | callable | `POST /invoices/createfromorder/{orderid}` | yes | yes (test) | commande.lire, facture.creer | api_invoices.class.php:437 createInvoiceFromOrder(): ('commande','lire') and ('facture','creer') |
| create_invoice_from_order (supporting) | R2 | callable | `GET /orders` | yes | yes (test) |  | commande/class/api_orders.class.php index(): hasRight('commande','lire') |
| create_invoice_from_order (supporting) | R2 | callable | `GET /orders/{id}` | yes | yes (test) |  | api_orders get(): ('commande','lire') |
| create_invoice_from_order (supporting) | R2 | callable | `GET /thirdparties/{id}` | yes | yes (test) |  | api_thirdparties get(); access via _checkAccessToResource('societe') |
| record_payment | R2 | callable | `POST /invoices/paymentsdistributed` | yes | yes (test) | facture.paiement, facture.lire, banque.lire | api_invoices.class.php:1894 addPaymentDistributed(): ('facture','paiement'); accounts need ('banque','lire') |
| record_payment (supporting) | R2 | callable | `GET /invoices` | yes | yes (test) |  | compta/facture/class/api_invoices.class.php:218 index(): hasRight('facture','lire') |
| record_payment (supporting) | R2 | callable | `GET /invoices/{id}` | yes | yes (test) |  | api_invoices get(): ('facture','lire') |
| record_payment (supporting) | R2 | callable | `GET /bankaccounts` | yes | yes (test) |  | - |
| record_payment (supporting) | R2 | callable | `GET /thirdparties/{id}` | yes | yes (test) |  | api_thirdparties get(); access via _checkAccessToResource('societe') |
| todays_agenda | R0 | callable | `GET /agendaevents` | yes | yes (test) | agenda.myactions.read | comm/action/class/api_agendaevents.class.php:123 index(): ('agenda','myactions','read') or allactions |
| create_agenda_event | R1 | callable | `POST /agendaevents` | yes | yes (test) | agenda.myactions.create | api_agendaevents.class.php:241 post(): ('agenda','myactions','create') or allactions |
| create_agenda_event (supporting) | R1 | callable | `GET /thirdparties` | yes | yes (test) |  | societe/class/api_thirdparties.class.php index(): hasRight('societe','lire') |
| add_note_to_record | R1 | callable | `PUT /orders/{id}` | yes | yes (test) | commande.creer | api_orders put(): ('commande','creer'); note survival proven by live test |
| add_note_to_record (supporting) | R1 | callable | `PUT /proposals/{id}` | yes | yes (test) |  | - |
| add_note_to_record (supporting) | R1 | callable | `PUT /invoices/{id}` | yes | yes (test) |  | - |
| add_note_to_record (supporting) | R1 | callable | `GET /orders/{id}` | yes | yes (test) |  | api_orders get(): ('commande','lire') |
| add_note_to_record (supporting) | R1 | callable | `GET /proposals/{id}` | yes | yes (test) |  | - |
| add_note_to_record (supporting) | R1 | callable | `GET /invoices/{id}` | yes | yes (test) |  | api_invoices get(): ('facture','lire') |
| add_note_to_record (supporting) | R1 | callable | `GET /orders` | yes | yes (test) |  | commande/class/api_orders.class.php index(): hasRight('commande','lire') |
| add_note_to_record (supporting) | R1 | callable | `GET /proposals` | yes | yes (test) |  | api_proposals.class.php:194 index(): ('propal','lire') |
| add_note_to_record (supporting) | R1 | callable | `GET /invoices` | yes | yes (test) |  | compta/facture/class/api_invoices.class.php:218 index(): hasRight('facture','lire') |
| list_contacts | R0 | callable | `GET /contacts` | yes | yes (test) | societe.contact.lire | societe/class/api_contacts.class.php:192 index(): ('societe','contact','lire') |
| list_contacts (supporting) | R0 | callable | `GET /thirdparties` | yes | yes (test) |  | societe/class/api_thirdparties.class.php index(): hasRight('societe','lire') |
| get_invoice | R0 | callable | `GET /invoices/{id}` | yes | yes (test) | facture.lire | api_invoices get(): ('facture','lire') |
| get_invoice (supporting) | R0 | callable | `GET /invoices` | yes | yes (test) |  | compta/facture/class/api_invoices.class.php:218 index(): hasRight('facture','lire') |
| list_quotes | R0 | callable | `GET /proposals` | yes | yes (test) | propal.lire | api_proposals.class.php:194 index(): ('propal','lire') |
| list_quotes (supporting) | R0 | callable | `GET /thirdparties` | yes | yes (test) |  | societe/class/api_thirdparties.class.php index(): hasRight('societe','lire') |
| list_stock_movements | R0 | callable | `GET /stockmovements` | yes | yes (test) | stock.lire | api_stockmovements.class.php:119 index(): ('stock','lire') |
| list_stock_movements (supporting) | R0 | callable | `GET /products/ref/{ref}` | yes | yes (test) |  | product/class/api_products.class.php getByRef(): hasRight('produit','lire') |
| list_stock_movements (supporting) | R0 | callable | `GET /products` | yes | yes (test) |  | api_products index(): hasRight('produit','lire') and ('stock','lire') for stock data |
| list_supplier_orders | R0 | callable | `GET /supplierorders` | yes | yes (test) | fournisseur.commande.lire | api_supplier_orders.class.php:109 index(): ('fournisseur','commande','lire') |
| list_supplier_orders (supporting) | R0 | callable | `GET /thirdparties` | yes | yes (test) |  | societe/class/api_thirdparties.class.php index(): hasRight('societe','lire') |
| list_projects | R0 | callable | `GET /projects` | yes | yes (test) | projet.lire | api_projects.class.php:214 index(): ('projet','lire') |
| list_projects (supporting) | R0 | callable | `GET /thirdparties` | yes | yes (test) |  | societe/class/api_thirdparties.class.php index(): hasRight('societe','lire') |
| list_tasks | R0 | callable | `GET /tasks` | yes | yes (test) | projet.lire | api_tasks.class.php:125 index(): ('projet','lire') |
| list_tasks (supporting) | R0 | callable | `GET /projects` | yes | yes (test) |  | api_projects.class.php:214 index(): ('projet','lire') |
| create_contact | R1 | callable | `POST /contacts` | yes | yes (test) | societe.contact.creer | api_contacts.class.php:345 post(): ('societe','contact','creer') |
| create_contact (supporting) | R1 | callable | `GET /thirdparties` | yes | yes (test) |  | societe/class/api_thirdparties.class.php index(): hasRight('societe','lire') |
| create_contact (supporting) | R1 | callable | `GET /contacts` | yes | yes (test) |  | societe/class/api_contacts.class.php:192 index(): ('societe','contact','lire') |
| create_task | R1 | callable | `POST /tasks` | yes | yes (test) | projet.creer | api_tasks.class.php:230 post(): ('projet','creer') |
| create_task (supporting) | R1 | callable | `GET /projects/{id}` | yes | yes (test) |  | - |
| create_task (supporting) | R1 | callable | `GET /projects` | yes | yes (test) |  | api_projects.class.php:214 index(): ('projet','lire') |
| create_task (supporting) | R1 | callable | `GET /tasks/{id}` | yes | yes (test) |  | - |
| create_draft_supplier_order | R1 | callable | `POST /supplierorders` | yes | yes (test) | fournisseur.commande.creer | api_supplier_orders.class.php:253 post(): ('fournisseur','commande','creer') |
| create_draft_supplier_order (supporting) | R1 | callable | `GET /products/ref/{ref}` | yes | yes (test) |  | product/class/api_products.class.php getByRef(): hasRight('produit','lire') |
| create_draft_supplier_order (supporting) | R1 | callable | `GET /products/{id}` | yes | yes (test) |  | - |
| create_draft_supplier_order (supporting) | R1 | callable | `GET /thirdparties` | yes | yes (test) |  | societe/class/api_thirdparties.class.php index(): hasRight('societe','lire') |
| create_draft_supplier_order (supporting) | R1 | callable | `GET /products` | yes | yes (test) |  | api_products index(): hasRight('produit','lire') and ('stock','lire') for stock data |
| create_draft_supplier_order (supporting) | R1 | callable | `GET /supplierorders/{id}` | yes | yes (test) |  | - |
| create_order_from_quote | R1 | callable | `POST /orders/createfromproposal/{proposalid}` | yes | yes (test) | propal.lire, commande.creer | api_orders.class.php:1202 createOrderFromProposal(): ('propal','lire') and ('commande','creer') |
| create_order_from_quote (supporting) | R1 | callable | `GET /proposals` | yes | yes (test) |  | api_proposals.class.php:194 index(): ('propal','lire') |
| create_order_from_quote (supporting) | R1 | callable | `GET /proposals/{id}` | yes | yes (test) |  | - |
| create_order_from_quote (supporting) | R1 | callable | `GET /thirdparties/{id}` | yes | yes (test) |  | api_thirdparties get(); access via _checkAccessToResource('societe') |

## Request bodies (from the spec and from the seeders that already wrote these records successfully)

- `POST /orders`: socid, date, delivery_date, ref_client, lines[{fk_product, qty, subprice, tva_tx}]. Creates status draft.
- `POST /proposals`: socid, date, duree_validite (days), lines[...]. Creates status draft.
- `POST /agendaevents`: label, type_code, datep, datef, userownerid, socid, percentage, fulldayevent.
- `POST /invoices/paymentsdistributed`: arrayofamounts, datepaye, paymentid, closepaidinvoices, accountid; `chqemetteur` is mandatory for cheques.
- `POST /orders/{id}/validate` and `/invoices/{id}/validate`: pass integer `idwarehouse` and `notrigger` (the API rejects them missing).

## Behaviours found while verifying

- `GET /thirdparties` answers **404** when the filter matches nothing. Handlers must treat 404 on a search as an empty list.
- The explorer spec at `/explorer/swagger.json` returns only `/login` unless a DOLAPIKEY is sent, and needs `documents/api/temp` to be writable. Full spec: 363 paths, 551 operations, 43 resources.
- `GET /orders` has no status parameter. Filter with `sqlfilters=(t.fk_statut:in:0,1,2)`. `GET /invoices` has `status=draft|unpaid|paid|cancelled`.
- `validate_order` is checked by the API as `commande.creer`, not a separate validate right.
- No accounting-closure, bulk or fiscal-period operation exists in this spec.
