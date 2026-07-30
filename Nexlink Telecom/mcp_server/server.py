import asyncio
from mcp.server.fastmcp import FastMCP, Context
from pydantic import BaseModel, Field
import sqlite3
import os
import time
import sys

mcp = FastMCP("NexlinkTelecomB")

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'db', 'nexlink.db')

@mcp.resource("file://policies/sla_policy.txt")
def get_sla_policy() -> str:
    """Read the SLA policies for enterprise customers."""
    policy_path = os.path.join(os.path.dirname(__file__), 'policies', 'sla_policy.txt')
    with open(policy_path, 'r') as f:
        return f.read()

# 2. Prompt:
@mcp.prompt("draft_incident_report")
def draft_incident_report(incident_id: int) -> str:
    """Template for drafting official outage reports."""
    return f"Please draft an official incident report for Incident #{incident_id}. Include the customer impacted, the node, and the actions taken based on the SLA."

# 3. Defensive Tool 1: 
@mcp.tool()
def get_customer_network_status(customer_id: int) -> str:
    """Look up a customer's current network node and bandwidth."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT c.name, n.id, n.name, n.status, s.allocated_bandwidth_gbps 
        FROM customers c
        JOIN services s ON c.id = s.customer_id
        JOIN network_nodes n ON s.node_id = n.id
        WHERE c.id = ?
    """, (customer_id,))
    res = cursor.fetchone()
    conn.close()
    if not res:
        return "Customer not found."
    return f"Customer: {res[0]}, Node ID: {res[1]}, Node Name: {res[2]}, Status: {res[3]}, Bandwidth: {res[4]} Gbps"

# 4. Progress Tracking Tool: 
@mcp.tool()
async def run_network_diagnostic(node_id: int) -> str:
    """Run a deep diagnostic on a network node. 
    Provide ONLY the exact integer ID of the node (e.g., 10). Do not use strings or placeholders.
    """
    print(f"Starting diagnostic for Node {node_id}...", file=sys.stderr)
    await asyncio.sleep(2)
    print("Analyzing packet loss (50% complete)...", file=sys.stderr)
    await asyncio.sleep(2)
    print("Checking fiber integrity (100% complete)...", file=sys.stderr)
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("SELECT status FROM network_nodes WHERE id = ?", (node_id,))
    result = cursor.fetchone()
    conn.close()

    if not result:
        return f"Diagnostic failed: Node {node_id} not found in the database."
    
    status = result[0]
    
    if status == 'Healthy':
        return f"Diagnostic complete: Node {node_id} is operating optimally. No packet loss or physical damage detected."
    elif status == 'Down':
        return f"Diagnostic complete: CRITICAL ERROR! Node {node_id} has a physical fiber cut. Immediate maintenance dispatch required."
    elif status == 'Congested':
        return f"Diagnostic complete: Node {node_id} is severely congested due to high regional traffic. Consider bandwidth reallocation."
    else:
        return f"Diagnostic complete: Node {node_id} is currently in '{status}' state."

# 5. Defensive Tool 2 with Elicitation 
@mcp.tool()
def upgrade_bandwidth(customer_id: int, new_bandwidth: float) -> str:
    """Upgrade a customer's bandwidth. REQUIRES HUMAN APPROVAL (Elicitation)."""
    # Defensive check
    if new_bandwidth <= 0:
        return "Error: Bandwidth must be positive."
    
    # The client handles the human elicitation before this code runs.
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE services SET allocated_bandwidth_gbps = ? WHERE customer_id = ?", (new_bandwidth, customer_id))
    conn.commit()
    conn.close()
    
    return f"Success: Bandwidth upgraded to {new_bandwidth} Gbps."

if __name__ == "__main__":
    # 6. Transport:
    mcp.run(transport='stdio')