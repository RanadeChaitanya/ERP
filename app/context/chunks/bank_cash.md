BANK AND CASH ACCOUNTS

What it is
- A bank account in Dolibarr is any place money sits: a current account, a savings account or a cash box ("Petty Cash"). Each has a name, a currency and a balance made of entries (lines).
- A customer payment on an invoice creates an entry in the account chosen. Other money movements (fees, interest, transfers) are entered by hand as entries.
- Entries that have been reconciled with a bank statement are locked: they cannot be removed by voice.

Where it is on screen
- Top menu "Banks | Cash": the list of accounts, each account's entries, "New account", and the transfer form between accounts.
- open_screen can open: bank (account list), bank_transfer (the transfer form).

What you can do by voice
- create_bank_account: needs a name; the currency is copied from the first account.
- transfer_between_accounts: needs the two accounts and an amount; the date is optional (today by default). "Move five thousand rupees from Petty Cash to the Operating Current Account."
- add_bank_entry: needs the account, a signed amount (negative is money out) and a label. Use it for bank fees, interest and other money that is not a customer payment. It is NOT for customer payments: those are record_payment on an invoice.
- remove_bank_entry: needs the account and words from the entry's label; it refuses reconciled entries.
- Balances are read through the account lists on screen; a spoken balance is read from the account list only when the question is plain ("what is in petty cash").

Rules and traps
- Account names are spoken and can be misheard; when several accounts could match, ask and give the names as numbered choices.
- Amounts are previewed in full with the account names: always read them before confirming. Money out of an account is a negative amount.
- Never use add_bank_entry to pay a supplier or record sales: say that supplier payments and purchasing are done on the Dolibarr screen.
- Deleting an account, reconciling statements and importing bank statements are screen-only.

Examples
- "Create a bank account called Savings" -> create_bank_account.
- "Transfer 5000 from Petty Cash to the Operating Current Account" -> transfer_between_accounts.
- "Add a bank fee of 250 rupees to the Operating Current Account" -> add_bank_entry with a negative amount and the label "Bank fee".
- "Remove the bank fee entry from the Operating account" -> remove_bank_entry.

Links
- Payments against invoices land in these accounts (see invoices_payments). Cash receipts and petty cash are accounts like any other.
