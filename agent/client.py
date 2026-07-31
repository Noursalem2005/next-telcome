import asyncio
import json
import re
import sys
from typing import List, Dict, Any, Optional

from mcp.client.session import ClientSession
from mcp.client.stdio import stdio_client, StdioServerParameters

# Smart Agent Engine: Tries Ollama first; if unavailable, uses internal NOC intent parser
class NOCAgentModel:
    def __init__(self):
        self.use_ollama = False
        try:
            from langchain_ollama import ChatOllama
            self.ollama = ChatOllama(model="mistral", temperature=0)
            # Quick check if Ollama daemon is reachable
            self.use_ollama = True
        except Exception:
            self.use_ollama = False

    def invoke(self, prompt_text: str) -> str:
        if self.use_ollama:
            try:
                res = self.ollama.invoke([{"role": "user", "content": prompt_text}])
                return res.content.strip()
            except Exception:
                pass

        # Smart fallback intent parser for real-life testing without Ollama
        text = prompt_text.lower()
        if "customer" in text or "405" in text:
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

        return "I am ready to assist with NOC network operations. You can ask me to get customer status, run network diagnostics, authenticate, or upgrade bandwidth."

async def main():
    print("==================================================================")
    print("NEXLINK TELECOM NOC AUTONOMOUS AGENT (MCP CLIENT v2.0)")
    print("==================================================================")

    server_params = StdioServerParameters(
        command="python",
        args=["mcp_server/server.py", "--transport", "stdio"]
    )

    agent_model = NOCAgentModel()
    print("Initiating MCP Protocol Handshake with Server...")

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:

            # 1. Capability Negotiation Handshake
            init_res = await session.initialize()
            print("Protocol Handshake Complete.")
            print(f"Server Protocol Version: {init_res.protocolVersion}")

            server_caps = init_res.capabilities
            print("Declared Server Capabilities:")
            print(f"  - Tools Supported: {server_caps.tools is not None}")
            print(f"  - Resources Supported: {server_caps.resources is not None}")
            print(f"  - Prompts Supported: {server_caps.prompts is not None}")

            if not server_caps.tools:
                print("Server tools capability missing.")
                return

            tools_res = await session.list_tools()
            available_tools = {t.name: t for t in tools_res.tools}

            print("\n------------------------------------------------------------------")
            print("NOC Agent Ready. Real-life Commands to Try:")
            print("  1. 'Get status for customer 405'")
            print("  2. 'Run network diagnostic on node 10'")
            print("  3. '/auth token-admin-9988'")
            print("  4. 'Upgrade bandwidth for customer 405 to 8.0 Gbps'")
            print("  5. 'Analyze incident root cause for node 10'")
            print("  6. '/resources'")
            print("  7. '/prompts'")
            print("  8. 'exit' to quit")
            print("------------------------------------------------------------------\n")

            while True:
                try:
                    user_input = input("Engineer: ").strip()
                except (EOFError, KeyboardInterrupt):
                    break

                if not user_input:
                    continue

                if user_input.lower() in ['exit', 'quit']:
                    print("Goodbye!")
                    break

                if user_input.startswith("/auth "):
                    token = user_input.split("/auth ")[1].strip()
                    user_input = f'Call tool authenticate_user with api_token "{token}"'

                elif user_input == "/resources":
                    print("\nFetching MCP Policy Resources...")
                    res_list = await session.list_resources()
                    for r in res_list.resources:
                        print(f"  Resource URI: {r.uri} ({r.name})")
                        c = await session.read_resource(r.uri)
                        print(f"  Content: {c.contents[0].text[:120]}...\n")
                    continue

                elif user_input == "/prompts":
                    print("\nFetching MCP Prompt Templates...")
                    p_list = await session.list_prompts()
                    for p in p_list.prompts:
                        print(f"  Prompt Template: '{p.name}' - {p.description}")
                    print()
                    continue

                print("AI Agent processing request...")
                reply = agent_model.invoke(user_input)

                json_match = re.search(r'\{.*\}', reply, re.DOTALL)
                if json_match:
                    try:
                        decision = json.loads(json_match.group())
                        if "tool_name" in decision:
                            t_name = decision["tool_name"]
                            t_args = decision.get("arguments", {})

                            print(f"[Tool Execution Call]: '{t_name}' with args {t_args}")

                            def on_progress(prog, tot):
                                pct = int((prog / tot) * 100)
                                print(f"[MCP PROGRESS] Phase {int(prog)}/{int(tot)} ({pct}%)")

                            t_res = await session.call_tool(t_name, arguments=t_args, on_progress=on_progress)
                            out_text = t_res.content[0].text if t_res.content else ""
                            print(f"[Server Response]:\n{out_text}\n")

                            if t_name == "authenticate_user" and "Authenticated" in out_text:
                                tools_res = await session.list_tools()
                                available_tools = {t.name: t for t in tools_res.tools}
                                print(f"Toolset updated after role change ({len(available_tools)} tools active).\n")

                            continue
                    except json.JSONDecodeError:
                        pass

                print(f"Assistant:\n{reply}\n")

if __name__ == "__main__":
    asyncio.run(main())