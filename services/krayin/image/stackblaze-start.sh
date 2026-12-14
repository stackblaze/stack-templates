#!/bin/bash
# Krayin CRM start for the StackBlaze catalog.
#
# 1. storage/ (uploads, attachments, the "installed" marker, sessions, logs)
#    lives on the volume at /data; the image's skeleton is copied in without
#    overwriting anything.
# 2. Mail: the Email add-on's SMTP_FROM may be "Name <address>"; Laravel wants
#    the parts apart. Its domain also names outgoing Message-IDs (MAIL_DOMAIN).
# 3. Wait for a real database login (the operator creates the user a few
#    seconds after the port opens).
# 4. Install only when the users table is missing: krayin-crm:install runs
#    migrate:fresh, which drops every table.
# 5. The seeder creates admin@example.com / admin123: give that account the
#    deploy's email and generated password while admin123 is still its
#    password, then record the installation the way upstream's installer
#    does (storage/installed + the core_config flag), which keeps the web
#    installer shut.
# 6. Cache the config with this environment, run the scheduler (inbound
#    email every 5 minutes, campaigns daily) as www-data, start Apache.
set -e
APP=/var/www/krayin
cd "$APP"
log() { echo "[stackblaze] $*"; }

mkdir -p /data/storage
if [ ! -L "$APP/storage" ]; then
  cp -an "$APP/storage/." /data/storage/
  rm -rf "$APP/storage"
  ln -s /data/storage "$APP/storage"
fi
mkdir -p storage/app/public storage/framework/cache/data storage/framework/sessions storage/framework/views storage/logs
chown www-data:www-data /data/storage

if [ -n "$SMTP_FROM" ]; then
  addr="$SMTP_FROM"; name=""
  case "$SMTP_FROM" in
    *'<'*'>'*)
      addr="${SMTP_FROM##*<}"; addr="${addr%%>*}"
      name="${SMTP_FROM%%<*}"; name="${name//\"/}"
      name="$(echo "$name" | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')" ;;
  esac
  export MAIL_FROM_ADDRESS="$(echo "$addr" | tr -d '[:space:]')"
  export MAIL_FROM_NAME="${name:-Krayin CRM}"
  export MAIL_DOMAIN="${MAIL_FROM_ADDRESS#*@}"
fi

db() {
  php -r '$d = new PDO("mysql:host=".getenv("DB_HOST").";port=".(getenv("DB_PORT") ?: 3306).";dbname=".getenv("DB_DATABASE"), getenv("DB_USERNAME"), getenv("DB_PASSWORD")); '"$1"
}
until db 'exit(0);' 2>/dev/null; do
  log "waiting for a database login at $DB_HOST"; sleep 2
done

if [ "$(db 'echo $d->query("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = DATABASE() AND table_name = '\''users'\''")->fetchColumn();')" = "0" ]; then
  log "installing Krayin"
  # migrate:fresh and key:generate refuse to run unattended in production.
  # The image already links public/storage; the installer's storage:link
  # would print "link already exists" as an error.
  rm -f public/storage
  APP_ENV=local php artisan krayin-crm:install --skip-env-check --skip-admin-creation --no-interaction
fi

php <<'PHP'
<?php
require '/var/www/krayin/vendor/autoload.php';
$app = require '/var/www/krayin/bootstrap/app.php';
$app->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap();
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Event;
use Illuminate\Support\Facades\File;
use Illuminate\Support\Facades\Hash;
use Webkul\Installer\Helpers\DatabaseManager;

$admin = DB::table('users')->where('id', 1)->first();
if ($admin && Hash::check('admin123', $admin->password)) {
    $email = getenv('KRAYIN_ADMIN_EMAIL') ?: 'admin@example.com';
    $password = (string) getenv('KRAYIN_ADMIN_PASSWORD');
    if (strlen($password) < 8) {
        fwrite(STDERR, "[stackblaze] KRAYIN_ADMIN_PASSWORD is shorter than 8 characters\n");
        exit(1);
    }
    DB::table('users')->where('id', 1)->update([
        'email' => $email,
        'password' => Hash::make($password),
        'updated_at' => now(),
    ]);
    $admin = DB::table('users')->where('id', 1)->first();
    if ($admin->email !== $email || !Hash::check($password, $admin->password)) {
        fwrite(STDERR, "[stackblaze] admin update did not hold\n");
        exit(1);
    }
    echo "[stackblaze] admin set: sign in with KRAYIN_ADMIN_EMAIL and KRAYIN_ADMIN_PASSWORD (Variables)\n";
} else {
    echo "[stackblaze] admin password already replaced\n";
}

$manager = app(DatabaseManager::class);
if (!file_exists(storage_path('installed'))) {
    File::put(storage_path('installed'), 'Krayin is successfully installed');
    $manager->markInstallationCompleted();
    $manager->clearInstallationInProgress();
    Event::dispatch('krayin.installed');
    echo "[stackblaze] installation recorded\n";
}
if (!$manager->isInstallationComplete()) {
    fwrite(STDERR, "[stackblaze] Krayin does not consider itself installed\n");
    exit(1);
}
PHP

# The installer's key:generate rewrote .env; the deploy's APP_KEY (process
# environment) is what the cached config must hold.
sed -i "s|^APP_KEY=.*|APP_KEY=${APP_KEY}|" .env
php artisan optimize:clear --no-interaction >/dev/null
php artisan optimize --no-interaction >/dev/null
find /data/storage bootstrap/cache .env ! -user www-data -exec chown www-data:www-data {} +

# Upstream schedules inbound-emails:process every five minutes and
# campaign:process daily (routes/console.php, MarketingServiceProvider). The
# inbound job throws on the default sendgrid driver ("bulk processing is not
# supported"), so the full schedule runs only once a mailbox is connected
# (MAIL_RECEIVER_DRIVER=webklex-imap); otherwise just the daily campaigns, at
# the same time upstream would (midnight, APP_TIMEZONE).
as_www() { setpriv --reuid=www-data --regid=www-data --init-groups "$@"; }
( last_campaign_day=""
  while true; do
    if [ "${MAIL_RECEIVER_DRIVER:-sendgrid}" = "webklex-imap" ]; then
      as_www php artisan schedule:run --no-interaction >/dev/null 2>&1 || log "scheduler run failed"
    else
      today="$(TZ="${APP_TIMEZONE:-UTC}" date +%F)"
      if [ -n "$last_campaign_day" ] && [ "$today" != "$last_campaign_day" ]; then
        as_www php artisan campaign:process --no-interaction >/dev/null 2>&1 || log "campaign run failed"
      fi
      last_campaign_day="$today"
    fi
    sleep 60
  done ) &

log "Krayin ready"
exec apache2-foreground
