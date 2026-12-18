<?php
// Switches the Voice module on in the DEMO database only (the old hand-made "Voice" menu entry is removed first, the module brings its own).
// Run by scripts/seed_demo_data.py after the module files are copied into htdocs/custom/voice (scripts/install_dolibarr_module.py).
if (PHP_SAPI !== 'cli') { exit(1); }
define('NOSESSION', 1);
chdir('D:/ERP/dolibarr-src/htdocs');
require 'master.inc.php';
if ($conf->db->name !== 'dolibarr_test') { fwrite(STDERR, "refusing: connected to '".$conf->db->name."'\n"); exit(1); }
require_once DOL_DOCUMENT_ROOT.'/core/lib/admin.lib.php';
require_once DOL_DOCUMENT_ROOT.'/user/class/user.class.php';
$user = new User($db);
$user->fetch(1);
$db->query("DELETE FROM ".MAIN_DB_PREFIX."menu WHERE type='top' AND mainmenu='voice' AND (module IS NULL OR module='')");
$res = activateModule('modVoice');
if (!empty($res['errors'])) { fwrite(STDERR, "failed: ".implode('; ', (array) $res['errors'])."\n"); exit(1); }
print "Voice module enabled in ".$conf->db->name."\n";
