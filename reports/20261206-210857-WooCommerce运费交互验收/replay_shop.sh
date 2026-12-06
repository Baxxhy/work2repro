#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "$0")" && pwd)
php=${1:?Provide the absolute PHP CLI path or a wrapper with mysqli enabled}
staging=${2:?Provide WordPress and Woo archives plus old.php and fixed.php}
out=${3:?Provide an output directory}
mkdir -p "$out"
work=$(mktemp -d)
mysql_pid=
cleanup() {
    if [[ -n "$mysql_pid" ]]; then
        kill "$mysql_pid" 2>/dev/null || true
        wait "$mysql_pid" 2>/dev/null || true
    fi
    rm -rf "$work"
}
trap cleanup EXIT
tar --no-same-owner -xzf "$staging/wordpress.tar.gz" -C "$work"
unzip -q "$staging/woocommerce.zip" -d "$work/wordpress/wp-content/plugins"
export WOO_REPLAY_SITE="$work/wordpress"
export WOO_REPLAY_SOCKET="$work/mysql.sock"
cat > "$WOO_REPLAY_SITE/wp-config.php" <<'PHP'
<?php
define('DB_NAME', 'fixture');
define('DB_USER', 'root');
define('DB_PASSWORD', '');
define('DB_HOST', 'localhost:' . getenv('WOO_REPLAY_SOCKET'));
define('DB_CHARSET', 'utf8mb4');
define('DB_COLLATE', '');
define('WP_HOME', 'http://localhost');
define('WP_SITEURL', 'http://localhost');
$table_prefix = 'wp_';
define('ABSPATH', __DIR__ . '/');
require_once ABSPATH . 'wp-settings.php';
PHP
mkdir "$work/db"
mysqld --no-defaults --initialize-insecure --user="$(id -un)" --datadir="$work/db" --log-error="$out/mysql-init.log"
mysqld --no-defaults --user="$(id -un)" --datadir="$work/db" --socket="$WOO_REPLAY_SOCKET" \
    --skip-networking --mysqlx=OFF --pid-file="$work/mysql.pid" --log-error="$out/mysql-run.log" &
mysql_pid=$!
socket_flags=(--no-defaults --protocol=SOCKET --socket="$WOO_REPLAY_SOCKET" -u root)
for _ in $(seq 1 60); do
    mysqladmin "${socket_flags[@]}" ping --silent 2>/dev/null && break
    sleep 0.25
done
mysql "${socket_flags[@]}" -e 'CREATE DATABASE fixture'
"$php" "$root/shop.php" install > "$out/install.out" 2> "$out/install.err"
target="$WOO_REPLAY_SITE/wp-content/plugins/woocommerce/includes/shipping/free-shipping/class-wc-shipping-free-shipping.php"
for version in old fixed; do
    cp "$staging/$version.php" "$target"
    "$php" "$root/shop.php" run > "$out/shop-$version.csv" 2> "$out/shop-$version-amounts.csv"
done
