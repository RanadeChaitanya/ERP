<?php
/* Voice assistant: shows the voice panel (a separate service that talks to Dolibarr through its REST API with the speaker's own key)
 * in a drawer on every page and as a Voice menu page. This module reads and writes nothing in Dolibarr's data itself. */
include_once DOL_DOCUMENT_ROOT.'/core/modules/DolibarrModules.class.php';

class modVoice extends DolibarrModules
{
	public function __construct($db)
	{
		$this->db = $db;
		$this->numero = 500100;
		$this->rights_class = 'voice';
		$this->family = 'technic';
		$this->module_position = '90';
		$this->name = preg_replace('/^mod/i', '', get_class($this));
		$this->description = 'Voice assistant: talk to Dolibarr to look things up and prepare quotes, orders, invoices and payments. Every change is shown first and done only when you press Confirm.';
		$this->descriptionlong = 'The assistant itself runs as a separate service (default port 8000) and works as the signed-in user, with that user\'s own rights.';
		$this->editor_name = 'Voice layer';
		$this->version = '1.0';
		$this->const_name = 'MAIN_MODULE_'.strtoupper($this->name);
		$this->picto = 'generic';
		$this->module_parts = array(
			'js' => array('/voice/js/voice.js'),
			'css' => array('/voice/css/voice.css'),
		);
		$this->dirs = array();
		$this->depends = array();
		$this->requiredby = array();
		$this->langfiles = array();
		$this->const = array();
		$this->boxes = array();
		$this->rights = array();
		$this->menu = array();
		$this->menu[0] = array(
			'fk_menu' => '', 'type' => 'top', 'titre' => 'Voice', 'prefix' => '', 'mainmenu' => 'voice', 'leftmenu' => '',
			'url' => '/voice/index.php', 'langs' => '', 'position' => 900, 'enabled' => 'isModEnabled("voice")', 'perms' => '1', 'target' => '', 'user' => 2,
		);
	}

	public function init($options = '')
	{
		return $this->_init(array(), $options);
	}

	public function remove($options = '')
	{
		return $this->_remove(array(), $options);
	}
}
