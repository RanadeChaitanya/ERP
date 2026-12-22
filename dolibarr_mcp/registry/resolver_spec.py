"""What the resolver may read, declared as data. Read-only, GET only, and nothing here may be a blocked operation."""
from __future__ import annotations

from dataclasses import dataclass

from .models import Endpoint


@dataclass(frozen=True)
class ResolverSpec:
    kind: str                 # thirdparty | product
    endpoint: Endpoint        # search endpoint
    name_field: str           # field shown to people
    detail_fields: tuple[str, ...]   # distinguishing details in a question
    fields_requested: str     # `properties=` value: only what a question needs (data minimisation)
    filter_columns: tuple[str, ...]  # sqlfilters columns searched
    id_field: str = "id"


THIRDPARTY = ResolverSpec("thirdparty", Endpoint(method="GET", path="/thirdparties"), "name", ("town", "zip"),
                          "id,name,name_alias,town,zip,code_client,client,fournisseur,status", ("t.nom", "t.name_alias"))
PRODUCT = ResolverSpec("product", Endpoint(method="GET", path="/products"), "label", ("ref",),
                       "id,ref,label,price,barcode,status", ("t.label", "t.ref"))
SPECS = {"thirdparty": THIRDPARTY, "product": PRODUCT}
# GET /thirdparties 'mode' values (from the spec): 0 all, 1 customers only, 2 prospects, 3 neither, 4 suppliers.
THIRDPARTY_MODE = {"customer": 1, "supplier": 4, "any": 0}
