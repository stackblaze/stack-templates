<?php
// Demo content for screenshots: an invented plant shop with a few orders.
// Images are Twenty Twenty-Five's own bundled photos (GPL, shipped in core).
// Customers are invented; no mail is sent while seeding.
// Usage, in the app pod as www-data:
//   setpriv --reuid=www-data --regid=www-data --init-groups php seed-woocommerce-demo.php
// It also launches the store (Coming soon off) so the shop renders for visitors.
$_SERVER['HTTP_HOST'] = parse_url(getenv('WORDPRESS_SITE_URL'), PHP_URL_HOST);
$_SERVER['HTTPS'] = 'on';
define('WP_USE_THEMES', false);
require '/var/www/html/wp-load.php';
require_once ABSPATH . 'wp-admin/includes/image.php';
require_once ABSPATH . 'wp-admin/includes/file.php';
require_once ABSPATH . 'wp-admin/includes/media.php';
wp_set_current_user(1);
add_filter('pre_wp_mail', '__return_false');

update_option('blogname', 'Fernhill Plant Co.');
update_option('blogdescription', 'Houseplants, seeds and perennials from a small nursery');
update_option('woocommerce_coming_soon', 'no');
update_option('woocommerce_currency', 'USD');
update_option('woocommerce_store_address', '12 Orchard Lane');
update_option('woocommerce_store_city', 'Portland');
update_option('woocommerce_default_country', 'US:OR');
update_option('woocommerce_store_postcode', '97201');
update_option('woocommerce_cod_settings', array('enabled' => 'yes', 'title' => 'Pay on pickup', 'description' => 'Pay when you collect your order at the nursery.'));
update_option('woocommerce_onboarding_profile', array('completed' => true));
wp_update_user(array('ID' => 1, 'first_name' => 'Mara', 'last_name' => 'Ellis', 'display_name' => 'Mara Ellis'));

// Drop earlier content: sample post/page, QA products and orders.
foreach (get_posts(array('post_type' => array('post', 'product'), 'numberposts' => -1, 'post_status' => 'any')) as $p) wp_delete_post($p->ID, true);
foreach (wc_get_orders(array('limit' => -1)) as $o) $o->delete(true);
foreach (get_posts(array('post_type' => 'attachment', 'numberposts' => -1, 'post_status' => 'any')) as $p) wp_delete_attachment($p->ID, true);
foreach (get_users(array('login__in' => array('qa-mail'))) as $u) { require_once ABSPATH . 'wp-admin/includes/user.php'; wp_delete_user($u->ID, 1); }
wp_delete_post(2, true); // "Sample Page"

$img = get_template_directory() . '/assets/images/';
function attach($file, $alt) {
    $tmp = wp_tempnam($file); copy($file, $tmp);
    $id = media_handle_sideload(array('name' => basename($file), 'tmp_name' => $tmp), 0);
    if (is_wp_error($id)) { echo 'media error: ' . $id->get_error_message() . "\n"; return 0; }
    update_post_meta($id, '_wp_attachment_image_alt', $alt);
    return $id;
}
function category($name) {
    $t = term_exists($name, 'product_cat') ?: wp_insert_term($name, 'product_cat');
    return (int) (is_array($t) ? $t['term_id'] : $t);
}

$products = array(
    array('Anthurium Red Bloom', 'category-anthuriums.webp', '34.00', null, 'Houseplants', 14, 'Glossy heart-shaped blooms that last for weeks. Bright, indirect light and a weekly drink.'),
    array('Desert Cactus Trio', 'category-cactus.webp', '28.00', '24.00', 'Houseplants', 22, 'Three slow-growing cacti in a shallow clay dish. Water once a month.'),
    array('Giant Sunflower Seeds', 'category-sunflowers.webp', '6.50', null, 'Seeds', 120, 'Thirty seeds of a tall, single-headed variety. Sow outdoors after the last frost.'),
    array('Delphinium Blue Spire', 'delphinium-flowers.webp', '18.00', null, 'Perennials', 9, 'Tall blue spikes for the back of the border. Stake in spring.'),
    array('Red Hibiscus', 'red-hibiscus-closeup.webp', '42.00', null, 'Houseplants', 6, 'Large tropical flowers from spring to autumn in a sunny window.'),
    array('Bellflower Campanula', 'campanula-alliariifolia-flower.webp', '12.00', null, 'Perennials', 31, 'Nodding white bells on arching stems. Happy in part shade.'),
    array('Northern Buttercup Mix', 'northern-buttercups-flowers.webp', '5.00', null, 'Seeds', 80, 'A cheerful yellow mix for meadows and wild corners.'),
    array('Wildflower Meadow Blend', 'flower-meadow-square.webp', '9.00', '7.50', 'Seeds', 64, 'Native annuals and perennials for bees and butterflies. Covers 10 m².'),
);
$ids = array();
foreach ($products as $i => $p) {
    list($name, $file, $price, $sale, $cat, $stock, $desc) = $p;
    $prod = new WC_Product_Simple();
    $prod->set_name($name);
    $prod->set_regular_price($price);
    if ($sale) $prod->set_sale_price($sale);
    $prod->set_short_description($desc);
    $prod->set_description($desc);
    $prod->set_manage_stock(true);
    $prod->set_stock_quantity($stock);
    $prod->set_category_ids(array(category($cat)));
    $prod->set_image_id(attach($img . $file, $name));
    $prod->set_menu_order($i);
    $prod->set_featured($i < 3);
    $ids[$name] = $prod->save();
    echo "product: $name\n";
}

$customers = array(
    array('Priya', 'Natarajan', 'Seattle', 'WA', '98101'),
    array('Tomás', 'Ferreira', 'Eugene', 'OR', '97401'),
    array('Hannah', 'Okafor', 'Boise', 'ID', '83702'),
    array('Lena', 'Vogt', 'Portland', 'OR', '97205'),
    array('Sam', 'Whitfield', 'Spokane', 'WA', '99201'),
    array('Aiko', 'Mori', 'Salem', 'OR', '97301'),
);
$orders = array(
    array(0, array('Anthurium Red Bloom' => 1, 'Giant Sunflower Seeds' => 2), 'processing', 2),
    array(1, array('Desert Cactus Trio' => 1), 'completed', 26),
    array(2, array('Delphinium Blue Spire' => 3, 'Bellflower Campanula' => 2), 'processing', 5),
    array(3, array('Wildflower Meadow Blend' => 4), 'completed', 49),
    array(4, array('Red Hibiscus' => 1, 'Northern Buttercup Mix' => 1), 'on-hold', 9),
    array(5, array('Giant Sunflower Seeds' => 3, 'Wildflower Meadow Blend' => 1), 'completed', 74),
);
foreach ($orders as $o) {
    list($c, $items, $status, $hoursAgo) = $o;
    list($first, $last, $city, $state, $zip) = $customers[$c];
    $order = wc_create_order();
    foreach ($items as $name => $qty) $order->add_product(wc_get_product($ids[$name]), $qty);
    $addr = array('first_name' => $first, 'last_name' => $last, 'email' => strtolower(remove_accents($first)) . '@example.com',
                  'address_1' => '1 Example St', 'city' => $city, 'state' => $state, 'postcode' => $zip, 'country' => 'US');
    $order->set_address($addr, 'billing');
    $order->set_address($addr, 'shipping');
    $order->set_payment_method('cod');
    $order->set_payment_method_title('Pay on pickup');
    $order->set_date_created(time() - $hoursAgo * 3600);
    $order->calculate_totals();
    $order->set_status($status);
    $order->save();
    echo "order: $first $last $status\n";
}
echo "seeded\n";
