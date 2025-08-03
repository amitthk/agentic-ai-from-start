from langchain.agents import Tool, AgentExecutor, create_react_agent
from langchain.prompts import PromptTemplate
from langchain import hub
from langchain.llms import OpenAI
from langchain.memory import ConversationBufferMemory
from langchain.agents import ConversationalChatAgent
import requests
import os
from dotenv import load_dotenv
from typing import List

load_dotenv()

class LangChainToolAgent:
    """LangChain agent with tool integration capabilities"""
    
    def __init__(self, openai_api_key: str = None):
        self.api_key = openai_api_key or os.getenv("OPENAI_API_KEY")
        self.llm = OpenAI(openai_api_key=self.api_key, temperature=0)
        self.tools = self._create_tools()
    
    def _create_tools(self) -> List[Tool]:
        """Create tools for the agent"""
        
        def search_tool(query: str) -> str:
            """Search for information"""
            # Mock search - replace with real API in production
            return f"Search results for '{query}': Found relevant information about {query}. Key points include definitions, applications, and recent developments in the field."
        
        def calculator_tool(expression: str) -> str:
            """Calculate mathematical expressions"""
            try:
                # In production, use a safer evaluator
                result = eval(expression)
                return f"The result is: {result}"
            except Exception as e:
                return f"Calculation error: {str(e)}"
        
        def weather_tool(location: str) -> str:
            """Get weather information"""
            # Mock weather API - replace with real API
            return f"Weather in {location}: Sunny, 72°F (22°C), Light winds from the west at 5 mph, Humidity: 45%"
        
        def file_reader_tool(filename: str) -> str:
            """Read file contents"""
            try:
                with open(filename, 'r', encoding='utf-8') as f:
                    content = f.read()[:500]  # Limit content length
                return f"File content (first 500 chars): {content}"
            except FileNotFoundError:
                return f"Error: File '{filename}' not found"
            except Exception as e:
                return f"Error reading file: {str(e)}"
        
        def translator_tool(text: str, target_language: str = "spanish") -> str:
            """Translate text to another language"""
            # Mock translation - replace with real translation API
            translations = {
                "hello": {"spanish": "hola", "french": "bonjour", "german": "hallo"},
                "goodbye": {"spanish": "adiós", "french": "au revoir", "german": "auf wiedersehen"},
                "thank you": {"spanish": "gracias", "french": "merci", "german": "danke"}
            }
            
            text_lower = text.lower()
            if text_lower in translations and target_language in translations[text_lower]:
                return f"'{text}' in {target_language} is: {translations[text_lower][target_language]}"
            else:
                return f"Translation of '{text}' to {target_language}: [Mock translation would be provided by real API]"
        
        def email_tool(recipient: str, subject: str, message: str) -> str:
            """Send email (mock implementation)"""
            return f"Email sent successfully!\nTo: {recipient}\nSubject: {subject}\nMessage: {message[:100]}..."
        
        return [
            Tool(
                name="Search",
                func=search_tool,
                description="Search for information on any topic. Input should be a search query string."
            ),
            Tool(
                name="Calculator",
                func=calculator_tool,
                description="Calculate mathematical expressions. Input should be a mathematical expression as a string."
            ),
            Tool(
                name="Weather",
                func=weather_tool,
                description="Get current weather for a location. Input should be a city name or location."
            ),
            Tool(
                name="FileReader",
                func=file_reader_tool,
                description="Read contents of a text file. Input should be the file path."
            ),
            Tool(
                name="Translator",
                func=translator_tool,
                description="Translate text to another language. Input should be 'text|target_language' format."
            ),
            Tool(
                name="EmailSender",
                func=email_tool,
                description="Send an email. Input should be 'recipient|subject|message' format."
            )
        ]
    
    def create_react_agent(self):
        """Create a ReAct agent with tools"""
        try:
            # Try to get ReAct prompt from hub
            prompt = hub.pull("hwchase17/react")
        except:
            # Fallback to manual prompt if hub is not accessible
            prompt = PromptTemplate.from_template("""
Answer the following questions as best you can. You have access to the following tools:

{tools}

Use the following format:

Question: the input question you must answer
Thought: you should always think about what to do
Action: the action to take, should be one of [{tool_names}]
Action Input: the input to the action
Observation: the result of the action
... (this Thought/Action/Action Input/Observation can repeat N times)
Thought: I now know the final answer
Final Answer: the final answer to the original input question

Begin!

Question: {input}
Thought:{agent_scratchpad}
""")
        
        # Create agent
        agent = create_react_agent(self.llm, self.tools, prompt)
        
        # Create executor
        agent_executor = AgentExecutor(
            agent=agent,
            tools=self.tools,
            verbose=True,
            max_iterations=5,
            handle_parsing_errors=True
        )
        
        return agent_executor
    
    def run_agent(self, query: str) -> str:
        """Run the agent with a query"""
        agent_executor = self.create_react_agent()
        
        try:
            result = agent_executor.invoke({"input": query})
            return result.get("output", "No output generated")
        except Exception as e:
            return f"Agent execution error: {str(e)}"

