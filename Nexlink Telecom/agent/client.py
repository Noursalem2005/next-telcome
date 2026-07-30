import asyncio
import json
import re
from mcp.client.session import ClientSession
from mcp.client.stdio import stdio_client, StdioServerParameters
from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

async def main():
    print("🔌 Connecting to Nexlink MCP Server...")
    server_params = StdioServerParameters(command="python", args=["../mcp_server/server.py"])
    
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            
            # 1. Fetch available tools
            tools_response = await session.list_tools()
            tools_text = "\n".join([f"- {t.name}: {t.description}" for t in tools_response.tools])
            
            # 2. Setup LLM and System Prompt
            llm = ChatOllama(model="mistral", temperature=0)
            
            system_prompt = f"""You are an intelligent NOC assistant for Nexlink Telecom.
You have access to the following tools:
{tools_text}

CRITICAL RULES:
1. If you need to use a tool, you MUST respond ONLY with a JSON object in this exact format:
{{"tool_name": "actual_tool_name", "arguments": {{"arg1": "value1"}}}}
2. Do not add any text before or after the JSON if you are calling a tool.
3. If you do not need a tool, or want to explain the result to the user, respond in plain English text.
"""
            chat_history = [SystemMessage(content=system_prompt)]
            
            print("\n✅ System Ready! (Type 'exit' to quit)")
            print("-" * 50)
            
            # 3. Dynamic Agent Loop
            while True:
                user_input = input("\n👨‍💻 Engineer: ")
                if user_input.strip().lower() in ['exit', 'quit']:
                    print("Goodbye!")
                    break
                    
                chat_history.append(HumanMessage(content=user_input))
                print("🧠 AI is thinking...")
                
                response = llm.invoke(chat_history)
                reply_text = response.content.strip()
                
                # 4. Better JSON Extraction using regex
                json_match = re.search(r'\{.*\}', reply_text, re.DOTALL)
                
                if json_match:
                    try:
                        decision = json.loads(json_match.group())
                        if "tool_name" in decision:
                            tool_name = decision["tool_name"]
                            tool_args = decision.get("arguments", {})
                            
                            # --- ELICITATION CHECK IN CLIENT ---
                            if tool_name == "upgrade_bandwidth":
                                print(f"\n🚨 [URGENT ELICITATION] AI wants to run '{tool_name}' with args {tool_args}.")
                                approval = input("Type 'YES' to authorize this action: ")
                                if approval.strip().upper() != "YES":
                                    print("❌ Action aborted by user.")
                                    chat_history.append(AIMessage(content=reply_text))
                                    chat_history.append(HumanMessage(content="I denied the authorization. The tool was not executed. Tell me what else we can do."))
                                    continue
                            # -----------------------------------
                            
                            print(f"⚙️ [AI Action]: Using tool '{tool_name}' with args {tool_args}")
                            
                            # Execute tool on server
                            tool_result = await session.call_tool(tool_name, arguments=tool_args)
                            result_text = tool_result.content[0].text
                            print(f"✅ [Server Response]: {result_text}")
                            
                            # Send result back to LLM to formulate an English reply
                            chat_history.append(AIMessage(content=reply_text))
                            chat_history.append(HumanMessage(content=f"Tool result: {result_text}\nExplain this result briefly to me in English."))
                            
                            final_response = llm.invoke(chat_history)
                            print(f"\n🤖 AI Assistant:\n{final_response.content}")
                            chat_history.append(final_response)
                            continue
                            
                    except json.JSONDecodeError:
                        pass
                
                # If no valid JSON tool call was found, print the normal text
                print(f"\n🤖 AI Assistant:\n{reply_text}")
                chat_history.append(AIMessage(content=reply_text))

if __name__ == "__main__":
    asyncio.run(main())