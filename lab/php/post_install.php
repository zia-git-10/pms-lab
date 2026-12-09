<?php
// Runs inside the QloApps container (as the web user) after install.
// Idempotent: sets INR as default currency, Asia/Kolkata timezone, enables the
// webservice and creates/updates an API key (from env QLO_KEY) with every
// permission on every resource. Never prints the key.
define('_PS_ADMIN_DIR_', true);
$_SERVER['REQUEST_METHOD'] = 'GET';
$_SERVER['HTTP_HOST'] = 'localhost';
require '/home/qloapps/www/QloApps/config/config.inc.php';

$key = getenv('QLO_KEY');
if (!$key || strlen($key) != 32) { fwrite(STDERR, "QLO_KEY missing/invalid\n"); exit(1); }

// Currency: INR default
$idInr = (int) Currency::getIdByIsoCode('INR');
if (!$idInr) {
    $c = new Currency();
    $c->name = 'Indian Rupee'; $c->iso_code = 'INR'; $c->iso_code_num = '356';
    $c->sign = '₹'; $c->format = 1; $c->blank = 1; $c->decimals = 1; $c->conversion_rate = 1; $c->active = 1;
    $c->add(); $idInr = (int) $c->id;
}
Configuration::updateValue('PS_CURRENCY_DEFAULT', $idInr);
$cur = new Currency($idInr); $cur->conversion_rate = 1; $cur->active = 1; $cur->update();
Configuration::updateValue('PS_TIMEZONE', 'Asia/Kolkata');
Configuration::updateValue('PS_SHOP_NAME', 'Grandview Test');
Configuration::updateValue('PS_COUNTRY_DEFAULT', (int) Country::getByIso('IN'));

// Mail: never reach a real inbox from the lab. Send everything over SMTP to
// lab/mailcatcher.py on the docker host (env QLO_MAIL_HOST, port 1025).
$mailHost = getenv('QLO_MAIL_HOST');
if ($mailHost) {
    Configuration::updateValue('PS_MAIL_METHOD', 2);
    Configuration::updateValue('PS_MAIL_SERVER', $mailHost);
    Configuration::updateValue('PS_MAIL_SMTP_PORT', 1025);
    Configuration::updateValue('PS_MAIL_SMTP_ENCRYPTION', 'off');
    Configuration::updateValue('PS_MAIL_USER', '');
    Configuration::updateValue('PS_MAIL_PASSWD', '');
} else {
    Configuration::updateValue('PS_MAIL_METHOD', 3); // mail disabled
}

// Webservice on + friendly URLs/htaccess so /api/ works
Configuration::updateValue('PS_WEBSERVICE', 1);
Configuration::updateValue('PS_REWRITING_SETTINGS', 1);
Tools::generateHtaccess();

$id = (int) Db::getInstance()->getValue('SELECT id_webservice_account FROM `'._DB_PREFIX_.'webservice_account` WHERE `description`="kelly-lab"');
$wk = new WebserviceKey($id ?: null);
$wk->key = $key; $wk->description = 'kelly-lab'; $wk->active = 1;
$wk->class_name = 'WebserviceRequest';
$id ? $wk->update() : $wk->add();
$perms = array();
foreach (array_keys(WebserviceRequest::getResources()) as $r) {
    $perms[$r] = array('GET' => 1, 'PUT' => 1, 'POST' => 1, 'DELETE' => 1, 'HEAD' => 1);
}
WebserviceKey::setPermissionForAccount((int) $wk->id, $perms);
echo "post_install: currency INR id=$idInr, mail -> ".($mailHost ? "$mailHost:1025" : "off").", webservice on, key id={$wk->id} with ".count($perms)." resources\n";
