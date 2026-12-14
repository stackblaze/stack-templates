<?php
// Demo content for screenshots: an invented community-garden network with
// four sites on Twenty Twenty-Five (the seed switches them from WordPress
// 7.2's default theme, Ipsum, for Twenty Twenty-Five's bundled photos).
// Images are Twenty Twenty-Five's own bundled photos (GPL, shipped in core).
// No mail is sent while seeding.
// Usage, in the app pod as www-data:
//   setpriv --reuid=www-data --regid=www-data --init-groups php seed-wordpress-multisite-demo.php
$_SERVER['HTTP_HOST'] = trim(file_get_contents('/var/www/html/.stackblaze-network'));
$_SERVER['HTTPS'] = 'on';
$_SERVER['REQUEST_URI'] = '/';
define('WP_USE_THEMES', false);
require '/var/www/html/wp-load.php';
require_once ABSPATH . 'wp-admin/includes/image.php';
require_once ABSPATH . 'wp-admin/includes/file.php';
require_once ABSPATH . 'wp-admin/includes/media.php';
require_once ABSPATH . 'wp-admin/includes/user.php';
require_once ABSPATH . 'wp-admin/includes/ms.php';
wp_set_current_user(1);
add_filter('pre_wp_mail', '__return_false');
// WordPress 7.2's default theme is Ipsum; the demo sites use Twenty Twenty-Five
// for its bundled photos.
$img = WP_CONTENT_DIR . '/themes/twentytwentyfive/assets/images/';
$domain = $_SERVER['HTTP_HOST'];

function attach($file, $alt) {
    $tmp = wp_tempnam($file); copy($file, $tmp);
    $id = media_handle_sideload(array('name' => basename($file), 'tmp_name' => $tmp), 0);
    if (is_wp_error($id)) { echo 'media error: ' . $id->get_error_message() . "\n"; return 0; }
    update_post_meta($id, '_wp_attachment_image_alt', $alt);
    return $id;
}
function para($t) { return "<!-- wp:paragraph -->\n<p>$t</p>\n<!-- /wp:paragraph -->\n\n"; }
// Empties the current site, then gives it a title, a cover front page and posts.
function build_site($title, $tagline, $hero, $heading, $posts) {
    global $img;
    switch_theme('twentytwentyfive');
    foreach (get_posts(array('post_type' => array('post', 'page', 'attachment'), 'numberposts' => -1, 'post_status' => 'any')) as $p) {
        $p->post_type === 'attachment' ? wp_delete_attachment($p->ID, true) : wp_delete_post($p->ID, true);
    }
    update_option('blogname', $title);
    update_option('blogdescription', $tagline);
    foreach ($posts as $i => $p) {
        list($ptitle, $file, $body) = $p;
        $mid = attach($img . $file, $ptitle);
        $date = gmdate('Y-m-d H:i:s', time() - (2 + $i * 4) * 86400);
        $id = wp_insert_post(array('post_title' => $ptitle, 'post_content' => para($body), 'post_status' => 'publish', 'post_author' => 1,
            'post_date_gmt' => $date, 'post_date' => get_date_from_gmt($date)));
        if ($mid) set_post_thumbnail($id, $mid);
    }
    $hid = attach($img . $hero, $title);
    $hurl = wp_get_attachment_image_url($hid, 'full');
    $front = <<<HTML
<!-- wp:cover {"url":"$hurl","id":$hid,"dimRatio":40,"minHeight":460,"align":"full","layout":{"type":"constrained"}} -->
<div class="wp-block-cover alignfull" style="min-height:460px"><span aria-hidden="true" class="wp-block-cover__background has-background-dim-40 has-background-dim"></span><img class="wp-block-cover__image-background wp-image-$hid" alt="" src="$hurl" data-object-fit="cover"/><div class="wp-block-cover__inner-container"><!-- wp:heading {"textAlign":"center","level":1,"fontSize":"xx-large"} -->
<h1 class="wp-block-heading has-text-align-center has-xx-large-font-size">$heading</h1>
<!-- /wp:heading -->

<!-- wp:paragraph {"align":"center","fontSize":"large"} -->
<p class="has-text-align-center has-large-font-size">$tagline</p>
<!-- /wp:paragraph --></div></div>
<!-- /wp:cover -->

<!-- wp:group {"align":"wide","layout":{"type":"constrained","contentSize":"1200px"}} -->
<div class="wp-block-group alignwide"><!-- wp:query {"queryId":1,"query":{"perPage":3,"postType":"post","order":"desc","orderBy":"date","inherit":false},"align":"wide"} -->
<div class="wp-block-query alignwide"><!-- wp:post-template {"layout":{"type":"grid","columnCount":3}} -->
<!-- wp:post-featured-image {"isLink":true,"aspectRatio":"3/2"} /-->
<!-- wp:post-title {"isLink":true,"fontSize":"large"} /-->
<!-- wp:post-date {"fontSize":"small"} /-->
<!-- /wp:post-template --></div>
<!-- /wp:query --></div>
<!-- /wp:group -->
HTML;
    $home = wp_insert_post(array('post_title' => 'Home', 'post_content' => $front, 'post_status' => 'publish', 'post_type' => 'page'));
    update_post_meta($home, '_wp_page_template', 'page-no-title');
    update_option('show_on_front', 'page');
    update_option('page_on_front', $home);
    wp_delete_term(1, 'category');
    echo "site: $title\n";
}

