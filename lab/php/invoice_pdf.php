<?php
// Read-only: render the invoice PDF of an order (argv[1]) to stdout.
// The webservice has no PDF endpoint, so checks.py uses this to inspect
// what a guest's invoice actually shows (GSTIN, tax split).
define('_PS_ADMIN_DIR_', true);
$_SERVER['REQUEST_METHOD'] = 'GET';
$_SERVER['HTTP_HOST'] = 'localhost';
require '/home/qloapps/www/QloApps/config/config.inc.php';
$ctx = Context::getContext();
$ctx->employee = new Employee(1);
$order = new Order((int) $argv[1]);
$invoices = $order->getInvoicesCollection();
if (!count($invoices)) { fwrite(STDERR, "no invoice for order\n"); exit(2); }
$pdf = new PDF($invoices, PDF::TEMPLATE_INVOICE, $ctx->smarty);
echo $pdf->render('S');
