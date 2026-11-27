INSERT INTO orders (id, customer_id, amount, status, updated_at) VALUES
    (1, 100, 10.50, 'new', '2026-01-01T10:00:00Z'),
    (2, 101, 20.00, 'paid', '2026-01-01T11:00:00Z'),
    (3, 102, 30.25, 'shipped', '2026-01-02T09:00:00Z')
ON CONFLICT (id) DO NOTHING;
