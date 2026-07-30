import sqlite3
import os

# (Connect to db)
db_path = os.path.join(os.path.dirname(__file__), 'nexlink.db')
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# (Tables)
cursor.executescript("""
CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY, name TEXT, industry TEXT, sla_tier TEXT
);
CREATE TABLE IF NOT EXISTS network_nodes (
    id INTEGER PRIMARY KEY, name TEXT, type TEXT, max_capacity_gbps REAL, current_load_gbps REAL, status TEXT
);
CREATE TABLE IF NOT EXISTS services (
    id INTEGER PRIMARY KEY, customer_id INTEGER, node_id INTEGER, allocated_bandwidth_gbps REAL
);
""")

# (Seed Data)
cursor.executescript("""
INSERT OR IGNORE INTO customers (id, name, industry, sla_tier) VALUES (405, 'Bank of Alexandria', 'Banking', 'VIP');
INSERT OR IGNORE INTO network_nodes (id, name, type, max_capacity_gbps, current_load_gbps, status) VALUES (10, 'Alex-Fiber-Main', 'Fiber', 20.0, 19.5, 'Congested');
INSERT OR IGNORE INTO services (id, customer_id, node_id, allocated_bandwidth_gbps) VALUES (1, 405, 10, 2.0);
""")

conn.commit()
conn.close()
print("Database created and seeded successfully!")