class CustomAgentPrompt:
    """Custom prompt templates for specialized agents"""
    
    @staticmethod
    def create_research_agent_prompt():
        """Create a prompt for a research agent"""
        template = """
You are a research assistant agent. Your job is to help users find and analyze information comprehensively.

You have access to the following tools:
{tools}

Use the following format:

Question: the input question you must answer
Thought: you should always think about what to do
Action: the action to take, should be one of [{tool_names}]
Action Input: the input to the action
Observation: the result of the action
... (this Thought/Action/Action Input/Observation can repeat N times)
Thought: I now know the final answer
Final Answer: the final answer to the original input question

Always provide sources and be thorough in your research.

Begin!

Question: {input}
Thought: {agent_scratchpad}
"""
        
        return PromptTemplate(
            template=template,
            input_variables=["input", "agent_scratchpad", "tools", "tool_names"]
        )
    
    @staticmethod
    def create_analysis_agent_prompt():
        """Create a prompt for a data analysis agent"""
        template = """
You are a data analysis agent. You excel at breaking down complex problems and providing detailed analysis.

Available tools:
{tools}

Format:
Question: {input}
Analysis Approach: [Describe your approach]
Action: [{tool_names}]
Action Input: [specific input]
Observation: [result]
Conclusion: [your analysis and findings]

Question: {input}
Analysis Approach: {agent_scratchpad}
"""
        
        return PromptTemplate(
            template=template,
            input_variables=["input", "agent_scratchpad", "tools", "tool_names"]
        )

class MemoryAgent:
    """Agent with conversation memory capabilities"""
    
    def __init__(self, openai_api_key: str = None):
        self.api_key = openai_api_key or os.getenv("OPENAI_API_KEY")
        self.llm = OpenAI(openai_api_key=self.api_key, temperature=0.7)
        self.tools = LangChainToolAgent(openai_api_key)._create_tools()
        self.memory = ConversationBufferMemory(
            memory_key="chat_history",
            return_messages=True
        )
    
    def create_conversational_agent(self):
        """Create agent with conversation memory"""
        try:
            agent = ConversationalChatAgent.from_llm_and_tools(
                llm=self.llm,
                tools=self.tools,
                verbose=True
            )
            
            return AgentExecutor.from_agent_and_tools(
                agent=agent,
                tools=self.tools,
                memory=self.memory,
                verbose=True,
                max_iterations=3
            )
        except Exception as e:
            print(f"Error creating conversational agent: {e}")
            return None
    
    def chat(self, message: str) -> str:
        """Have a conversation with the agent"""
        agent_executor = self.create_conversational_agent()
        
        if agent_executor:
            try:
                result = agent_executor.run(input=message)
                return result
            except Exception as e:
                return f"Chat error: {str(e)}"
        else:
            return "Agent could not be created"
    
    def get_conversation_history(self) -> str:
        """Get the conversation history"""
        return self.memory.buffer

class SpecializedAgents:
    """Collection of specialized agent implementations"""
    
    def __init__(self, openai_api_key: str = None):
        self.api_key = openai_api_key or os.getenv("OPENAI_API_KEY")
        self.llm = OpenAI(openai_api_key=self.api_key, temperature=0.3)
    
    def create_code_assistant_agent(self):
        """Create a coding assistant agent"""
        def code_executor_tool(code: str) -> str:
            """Execute Python code safely"""
            try:
                # In production, use a sandboxed environment
                result = eval(code) if "=" not in code else exec(code)
                return f"Code executed successfully. Result: {result}"
            except Exception as e:
                return f"Code execution error: {str(e)}"
        
        def code_explainer_tool(code: str) -> str:
            """Explain what code does"""
            return f"Code analysis: This code appears to perform operations related to {code[:50]}..."
        
        tools = [
            Tool(
                name="CodeExecutor",
                func=code_executor_tool,
                description="Execute Python code. Input should be valid Python code."
            ),
            Tool(
                name="CodeExplainer", 
                func=code_explainer_tool,
                description="Explain what code does. Input should be code to analyze."
            )
        ]
        
        template = """
You are a coding assistant. Help users with programming tasks.

Tools: {tools}
Tool Names: {tool_names}

Question: {input}
{agent_scratchpad}
"""
        
        prompt = PromptTemplate.from_template(template)
        agent = create_react_agent(self.llm, tools, prompt)
        
        return AgentExecutor(
            agent=agent,
            tools=tools,
            verbose=True,
            max_iterations=3
        )

# Usage examples and testing
if __name__ == "__main__":
    print("=== LangChain Agent & Tools Examples ===")
    
    # Test basic tool agent
    tool_agent = LangChainToolAgent()
    
    print("\n1. Basic Tool Agent Test")
    test_queries = [
        "What's 25 * 4 + 10?",
        "Search for information about machine learning",
        "What's the weather like in Paris?",
        "Translate 'hello' to spanish"
    ]
    
    for query in test_queries:
        print(f"\nQuery: {query}")
        try:
            result = tool_agent.run_agent(query)
            print(f"Result: {result}")
        except Exception as e:
            print(f"Error: {e}")
    
    print("\n2. Memory Agent Test")
    memory_agent = MemoryAgent()
    
    # Simulate conversation
    responses = []
    conversation = [
        "Hi, my name is Alice and I work as a data scientist",
        "What's 15 * 8?",
        "What did I tell you about my profession?"
    ]
    
    for message in conversation:
        print(f"\nUser: {message}")
        response = memory_agent.chat(message)
        print(f"Agent: {response}")
        responses.append(response)
    
    print(f"\nConversation History: {memory_agent.get_conversation_history()}")
    
    print("\n3. Specialized Agent Test")
    specialized = SpecializedAgents()
    code_agent = specialized.create_code_assistant_agent()
    
    try:
        code_result = code_agent.invoke({"input": "Explain what this code does: for i in range(5): print(i)"})
        print(f"Code Assistant Result: {code_result}")
    except Exception as e:
        print(f"Code assistant error: {e}")
    
    print("\n=== LangChain Agents & Tools Complete ===")
