<?php
// Enables Dolibarr's Accounting module. Default target is the THROWAWAY database; pass `dolibarr` to target the real one. Run by scripts/make_test_instance.py.
// php -d include_path="D:/ERP/dolibarr-test/inc;.;C:/xampp/php/PEAR" scripts/enable_accounting_test.php
if (PHP_SAPI !== 'cli') { exit(1); }
define('NOSESSION', 1);
chdir('D:/ERP/dolibarr-src/htdocs');
require 'master.inc.php';
$target = $argv[1] ?? 'dolibarr_test';
if ($conf->db->name !== $target) { fwrite(STDERR, "refusing: connected to '".$conf->db->name."'\n"); exit(1); }
require_once DOL_DOCUMENT_ROOT.'/core/lib/admin.lib.php';
require_once DOL_DOCUMENT_ROOT.'/user/class/user.class.php';
$user = new User($db);
$user->fetch(1);
$res = activateModule('modAccounting');
if (!empty($res['errors'])) { fwrite(STDERR, implode("\n", $res['errors'])."\n"); exit(1); }
print "Accounting module enabled on ".$conf->db->name."\n";
