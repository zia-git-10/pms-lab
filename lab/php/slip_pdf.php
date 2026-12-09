<?php
// Read-only: render the credit slip PDF (order_slip id argv[1]) to stdout.
// Used by checks.py to confirm a credit slip created through the API is a
// real, printable refund document.
define('_PS_ADMIN_DIR_', true);
$_SERVER['REQUEST_METHOD'] = 'GET';
$_SERVER['HTTP_HOST'] = 'localhost';
require '/home/qloapps/www/QloApps/config/config.inc.php';
$ctx = Context::getContext();
$ctx->employee = new Employee(1);
$slip = new OrderSlip((int) $argv[1]);
if (!Validate::isLoadedObject($slip)) { fwrite(STDERR, "no such order slip\n"); exit(2); }
$pdf = new PDF($slip, PDF::TEMPLATE_ORDER_SLIP, $ctx->smarty);
echo $pdf->render('S');
