"""Voice roles are worked out from Dolibarr groups and rights, and only ever narrow."""

from dolibarr_mcp.config import Settings
from dolibarr_mcp.dolibarr import mappers
from dolibarr_mcp.security.roles import load_role_map, voice_roles

MAP = load_role_map(Settings(_env_file=None).role_map_file)


def who(groups, rights, admin="0"):
    tree: dict = {}
    for r in rights:
        node = tree
        *path, leaf = r.split(".")
        for p in path:
            node = node.setdefault(p, {})
        node[leaf] = 1
    return mappers.identity({"id": 1, "login": "u", "admin": admin, "rights": tree, "user_group_list": [{"name": g} for g in groups]})


def test_group_and_right_are_both_needed():
    assert voice_roles(who(["voice-sales"], ["societe.lire"]), MAP) == ("sales",)
    assert voice_roles(who(["voice-sales"], []), MAP) == ()  # group alone is not enough
    assert voice_roles(who([], ["societe.lire", "facture.lire"]), MAP) == ()  # rights alone give no voice role
    assert voice_roles(who(["other"], ["societe.lire"], admin="1"), MAP) == ()  # even a Dolibarr admin
    assert voice_roles(who(["voice-release-manager"], []), MAP) == ("release_manager",)


def test_rights_are_flattened_to_the_names_the_registry_uses():
    assert mappers._flatten({"commande": {"lire": 1, "order_advance": {"validate": 1}, "creer": 0}}) == {"commande.lire", "commande.order_advance.validate"}
