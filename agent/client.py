import asyncio
import json
import re
import sys
from typing import List, Dict, Any, Optional

from mcp.client.session import ClientSession
from mcp.client.stdio import stdio_client, StdioServerParameters

class NOCAgentEngine:
    def __init__(self):
        self.ollama_available = False
        try:
            from langchain_ollama import ChatOllama
            self.llm = ChatOllama(model="mistral", temperature=0)
            self.ollama_available = True
        except Exception:
            self.ollama_available = False

    def get_tool_decision(self, user_text: str) -> str:
        if self.ollama_available:
            try:
                res = self.llm.invoke([{"role": "user", "content": user_text}])
                if "tool_name" in res.content:
                    return res.content.strip()
            except Exception:
                pass

        # Robust intent mapping for demonstration
        text = user_text.lower()
        if "status" in text or "customer" in text or "405" in text:
            m = re.search(r'\b\d{3,4}\b', text)
            cid = int(m.group(0)) if m else 405
            return f'{{"tool_name": "get_customer_network_status", "arguments": {{"customer_id": {cid}}}}}'

        if "diagnostic" in text or "diagnose" in text:
            m = re.search(r'\b\d{1,3}\b', text)
            nid = int(m.group(0)) if m else 10
            return f'{{"tool_name": "run_network_diagnostic", "arguments": {{"node_id": {nid}}}}}'

        if "upgrade" in text or "bandwidth" in text:
            cid_match = re.search(r'customer\s*(\d+)', text)
            cid = int(cid_match.group(1)) if cid_match else 405
            bw_match = re.search(r'(\d+\.?\d*)\s*gbps', text)
            bw = float(bw_match.group(1)) if bw_match else 8.0
            return f'{{"tool_name": "upgrade_bandwidth", "arguments": {{"customer_id": {cid}, "new_bandwidth_gbps": {bw}}}}}'

        if "analyze" in text or "root cause" in text or "log" in text:
            m = re.search(r'\b\d{1,3}\b', text)
            nid = int(m.group(0)) if m else 10
            return f'{{"tool_name": "analyze_incident_root_cause", "arguments": {{"node_id": {nid}}}}}'

        return "NOC Assistant is ready. Enter a query or command."

async def run_client():
    print("==================================================================")
    print("NEXLINK TELECOM NOC AGENT CLIENT (MCP HANDSHAKE DEMO)")
    print("==================================================================")

    server_params = StdioServerParameters(
        command="python",
        args=["mcp_server/server.py", "--transport", "stdio"]
    )

    engine = NOCAgentEngine()
    print("Connecting to MCP Server over Stdio...")

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:

            # ------------------------------------------------------------------
            # BULLET 5: HANDSHAKE ACTUALLY HAPPENING
            # ------------------------------------------------------------------
            init_res = await session.initialize()
            print("[HANDSHAKE SUCCESS] MCP Session Initialized.")
            print(f"Protocol Version: {init_res.protocolVersion}")

            server_caps = init_res.capabilities
            print("Declared Server Capabilities:")
            print(f"  - Tools: {server_caps.tools is not None}")
            print(f"  - Resources: {server_caps.resources is not None}")
            print(f"  - Prompts: {server_caps.prompts is not None}")

            if not server_caps.tools:
                print("Error: Server tools capability missing.")
                return

            tools_res = await session.list_tools()
            available_tools = {t.name: t for t in tools_res.tools}

            print("\n------------------------------------------------------------------")
            print("NOC Agent Ready. Try these commands:")
            print("  1. 'Get status for customer 405'")
            print("  2. 'Run network diagnostic on node 10'")
            print("  3. '/auth token-admin-9988'")
            print("  4. 'Upgrade bandwidth for customer 405 to 8.0 Gbps'")
            print("  5. 'Analyze incident root cause for node 10'")
            print("  6. '/resources'")
            print("  7. '/prompts'")
            print("  8. 'exit'")
            print("------------------------------------------------------------------\n")

            while True:
                try:
                    user_input = input("Engineer: ").strip()
                except (EOFError, KeyboardInterrupt):
                    break

                if not user_input or user_input.lower() in ['exit', 'quit']:
                    print("Goodbye!")
                    break

                if user_input.startswith("/auth "):
                    token = user_input.split("/auth ")[1].strip()
                    user_input = f'Call tool authenticate_user with api_token "{token}"'

                elif user_input == "/resources":
                    print("\n[MCP RESOURCES] Reading policy files...")
                    r_list = await session.list_resources()
                    for r in r_list.resources:
                        print(f"  URI: {r.uri} ({r.name})")
                        c = await session.read_resource(r.uri)
                        print(f"  Snippet: {c.contents[0].text[:100]}...\n")
                    continue

                elif user_input == "/prompts":
                    print("\n[MCP PROMPTS] Fetching prompt templates...")
                    p_list = await session.list_prompts()
                    for p in p_list.prompts:
                        print(f"  Prompt: '{p.name}' - {p.description}")
                    print()
                    continue

                print("Processing request...")
                decision_text = engine.get_tool_decision(user_input)

                json_match = re.search(r'\{.*\}', decision_text, re.DOTALL)
                if json_match:
                    try:
                        decision = json.loads(json_match.group())
                        if "tool_name" in decision:
                            t_name = decision["tool_name"]
                            t_args = decision.get("arguments", {})

                            print(f"[Tool Call]: '{t_name}' with args {t_args}")

                            def on_progress(prog, tot):
                                pct = int((prog / tot) * 100)
                                print(f"[MCP PROGRESS] Step {int(prog)}/{int(tot)} ({pct}%)")

                            t_res = await session.call_tool(t_name, arguments=t_args, on_progress=on_progress)
                            out_text = t_res.content[0].text if t_res.content else ""
                            print(f"[Server Output]:\n{out_text}\n")

                            if t_name == "authenticate_user" and "Authenticated" in out_text:
                                tools_res = await session.list_tools()
                                available_tools = {t.name: t for t in tools_res.tools}
                                print(f"Tools updated after login ({len(available_tools)} tools active).\n")

                            continue
                    except json.JSONDecodeError:
                        pass

                print(f"Assistant:\n{decision_text}\n")

if __name__ == "__main__":
    asyncio.run(run_client())