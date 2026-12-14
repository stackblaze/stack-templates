# Krayin CRM for the StackBlaze catalog.
#
# Upstream's own image (webkul/krayin) stops at 2.2.0: no MariaDB support
# (added in 2.2.6) and three security releases behind. This builds the pinned
# upstream release on the official PHP 8.3 Apache image. The release tag ships
# its compiled front-end (public/build, public/admin/build, ...), so only
# Composer runs here.
FROM docker.io/library/php:8.3.37-apache-bookworm

ARG KRAYIN_VERSION=v2.2.8

# PHP extensions from composer.lock (gd, zip, calendar, intl for number and
# date formatting, pdo_mysql for MariaDB; the rest are built in), plus
# opcache.
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      git unzip libzip-dev libpng-dev libjpeg62-turbo-dev libfreetype6-dev libicu-dev \
 && docker-php-ext-configure gd --with-freetype --with-jpeg \
 && docker-php-ext-install -j"$(nproc)" pdo_mysql gd zip calendar intl bcmath exif opcache \
 && apt-get purge -y --auto-remove libzip-dev libpng-dev libjpeg62-turbo-dev libfreetype6-dev libicu-dev \
 && apt-get install -y --no-install-recommends libzip4 libpng16-16 libjpeg62-turbo libfreetype6 libicu72 \
 && rm -rf /var/lib/apt/lists/*

COPY --from=docker.io/library/composer:2 /usr/bin/composer /usr/local/bin/composer

WORKDIR /var/www/krayin

RUN git clone --depth 1 --branch "${KRAYIN_VERSION}" https://github.com/krayin/laravel-crm.git . \
 && rm -rf .git \
 && cp .env.example .env \
 && composer install --no-dev --no-interaction --prefer-dist --optimize-autoloader \
 && rm -rf /root/.composer/cache \
 && php artisan storage:link \
 && chown -R www-data:www-data /var/www/krayin

COPY php.ini /usr/local/etc/php/conf.d/zz-stackblaze.ini
COPY apache.conf /etc/apache2/sites-available/000-default.conf
RUN a2enmod rewrite remoteip headers \
 && echo OK > /var/www/stackblaze-health.txt

COPY --chmod=0755 stackblaze-start.sh /usr/local/bin/stackblaze-start.sh

EXPOSE 80
CMD ["/usr/local/bin/stackblaze-start.sh"]
