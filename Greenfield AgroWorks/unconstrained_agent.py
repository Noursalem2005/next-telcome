import ollama

tools_description = """
Available Tools:
1. increase_irrigation(): use when soil is dry.
2. send_fertilizer(): use when plant lacks nutrients (yellow leaves, no spots).
3. send_pesticide(): use when disease/spots are present.
4. send_agronomist(): use when situation is unknown or highly critical.
"""

def unconstrained_agent(report_text):
    print("--- Unconstrained ReAct Agent Starting ---")
    
    system_prompt = f"""
    You are an agricultural AI assistant. You solve problems using a Thought/Action/Observation loop.
    {tools_description}
    Format your response EXACTLY like this:
    Thought: your reasoning
    Action: tool_name
    
    If you have your final answer, use:
    Thought: I know what to do
    Final Answer: your decision
    """
    
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Farmer report: {report_text}"}
    ]
    
    while True:
        response = ollama.chat(model='mistral', messages=messages)
        reply = response['message']['content']
        print(f"\nModel Reply:\n{reply}")
        
        messages.append({"role": "assistant", "content": reply})
        
        if "Final Answer:" in reply:
            print("\n>>> Agent finished its task.")
            break
            
        if "Action:" in reply:
            # Mocking the observation
            action = reply.split("Action:")[-1].strip()
            observation = f"System executed {action}. Condition updated."
            print(f"Observation: {observation}")
            messages.append({"role": "user", "content": f"Observation: {observation}"})

# Test Input
report = "Leaves are yellow, soil is low moisture, temp is 38, brown spots are present."
unconstrained_agent(report)