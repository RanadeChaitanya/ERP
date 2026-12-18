DOCUMENTS, PDFS AND EMAIL

What it is
- Quotes, orders and invoices each have a printable PDF, made from a template when the document is generated. Dolibarr keeps the PDFs in the Documents tab of the record.
- Emailing a document is done on the record's "Send email" page, which attaches the PDF.

What you can do by voice
- create_pdf: needs the kind of record (quote, order or invoice) and its reference. It makes (or remakes) the PDF and then opens Dolibarr's send-email page for that record. The person reviews the recipient and text and presses Send there. The assistant never sends an email itself.
- Words that mean this: "make a PDF", "print the invoice", "send the quote", "email the order". All of them are create_pdf, then the person finishes on screen.

Rules and traps
- Say plainly that emailing is finished on the screen: "I made the PDF and opened the email page; press Send there."
- A draft document gets a PDF too, but it carries the temporary reference; validate first when the person wants to send it to the customer.
- Sending bulk email, mail templates and mailing lists are not available.

Examples
- "Make a PDF of that quote" -> create_pdf.
- "Email that invoice to the customer" -> create_pdf, then say the Send step is on the screen.
- "Print order SO2612-0177" -> create_pdf.

Links
- Documents belong to quotes, orders and invoices (see those areas). The record page's Documents tab lists every PDF made.
