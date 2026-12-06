<?php
// Execute the exact historical shipping class. Only the WordPress and cart boundaries are fixtures.
define('ABSPATH', __DIR__ . '/');
class WC_Shipping_Method { public $id = 'free_shipping'; }
function WC() { return $GLOBALS['woocommerce_fixture']; }
function wc_get_price_decimals() { return 2; }
function apply_filters($hook, $value) { return $value; }

final class CartObservation
{
    private $inclusive;
    private $coupon;
    private $net;
    public function __construct($inclusive, $coupon, $net)
    {
        $this->inclusive = $inclusive;
        $this->coupon = $coupon;
        $this->net = $net;
    }
    public function get_displayed_subtotal() { return $this->net * ($this->inclusive ? 1.2 : 1); }
    public function display_prices_including_tax() { return $this->inclusive; }
    public function get_discount_total() { return $this->coupon ? 2 : 0; }
    public function get_discount_tax() { return $this->coupon ? 0.4 : 0; }
}

require $argv[2];
require $argv[1];
$target = new ReflectionClass(WC_Shipping_Free_Shipping::class);
$method = $target->newInstanceWithoutConstructor();
$method->requires = 'min_amount';
$method->min_amount = '12';
foreach (['low' => 10, 'high' => 15] as $subtotal => $net) {
    foreach (['exclusive' => false, 'inclusive' => true] as $tax => $inclusive) {
        foreach ([false, true] as $before) {
            foreach ([false, true] as $coupon) {
                $GLOBALS['woocommerce_fixture'] = (object) ['cart' => new CartObservation($inclusive, $coupon, $net)];
                $method->ignore_discounts = $before ? 'yes' : 'no';
                fputcsv(STDOUT, [$subtotal, $tax, (int) $before, (int) $coupon, (int) $method->is_available([])]);
            }
        }
    }
}