// Network: drop QA sites and users, name the network.
foreach (get_sites(array('number' => 0)) as $s) {
    if ((int) $s->blog_id !== 1) wp_delete_site($s->blog_id);
}
foreach (get_users(array('blog_id' => 0, 'exclude' => array(1))) as $u) wpmu_delete_user($u->ID);
update_network_option(1, 'site_name', 'Fernhill Gardens');
wp_update_user(array('ID' => 1, 'first_name' => 'Mara', 'last_name' => 'Ellis', 'display_name' => 'Mara Ellis'));
update_user_meta(1, 'show_welcome_panel', 0);

$sites = array(
    array('', 'Fernhill Gardens', 'Four gardens, one community', 'flower-meadow-square.webp', 'Four gardens, one community', array(
        array('Welcome to the Fernhill network', 'botany-flowers.webp', 'Each of our gardens now has its own site. Find the journal, the Saturday market, volunteer days and the children\'s garden in the menu.'),
        array('Spring open day dates', 'grid-flower-1.webp', 'All four gardens open their gates on the first Saturday of April, May and June.'),
        array('A new greenhouse for winter seedlings', 'malibu-plantlife.webp', 'Thanks to everyone who helped raise the frame. It will be heated by the end of the month.'),
    )),
    array('journal', 'Fernhill Garden Journal', 'Notes from a small community garden', 'delphinium-flowers.webp', 'From the journal', array(
        array('Planting delphiniums for a summer of blue', 'delphinium-flowers.webp', 'Rich soil, a sunny spot and stakes in early. Deadhead the first flush for a second show in September.'),
        array('Five sunflower varieties worth growing', 'category-sunflowers.webp', 'We trialled eleven sunflowers along the south fence. These five earned a place again next season.'),
        array('Why we leave the meadow unmown', 'flower-meadow-square.webp', 'The strip by the gate is a meadow now, and it flowers from May to October.'),
    )),
    array('market', 'Saturday Plant Market', 'Seedlings, cuttings and houseplants every Saturday', 'category-anthuriums.webp', 'Fresh from the potting shed', array(
        array('This week: anthuriums and cactus', 'category-cactus.webp', 'Thirty small cacti and a dozen anthuriums ready for new homes. Bring your own pots if you can.'),
        array('Red hibiscus back in stock', 'red-hibiscus-closeup.webp', 'The greenhouse hibiscus gave us twenty healthy cuttings, now rooted and potted up.'),
        array('Seed swap table', 'northern-buttercups-flowers.webp', 'Leave a packet, take a packet. Labels and pens are on the table by the gate.'),
    )),
    array('volunteers', 'Volunteer Corner', 'Rotas, workdays and tools', 'malibu-plantlife.webp', 'Lend a hand this season', array(
        array('Saturday workday rota', 'grid-flower-2.webp', 'Sign up for a morning slot. We start at nine with tea and finish by noon.'),
        array('Tool shed tidy-up', 'botany-flowers-closeup.webp', 'Every tool now has a hook. Please put them back where you found them.'),
        array('Pond clearing in October', 'marshland-birds-square.webp', 'Waders provided. We work carefully around the frogs and newts.'),
    )),
);
foreach ($sites as $s) {
    list($path, $title, $tagline, $hero, $heading, $posts) = $s;
    $id = 1;
    if ($path !== '') {
        $id = wp_insert_site(array('domain' => $domain, 'path' => "/$path/", 'title' => $title, 'user_id' => 1));
        if (is_wp_error($id)) { echo "site error: " . $id->get_error_message() . "\n"; continue; }
    }
    switch_to_blog($id);
    build_site($title, $tagline, $hero, $heading, $posts);
    restore_current_blog();
}
echo "seeded\n";
