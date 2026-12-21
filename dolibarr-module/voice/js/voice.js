/* A voice button on every Dolibarr page that opens the assistant in a drawer. The assistant is a separate service; this file only
 * frames it and, when asked, shows a record. It accepts a request to move only from that service's own frame, and only to a record page. */
(function () {
  if (window.top !== window || window.VOICE_FULLPAGE || /[?&]optioncss=print/.test(location.search)) return;
  var script = document.currentScript;
  var root = script ? new URL(script.src).pathname.split('/custom/')[0] : '';
  var panel = location.protocol + '//' + location.hostname + ':8000/';
  var panelOrigin = new URL(panel).origin;
  var ALLOWED = /^\/(commande|comm\/propal|compta\/facture|societe|product|contact|comm\/action|product\/stock|compta\/bank|fourn\/commande)\/card\.php\?(id|socid)=\d+(&action=presend&mode=init)?$/;
  // screens the assistant may open: lists and new-record forms, no record ids and no actions
  var SCREENS = /^\/(index\.php|societe\/list\.php\?type=c|societe\/card\.php\?action=create&type=c|product\/list\.php|product\/stock\/(list|movement_list)\.php|comm\/propal\/(list\.php|card\.php\?action=create)|commande\/(list\.php|card\.php\?action=create)|compta\/facture\/(list\.php(\?search_status=1)?|card\.php\?action=create)|compta\/bank\/(list|transfer)\.php|comm\/action\/index\.php)$/;
  var fab, drawer, frame;

  function setOpen(open) {
    drawer.classList.toggle('open', open);
    document.body.classList.toggle('voice-open', open); // pushes the page left so nothing sits under the drawer
    fab.hidden = open;
    sessionStorage.setItem('voice-open', open ? '1' : '0');
    if (open && !frame.getAttribute('src')) frame.setAttribute('src', panel);
  }

  function build() {
    fab = document.createElement('button');
    fab.id = 'voice-fab';
    fab.type = 'button';
    fab.title = 'Voice assistant (Alt+V)';
    fab.setAttribute('aria-label', 'Open the voice assistant');
    fab.innerHTML = '<svg viewBox="0 0 24 24" width="26" height="26" aria-hidden="true"><path fill="currentColor" d="M12 15a3 3 0 0 0 3-3V6a3 3 0 0 0-6 0v6a3 3 0 0 0 3 3Zm5-3a5 5 0 0 1-10 0H5a7 7 0 0 0 6 6.92V22h2v-3.08A7 7 0 0 0 19 12h-2Z"/></svg>';
    drawer = document.createElement('aside');
    drawer.id = 'voice-drawer';
    drawer.setAttribute('aria-label', 'Voice assistant');
    drawer.innerHTML = '<header><span>Voice assistant</span><button type="button" aria-label="Close the voice assistant">Close</button></header>';
    frame = document.createElement('iframe');
    frame.title = 'Voice assistant';
    frame.setAttribute('allow', 'microphone; autoplay');
    drawer.appendChild(frame);
    document.body.appendChild(drawer);
    document.body.appendChild(fab);
    fab.addEventListener('click', function () { setOpen(true); });
    drawer.querySelector('button').addEventListener('click', function () { setOpen(false); });
    document.addEventListener('keydown', function (e) {
      if (e.altKey && (e.key === 'v' || e.key === 'V')) { e.preventDefault(); setOpen(!drawer.classList.contains('open')); }
    });
    setOpen(sessionStorage.getItem('voice-open') === '1');
  }

  window.addEventListener('message', function (e) {
    if (!frame || e.origin !== panelOrigin || e.source !== frame.contentWindow) return;
    var d = e.data || {};
    if (d.type !== 'voice-open' || typeof d.path !== 'string' || !(ALLOWED.test(d.path) || SCREENS.test(d.path))) return;
    var target = root + d.path;
    if (location.pathname + location.search === target) location.reload();
    else location.href = target;
  });

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', build);
  else build();
})();
