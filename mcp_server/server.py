import asyncio
import os
import sqlite3
import argparse
from typing import Dict, Any
from pydantic import BaseModel, Field, ConfigDict
from mcp.server.fastmcp import FastMCP, Context
from mcp.types import PromptMessage, TextContent

mcp = FastMCP("NexlinkTelecomNOC")
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'db', 'nexlink.db')
POLICIES_DIR = os.path.join(os.path.dirname(__file__), 'policies')

active_session: Dict[str, Any] = {
    "authenticated": False,
    "user_id": None,
    "username": "guest",
    "role": "Guest",
    "token": None
}

class AuthenticateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    api_token: str = Field(..., description="API token for user authentication.")

class GetCustomerStatusInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    customer_id: int = Field(..., ge=1, le=9999, description="Customer ID integer.")

class RunDiagnosticInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    node_id: int = Field(..., ge=1, le=999, description="Node ID integer.")

class UpgradeBandwidthInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    customer_id: int = Field(..., ge=1, le=9999, description="Customer ID.")
    new_bandwidth_gbps: float = Field(..., gt=0.0, le=100.0, description="Target bandwidth in Gbps.")

class AnalyzeIncidentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    node_id: int = Field(..., ge=1, le=999, description="Node ID integer.")

@mcp.resource("file://policies/sla_policy.txt")
def get_sla_policy() -> str:
    path = os.path.join(POLICIES_DIR, 'sla_policy.txt')
    if os.path.exists(path):
        with open(path, 'r', encoding='utf-8') as f:
            return f.read()
    return "Policy file not found."

@mcp.resource("file://policies/network_runbook.txt")
def get_network_runbook() -> str:
    path = os.path.join(POLICIES_DIR, 'network_runbook.txt')
    if os.path.exists(path):
        with open(path, 'r', encoding='utf-8') as f:
            return f.read()
    return "Runbook not found."

@mcp.prompt("draft_incident_report")
def draft_incident_report(incident_id: int, node_id: int) -> str:
    return f"Draft report for Incident #{incident_id} on Node #{node_id} including summary, impact, and actions."

@mcp.tool()
async def authenticate_user(params: AuthenticateInput, ctx: Context) -> str:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT id, username, role FROM users WHERE api_token = ?", (params.api_token,))
    row = cur.fetchone()
    conn.close()

    if not row:
        return "Authentication failed: invalid token."

    old_role = active_session["role"]
    active_session["authenticated"] = True
    active_session["user_id"], active_session["username"], active_session["role"] = row

    if old_role != active_session["role"] and ctx and ctx.session:
        try:
            await ctx.session.send_tool_list_changed()
        except Exception:
            pass

    return f"Authenticated as {active_session['username']} ({active_session['role']})."

@mcp.tool()
def get_customer_network_status(params: GetCustomerStatusInput) -> str:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        SELECT c.name, c.sla_tier, n.id, n.name, n.status, s.allocated_bandwidth_gbps 
        FROM customers c
        JOIN services s ON c.id = s.customer_id
        JOIN network_nodes n ON s.node_id = n.id
        WHERE c.id = ?
    """, (params.customer_id,))
    res = cur.fetchone()
    conn.close()

    if not res:
        return f"Customer {params.customer_id} not found."
    return f"Customer: {res[0]}, SLA: {res[1]}, Node #{res[2]} ({res[3]}), Status: {res[4]}, Bandwidth: {res[5]} Gbps"

@mcp.tool()
async def run_network_diagnostic(params: RunDiagnosticInput, ctx: Context) -> str:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT name, status, current_load_gbps, max_capacity_gbps FROM network_nodes WHERE id = ?", (params.node_id,))
    row = cur.fetchone()
    conn.close()

    if not row:
        return f"Node {params.node_id} not found."

    for step in range(1, 5):
        if ctx:
            await ctx.report_progress(step, 4)
        await asyncio.sleep(0.2)

    name, status, load, capacity = row
    pct = round((load / capacity) * 100, 1)
    return f"Diagnostic Node #{params.node_id} ({name}): Status={status}, Load={load}/{capacity} Gbps ({pct}%)."

@mcp.tool()
async def upgrade_bandwidth(params: UpgradeBandwidthInput, ctx: Context) -> str:
    if active_session["role"] not in ["NOC_Admin", "NOC_Engineer"]:
        return "Auth error: NOC_Admin role required."

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT c.name, c.sla_tier, s.allocated_bandwidth_gbps FROM customers c JOIN services s ON c.id = s.customer_id WHERE c.id = ?", (params.customer_id,))
    row = cur.fetchone()

    if not row:
        conn.close()
        return f"Customer {params.customer_id} not found."

    cust_name, sla_tier, old_bw = row
    needs_approval = (params.new_bandwidth_gbps > 3.0 or sla_tier == "VIP")

    if needs_approval and ctx and ctx.session:
        msg = f"Approve upgrade for {cust_name} ({sla_tier}) from {old_bw} to {params.new_bandwidth_gbps} Gbps? (yes/no)"
        try:
            res = await ctx.elicit(message=msg)
            if not res or res.lower().strip() not in ["yes", "y"]:
                conn.close()
                return "Upgrade denied by operator."
        except Exception:
            pass

    cur.execute("UPDATE services SET allocated_bandwidth_gbps = ? WHERE customer_id = ?", (params.new_bandwidth_gbps, params.customer_id))
    cur.execute("INSERT INTO audit_logs (user_id, action, details) VALUES (?, ?, ?)",
                (active_session["user_id"], "UPGRADE_BANDWIDTH", f"Customer {params.customer_id} set to {params.new_bandwidth_gbps} Gbps"))
    conn.commit()
    conn.close()
    return f"Upgraded {cust_name} bandwidth from {old_bw} to {params.new_bandwidth_gbps} Gbps."

@mcp.tool()
async def analyze_incident_root_cause(params: AnalyzeIncidentInput, ctx: Context) -> str:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT name, type, status, current_load_gbps FROM network_nodes WHERE id = ?", (params.node_id,))
    row = cur.fetchone()
    conn.close()

    if not row:
        return f"Node {params.node_id} not found."

    analysis = "Optical signal attenuation detected. Physical fiber inspection recommended."
    if ctx and ctx.session:
        try:
            trace = f"Node {row[0]} ({row[1]}) status {row[2]}, load {row[3]} Gbps."
            res = await ctx.session.create_message(
                messages=[PromptMessage(role="user", content=TextContent(type="text", text=f"Analyze root cause for: {trace}"))],
                max_tokens=100
            )
            if res and res.content:
                analysis = res.content.text.strip()
        except Exception:
            pass

    return f"Root Cause Analysis for Node #{params.node_id}: {analysis}"

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    if args.transport == "stdio":
        mcp.run(transport="stdio")
    else:
        mcp.run(transport="sse")