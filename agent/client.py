import asyncio
import json
import re
from mcp.client.session import ClientSession
from mcp.client.stdio import stdio_client, StdioServerParameters
from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

async def main():
    print("Connecting to Nexlink MCP Server...")
    server_params = StdioServerParameters(command="python", args=["mcp_server/server.py"])

    llm = ChatOllama(model="mistral", temperature=0)

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            init_res = await session.initialize()
            print("Protocol Handshake Complete.")

            if not init_res.capabilities.tools:
                print("Server tools capability missing.")
                return

            tools_res = await session.list_tools()
            available_tools = {t.name: t for t in tools_res.tools}

            def get_prompt_text():
                tool_list = "\n".join([f"- {t.name}: {t.description}" for t in available_tools.values()])
                return f"""You are a NOC assistant.
Tools available:
{tool_list}

Rules:
To use a tool, return ONLY JSON: {{"tool_name": "name", "arguments": {{"arg": "val"}}}}
Otherwise reply in plain text.
"""

            chat_history = [SystemMessage(content=get_prompt_text())]
            print("NOC Client Ready. Enter 'exit' to quit.\n")

            while True:
                try:
                    user_input = input("Engineer: ").strip()
                except (EOFError, KeyboardInterrupt):
                    break

                if not user_input or user_input.lower() in ['exit', 'quit']:
                    break

                if user_input.startswith("/auth "):
                    token = user_input.split("/auth ")[1].strip()
                    user_input = f'Call tool authenticate_user with api_token "{token}"'

                chat_history.append(HumanMessage(content=user_input))

                try:
                    res = llm.invoke(chat_history)
                    reply = res.content.strip()
                except Exception:
                    reply = "LLM error."

                json_match = re.search(r'\{.*\}', reply, re.DOTALL)
                if json_match:
                    try:
                        decision = json.loads(json_match.group())
                        if "tool_name" in decision:
                            t_name = decision["tool_name"]
                            t_args = decision.get("arguments", {})

                            print(f"[Tool Call]: {t_name} {t_args}")

                            def on_progress(prog, tot):
                                print(f"[Progress] {int(prog)}/{int(tot)}")

                            t_res = await session.call_tool(t_name, arguments=t_args, on_progress=on_progress)
                            out_text = t_res.content[0].text if t_res.content else ""
                            print(f"[Server Output]: {out_text}")

                            if t_name == "authenticate_user" and "Authenticated" in out_text:
                                tools_res = await session.list_tools()
                                available_tools = {t.name: t for t in tools_res.tools}
                                print("Tools updated after login.")

                            chat_history.append(AIMessage(content=reply))
                            chat_history.append(HumanMessage(content=f"Result: {out_text}\nExplain briefly."))
                            final_res = llm.invoke(chat_history)
                            print(f"Assistant: {final_res.content}\n")
                            chat_history.append(final_res)
                            continue
                    except json.JSONDecodeError:
                        pass

                print(f"Assistant: {reply}\n")
                chat_history.append(AIMessage(content=reply))

if __name__ == "__main__":
    asyncio.run(main())