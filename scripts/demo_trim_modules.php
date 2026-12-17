<?php
// Leaves only the sales-flow MVP modules on. Default target is the THROWAWAY demo database (run by scripts/seed_demo_data.py).
if (PHP_SAPI !== 'cli') { exit(1); }
define('NOSESSION', 1);
chdir('D:/ERP/dolibarr-src/htdocs');
require 'master.inc.php';
$target = $argv[1] ?? 'dolibarr_test';  // pass `dolibarr` to trim the main instance (back it up first)
if ($conf->db->name !== $target || ($target === 'dolibarr_test' && getDolGlobalString('VOICE_DEMO_DB') !== '1')) { fwrite(STDERR, "refusing: connected to '".$conf->db->name."'\n"); exit(1); }
require_once DOL_DOCUMENT_ROOT.'/core/lib/admin.lib.php';
require_once DOL_DOCUMENT_ROOT.'/user/class/user.class.php';
$user = new User($db);
$user->fetch(1);
$off = ['Accounting', 'Adherent', 'BarCode', 'Bom', 'Bookmark', 'Categorie', 'Contrat', 'Cron', 'Don', 'ECM', 'Expedition', 'ExpenseReport', 'Export',
    'Ficheinter', 'Fournisseur', 'Holiday', 'HRM', 'Import', 'Incoterm', 'KnowledgeManagement', 'Loan', 'Margin', 'Mrp', 'MultiCurrency', 'Notification',
    'PaymentByBankTransfer', 'Projet', 'Reception', 'Recruitment', 'Resource', 'Salaries', 'SocialNetworks', 'SupplierProposal', 'Tax', 'Ticket',
    'Variants', 'Workflow', 'Workstation'];
foreach ($off as $name) {
    if (!file_exists(DOL_DOCUMENT_ROOT.'/core/modules/mod'.$name.'.class.php')) { fwrite(STDERR, "no such module $name\n"); exit(1); }
    $error = unActivateModule('mod'.$name);
    if ($error) { fwrite(STDERR, "$name: $error\n"); exit(1); }
}
print count($off)." modules off in ".$conf->db->name."\n";
