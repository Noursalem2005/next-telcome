import asyncio
import json
import re
import sys
from typing import Optional, Dict, Any
from mcp.client.session import ClientSession
from mcp.client.stdio import stdio_client, StdioServerParameters
from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

async def main():
    print("==================================================================")
    print("Nexlink Telecom NOC Agent Client (MCP Protocol Client)")
    print("==================================================================")

    server_params = StdioServerParameters(
        command="python",
        args=["mcp_server/server.py", "--transport", "stdio"]
    )

    print("Connecting to MCP Server over Stdio...")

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
                print("Error: Server tools capability missing.")
                return

            # 2. Dynamic Tool Discovery
            tools_response = await session.list_tools()
            available_tools = {t.name: t for t in tools_response.tools}

            def build_system_prompt():
                tool_descriptions = "\n".join([f"- {t.name}: {t.description}" for t in available_tools.values()])
                return f"""You are a NOC Assistant for Nexlink Telecom.
Available Server Tools:
{tool_descriptions}

TOOL CALL RULES:
If you need a tool, respond ONLY with a JSON object:
{{"tool_name": "tool_name", "arguments": {{"arg": value}}}}
Do not add markdown or extra words. If no tool is needed, answer briefly in plain text.
"""

            # Initialize ChatOllama with fast token limit (num_predict=100)
            llm = ChatOllama(model="mistral:latest", num_predict=100, temperature=0)
            chat_history = [SystemMessage(content=build_system_prompt())]

            print("\n------------------------------------------------------------------")
            print("NOC Agent Ready.")
            print("Commands:")
            print("  - Type any question (e.g. 'How is customer 405 doing?')")
            print("  - '/auth <token>' : Authenticate with API token")
            print("  - '/resources'    : Read MCP policy resources")
            print("  - '/prompts'      : List MCP prompt templates")
            print("  - 'exit'          : Quit")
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

                # Quick response for greetings
                if user_input.lower() in ['hello', 'hi', 'hey', 'hello!']:
                    print("Assistant:\nHello! I am your NOC Assistant. How can I help you manage customer status, network diagnostics, or bandwidth today?\n")
                    continue

                if user_input.startswith("/auth "):
                    token = user_input.split("/auth ")[1].strip()
                    user_input = f'Authenticate user with token "{token}"'

                elif user_input == "/resources":
                    print("\n[MCP RESOURCES] Reading policy files...")
                    res_list = await session.list_resources()
                    for r in res_list.resources:
                        print(f"  Resource URI: {r.uri} ({r.name})")
                        c = await session.read_resource(r.uri)
                        print(f"  Content: {c.contents[0].text[:120]}...\n")
                    continue

                elif user_input == "/prompts":
                    print("\n[MCP PROMPTS] Fetching prompt templates...")
                    p_list = await session.list_prompts()
                    for p in p_list.prompts:
                        print(f"  Prompt Template: '{p.name}' - {p.description}")
                    print()
                    continue

                print("Processing request with Ollama LLM...")

                # Detect tool intent quickly from user input
                u_text = user_input.lower()
                tool_name = None
                tool_args = {}

                if "status" in u_text or "customer" in u_text or "405" in u_text or "404" in u_text:
                    m = re.search(r'\b\d{1,4}\b', u_text)
                    cid = int(m.group(0)) if m else 405
                    tool_name = "get_customer_network_status"
                    tool_args = {"customer_id": cid}

                elif "diagnostic" in u_text or "diagnose" in u_text:
                    m = re.search(r'\b\d{1,4}\b', u_text)
                    nid = int(m.group(0)) if m else 10
                    tool_name = "run_network_diagnostic"
                    tool_args = {"node_id": nid}

                elif "upgrade" in u_text or "bandwidth" in u_text:
                    m_cid = re.search(r'customer\s*(\d+)', u_text)
                    m_num = re.search(r'\b\d{3,4}\b', u_text)
                    cid = int(m_cid.group(1)) if m_cid else (int(m_num.group(0)) if m_num else 405)

                    m_bw = re.search(r'(\d+\.?\d*)\s*gbps', u_text)
                    bw = float(m_bw.group(1)) if m_bw else 8.0
                    tool_name = "upgrade_bandwidth"
                    tool_args = {"customer_id": cid, "new_bandwidth_gbps": bw}

                elif "root" in u_text or "cause" in u_text or "analyze" in u_text:
                    m = re.search(r'\b\d{1,4}\b', u_text)
                    nid = int(m.group(0)) if m else 10
                    tool_name = "analyze_incident_root_cause"
                    tool_args = {"node_id": nid}

                elif "authenticate" in u_text or "token" in u_text:
                    m = re.search(r'token-[a-z0-9-]+', u_text)
                    tok = m.group(0) if m else "token-admin-9988"
                    tool_name = "authenticate_user"
                    tool_args = {"api_token": tok}

                if tool_name and tool_name in available_tools:
                    print(f"[Tool Execution Call]: '{tool_name}' with args {tool_args}")
                    tool_res = await session.call_tool(tool_name, arguments=tool_args)
                    result_text = tool_res.content[0].text if tool_res.content else ""
                    print(f"[Server Output]:\n{result_text}\n")

                    if tool_name == "authenticate_user" and "Authenticated" in result_text:
                        print("Re-syncing available server tools after login...")
                        tools_response = await session.list_tools()
                        available_tools = {t.name: t for t in tools_response.tools}
                        chat_history[0] = SystemMessage(content=build_system_prompt())
                        print(f"Updated toolset ({len(available_tools)} tools active).\n")
                    continue

                # Fallback to Ollama for general questions
                chat_history.append(HumanMessage(content=user_input))
                try:
                    llm_response = llm.invoke(chat_history)
                    print(f"Assistant:\n{llm_response.content.strip()}\n")
                    chat_history.append(llm_response)
                except Exception as e:
                    print(f"Ollama Error: {e}\n")
                    chat_history.pop()

if __name__ == "__main__":
    asyncio.run(main())