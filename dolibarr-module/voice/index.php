<?php
/* The Voice menu page: the assistant at full size inside Dolibarr's own frame. */
$res = 0;
if (!$res && file_exists('../main.inc.php')) { $res = @include '../main.inc.php'; }
if (!$res && file_exists('../../main.inc.php')) { $res = @include '../../main.inc.php'; }
if (!$res) { die('Include of main fails'); }

llxHeader('', 'Voice assistant');
print '<script>window.VOICE_FULLPAGE = true;</script>';
print '<iframe id="voice-full" title="Voice assistant" allow="microphone; autoplay" src="about:blank" style="width:100%;height:calc(100vh - 150px);min-height:480px;border:1px solid #888;border-radius:6px"></iframe>';
print '<script>document.getElementById("voice-full").src = location.protocol + "//" + location.hostname + ":8000/";</script>';
llxFooter();
$db->close();
