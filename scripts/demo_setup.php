<?php
// Demo users, rights, groups and customers, using Dolibarr's own classes (the REST API cannot grant rights).
// Run by scripts/seed_demo_data.py. Refuses any database other than the marked demo database.
if (PHP_SAPI !== 'cli') { exit(1); }
define('NOSESSION', 1);
chdir('D:/ERP/dolibarr-src/htdocs');
require 'master.inc.php';
function fail($m) { fwrite(STDERR, $m."\n"); exit(1); }
if ($conf->db->name !== 'dolibarr_test' || getDolGlobalString('VOICE_DEMO_DB') !== '1') { fail("refusing: '".$conf->db->name."' is not the marked demo database"); }
require_once DOL_DOCUMENT_ROOT.'/core/lib/admin.lib.php';
require_once DOL_DOCUMENT_ROOT.'/user/class/user.class.php';
require_once DOL_DOCUMENT_ROOT.'/user/class/usergroup.class.php';
require_once DOL_DOCUMENT_ROOT.'/societe/class/societe.class.php';
$user = new User($db);
$user->fetch(1);
dolibarr_set_const($db, 'API_ENABLE_LOGIN_API', '1', 'chaine', 0, 'voice demo', $conf->entity);

$base = ['user.self.creer', 'societe.lire', 'societe.client.voir', 'societe.contact.lire', 'produit.lire', 'stock.lire', 'stock.mouvement.lire',
    'commande.lire', 'agenda.myactions.read', 'projet.lire'];
$sales = ['societe.contact.creer', 'commande.creer', 'commande.order_advance.validate', 'propal.lire', 'propal.creer', 'facture.lire',
    'agenda.myactions.create', 'projet.creer', 'fournisseur.commande.lire',
    // "undo" deletes the user's own fresh draft with their own key, so Dolibarr requires delete rights
    'societe.creer', 'produit.creer', 'propal.propal_advance.validate', 'propal.propal_advance.close',
    'societe.supprimer', 'produit.supprimer', 'societe.contact.supprimer', 'commande.supprimer', 'propal.supprimer', 'agenda.myactions.delete', 'projet.supprimer'];
$accounts = ['propal.lire', 'facture.lire', 'facture.creer', 'facture.paiement', 'banque.lire', 'agenda.myactions.create',
    'fournisseur.commande.lire', 'fournisseur.commande.creer',
    'agenda.myactions.delete', 'facture.supprimer', 'fournisseur.commande.supprimer'];
$roles = [
    'demo_sales' => ['voice-sales', array_merge($base, $sales)],
    'demo_warehouse' => ['voice-warehouse', array_merge($base, ['agenda.myactions.create'])],
    'demo_accountant' => ['voice-accountant', array_merge($base, $accounts)],
    'demo_admin' => ['voice-admin', array_merge($base, $sales, $accounts)],
    'demo_release' => ['voice-release-manager', ['user.self.creer']],
    'demo_norights' => ['voice-sales', ['user.self.creer']],
];
$passwords = json_decode(getenv('VOICE_DEMO_PASSWORDS'), true) ?: fail('no passwords given');

function rightId($db, $name) {
    $p = explode('.', $name);
    if ($p[0] === 'propal') { $p[0] = 'propale'; }  // the rights table stores the module as 'propale'
    $sql = "SELECT id FROM ".MAIN_DB_PREFIX."rights_def WHERE module='".$db->escape($p[0])."' AND perms='".$db->escape($p[1])."'";
    $sql .= isset($p[2]) ? " AND subperms='".$db->escape($p[2])."'" : " AND (subperms IS NULL OR subperms='')";
    $obj = $db->fetch_object($db->query($sql));
    return $obj ? (int) $obj->id : fail("unknown right $name");
}

foreach ($roles as $login => [$groupName, $rights]) {
    $group = new UserGroup($db);
    if ($group->fetch(0, $groupName) <= 0) {
        $group->name = $groupName;
        $group->entity = 1;
        if ($group->create() <= 0) { fail("group $groupName: ".$group->error); }
    }
    $u = new User($db);
    if ($u->fetch(0, $login) <= 0) {
        $u->login = $login;
        $u->lastname = ucfirst(substr($login, 5));
        $u->firstname = 'Demo';
        $u->entity = 1;
        if ($u->create($user) <= 0) { fail("user $login: ".$u->error); }
    }
    if (!is_string($u->setPassword($user, $passwords[$login]))) { fail("password for $login: ".$u->error); }
    foreach ($rights as $r) { $u->addrights(rightId($db, $r)); }
    if ($u->SetInGroup($group->id, 1) < 0) { fail("group membership $login: ".$u->error); }
}

// two similar names, so "Sharma" has to ask
foreach ([['Sharma Traders', 'Pune', '411002'], ['Sharma Trading Company', 'Nashik', '422001']] as [$name, $town, $zip]) {
    $s = new Societe($db);
    if ($s->fetch(0, $name) <= 0) {
        $s->name = $name;
        $s->client = 1;
        $s->town = $town;
        $s->zip = $zip;
        $s->country_id = 117;
        $s->code_client = -1;
        if ($s->create($user) <= 0) { fail("customer $name: ".$s->error.' '.implode(' ', $s->errors)); }
    }
}
print "demo users, rights and customers ready\n";
