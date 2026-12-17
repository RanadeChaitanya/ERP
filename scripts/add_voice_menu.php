<?php
// Adds a "Voice" entry to Dolibarr's top menu that opens the voice panel. Run by scripts/seed_demo_data.py; pass `dolibarr`
// for the main instance. Remove it again under Home - Setup - Menus. The panel address is the second argument.
if (PHP_SAPI !== 'cli') { exit(1); }
define('NOSESSION', 1);
chdir('D:/ERP/dolibarr-src/htdocs');
require 'master.inc.php';
$target = $argv[1] ?? 'dolibarr_test';
if ($conf->db->name !== $target) { fwrite(STDERR, "refusing: connected to '".$conf->db->name."'\n"); exit(1); }
require_once DOL_DOCUMENT_ROOT.'/core/class/menubase.class.php';
require_once DOL_DOCUMENT_ROOT.'/user/class/user.class.php';
$user = new User($db);
$user->fetch(1);
$found = $db->fetch_object($db->query("SELECT rowid FROM ".MAIN_DB_PREFIX."menu WHERE type='top' AND mainmenu='voice'"));
if ($found) { print "the Voice menu is already there\n"; exit(0); }
$menu = new Menubase($db);
$menu->menu_handler = 'all';
$menu->type = 'top';
$menu->mainmenu = 'voice';
$menu->fk_menu = 0;
$menu->position = 900;
$menu->url = $argv[2] ?? 'http://localhost:8000/';
$menu->target = '_blank';
$menu->title = 'Voice';
$menu->perms = '1';
$menu->enabled = '1';
$menu->user = 2;
if ($menu->create($user) < 0) { fwrite(STDERR, $menu->error."\n"); exit(1); }
print "Voice menu added to ".$conf->db->name."\n";
