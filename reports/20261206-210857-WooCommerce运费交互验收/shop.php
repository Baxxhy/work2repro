<?php
// Exercise WooCommerce's real cart, taxes, coupon and shipping-method query.
$site = getenv('WOO_REPLAY_SITE');
if (!$site || !is_file($site . '/wp-load.php')) { throw new RuntimeException('Missing staged WordPress site'); }
$_SERVER['HTTP_HOST'] = 'localhost';
$_SERVER['REQUEST_URI'] = '/';
define('WP_HTTP_BLOCK_EXTERNAL', true);
define('DISABLE_WP_CRON', true);
if ($argv[1] === 'install') {
    define('WP_INSTALLING', true);
}
require $site . '/wp-load.php';

if ($argv[1] === 'install') {
    require_once ABSPATH . 'wp-admin/includes/upgrade.php';
    require_once ABSPATH . 'wp-admin/includes/plugin.php';
    wp_install('Checkout rule replay', 'fixture-admin', 'fixture-admin@example.invalid', false);
    $result = activate_plugin('woocommerce/woocommerce.php');
    if (is_wp_error($result)) { throw new RuntimeException($result->get_error_message()); }
    exit;
}

update_option('woocommerce_default_country', 'GB');
update_option('woocommerce_currency', 'USD');
update_option('woocommerce_calc_taxes', 'yes');
update_option('woocommerce_prices_include_tax', 'yes');
update_option('woocommerce_tax_based_on', 'base');
update_option('woocommerce_default_customer_address', 'base');
update_option('woocommerce_enable_coupons', 'yes');
if (!WC_Tax::get_rates()) {
    WC_Tax::_insert_tax_rate([
        'tax_rate_country' => 'GB', 'tax_rate' => '20', 'tax_rate_name' => 'fixture VAT',
        'tax_rate_priority' => 1, 'tax_rate_shipping' => 0,
    ]);
}

$zone = new WC_Shipping_Zone(0);
$instance = $zone->add_shipping_method('free_shipping');
$method_option = "woocommerce_free_shipping_{$instance}_settings";
$products = [];
foreach (['low' => 12, 'high' => 18] as $label => $gross) {
    $product = new WC_Product_Simple();
    $product->set_name("Fixture {$label}");
    $product->set_status('publish');
    $product->set_regular_price((string) $gross);
    $product->set_tax_status('taxable');
    $products[$label] = $product->save();
}
$coupon_code = 'ordinary-' . uniqid();
$coupon = new WC_Coupon();
$coupon->set_code($coupon_code);
$coupon->set_amount(2.4);
$coupon->set_discount_type('fixed_cart');
$coupon->save();
WC()->initialize_session();
WC()->customer = new WC_Customer(0, true);
WC()->customer->set_shipping_country('GB');

foreach ($products as $subtotal => $product_id) {
    foreach (['exclusive' => 'excl', 'inclusive' => 'incl'] as $display => $option) {
        update_option('woocommerce_tax_display_cart', $option);
        foreach ([false, true] as $before) {
            update_option($method_option, ['enabled' => 'yes', 'title' => 'Free shipping', 'requires' => 'min_amount',
                                           'min_amount' => '12', 'ignore_discounts' => $before ? 'yes' : 'no']);
            foreach ([false, true] as $with_coupon) {
                WC()->cart = new WC_Cart();
                WC()->cart->empty_cart(true);
                if (!WC()->cart->add_to_cart($product_id, 1)) { throw new RuntimeException('Could not add product'); }
                if ($with_coupon && !WC()->cart->apply_coupon($coupon_code)) { throw new RuntimeException('Coupon failed'); }
                WC()->cart->calculate_totals();
                $cart = WC()->cart;
                $money = [$cart->get_displayed_subtotal(), $cart->get_discount_total(), $cart->get_discount_tax()];
                fputcsv(STDERR, [$subtotal, $display, (int) $before, (int) $with_coupon, ...$money]);
                $method = new WC_Shipping_Free_Shipping($instance);
                fputcsv(STDOUT, [$subtotal, $display, (int) $before, (int) $with_coupon, (int) $method->is_available([])]);
            }
        }
    }
}
