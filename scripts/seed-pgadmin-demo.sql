-- Fictional "Lumen Coffee" shop for pgAdmin demos and screenshots (scripts/capture-pgadmin.mjs).
CREATE TABLE IF NOT EXISTS customers (
  id serial PRIMARY KEY, name text NOT NULL, email text NOT NULL UNIQUE, city text, joined_on date NOT NULL DEFAULT current_date);
CREATE TABLE IF NOT EXISTS products (
  id serial PRIMARY KEY, sku text NOT NULL UNIQUE, name text NOT NULL, roast text, price_cents integer NOT NULL CHECK (price_cents > 0));
CREATE TABLE IF NOT EXISTS orders (
  id serial PRIMARY KEY, customer_id integer NOT NULL REFERENCES customers(id), ordered_at timestamptz NOT NULL DEFAULT now(), status text NOT NULL DEFAULT 'paid');
CREATE TABLE IF NOT EXISTS order_items (
  order_id integer NOT NULL REFERENCES orders(id) ON DELETE CASCADE, product_id integer NOT NULL REFERENCES products(id), quantity integer NOT NULL CHECK (quantity > 0), PRIMARY KEY (order_id, product_id));
INSERT INTO products (sku, name, roast, price_cents) VALUES
 ('LCR-001','Harbor Morning Blend','Medium',1450),('LCR-002','Midnight Espresso','Dark',1600),
 ('LCR-003','Highland Washed Single Origin','Light',1850),('LCR-004','Copper Kettle Decaf','Medium',1500),
 ('LCR-005','Cold Brew Coarse Grind','Medium-Dark',1350),('LCR-006','Seasonal Holiday Blend','Medium',1700);
INSERT INTO customers (name, email, city, joined_on)
SELECT n, lower(replace(n,' ','.'))||'@example.com', c, date '2026-01-05' + (i*7)::int
FROM unnest(ARRAY['Avery Lindqvist','Jordan Okafor','Mina Castellano','Theo Marchetti','Priya Raman','Sam Whitlock','Lena Brandt','Kai Moreno','Noor Haddad','Felix Aalto','Rosa Delgado','Iris Novak'],
            ARRAY['Portland','Austin','Denver','Seattle','Boston','Chicago','Portland','Austin','Denver','Seattle','Boston','Chicago']) WITH ORDINALITY AS t(n,c,i);
INSERT INTO orders (customer_id, ordered_at, status)
SELECT 1 + (g*5) % 12, timestamptz '2026-11-01 08:00+00' + g * interval '7 hours 13 minutes', CASE WHEN g % 9 = 0 THEN 'refunded' WHEN g % 4 = 0 THEN 'shipped' ELSE 'paid' END
FROM generate_series(1,60) g;
INSERT INTO order_items (order_id, product_id, quantity)
SELECT o.id, 1 + (o.id*3 + k) % 6, 1 + (o.id + k) % 3 FROM orders o CROSS JOIN generate_series(0,1) k ON CONFLICT DO NOTHING;
