# 📡 Nexlink Telecom - Autonomous MCP Agent

An intelligent, autonomous Network Operations Center (NOC) assistant designed for a fictional telecom company. This project demonstrates the implementation of the **Model Context Protocol (MCP)** to connect a local Large Language Model (Mistral via Ollama) with external tools and a local SQLite database.

## ✨ Key Features
* **Dynamic Tool Calling:** The AI agent can autonomously decide when and how to use server-side tools based on natural language inputs.
* **Human-in-the-Loop (Elicitation):** Critical actions (like upgrading bandwidth) are intercepted by the client, requiring explicit human authorization before execution.
* **Defensive Tool Design:** The server strictly validates inputs (e.g., rejecting string names when IDs are required) to prevent AI hallucinations from corrupting the database.
* **Stateful Conversations:** Built with LangChain to maintain chat history and context across multiple interactions.
* **Serverless Database:** Utilizes SQLite to manage customers, network nodes, and services directly within the project.

## 🛠️ Tech Stack
* **Language:** Python 3.12
* **AI / LLM:** Ollama (Mistral 7B)
* **Frameworks:** LangChain, MCP (Model Context Protocol SDK)
* **Database:** SQLite
* **Communication:** Standard I/O (stdio) for secure Server-Client interaction

## 🚀 How It Works
1. The Engineer chats with the Agent via the terminal.
2. The Agent processes the request and calls the appropriate MCP tool (e.g., `get_customer_network_status` or `run_network_diagnostic`).
3. The Server executes the tool against the SQLite database and returns the result.
4. For restricted actions (`upgrade_bandwidth`), the Client halts execution and demands a `YES` prompt from the engineer.