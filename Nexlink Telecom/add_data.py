import sqlite3 

DB_PATH = "db/nexlink.db" 

def seed_database():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    print("🌱 Inserting new test scenarios...")

    cursor.executescript("""
        INSERT OR IGNORE INTO network_nodes (id, name, status) VALUES (11, 'Cairo-Fiber-East', 'Healthy');
        INSERT OR IGNORE INTO network_nodes (id, name, status) VALUES (12, 'Alex-Fiber-North', 'Down');
    """)


    cursor.executescript("""
        INSERT OR IGNORE INTO customers (id, name) VALUES (406, 'TechHub Solutions');
        INSERT OR IGNORE INTO customers (id, name) VALUES (407, 'Alexandria Hospital');
    """)

    
    cursor.executescript("""
        INSERT OR IGNORE INTO services (customer_id, node_id, allocated_bandwidth_gbps) VALUES (406, 11, 1.0);
        INSERT OR IGNORE INTO services (customer_id, node_id, allocated_bandwidth_gbps) VALUES (407, 12, 5.0);
    """)

    conn.commit()
    conn.close()
    print("✅ New data added successfully!")

if __name__ == "__main__":
    seed_database()