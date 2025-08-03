import json
import openai
from typing import List, Dict, Callable, Any
import os
from dotenv import load_dotenv

load_dotenv()

class FunctionCallingAgent:
    def __init__(self, openai_client=None):
        self.client = openai_client or openai.OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        self.available_functions = {}
    
    def register_function(self, name: str, func: Callable, description: str, parameters: Dict):
        """Register a function that the agent can call"""
        self.available_functions[name] = {
            "function": func,
            "description": description,
            "parameters": parameters
        }
    
    def get_function_definitions(self) -> List[Dict]:
        """Get OpenAI function definitions"""
        functions = []
        for name, info in self.available_functions.items():
            functions.append({
                "name": name,
                "description": info["description"],
                "parameters": info["parameters"]
            })
        return functions
    
    def execute_with_tools(self, user_message: str) -> str:
        """Execute agent with function calling capability"""
        messages = [{"role": "user", "content": user_message}]
        
        response = self.client.chat.completions.create(
            model="gpt-4",
            messages=messages,
            functions=self.get_function_definitions(),
            function_call="auto"
        )
        
        message = response.choices[0].message
        
        if message.function_call:
            # Execute the function
            function_name = message.function_call.name
            function_args = json.loads(message.function_call.arguments)
            
            if function_name in self.available_functions:
                function_result = self.available_functions[function_name]["function"](**function_args)
                
                # Add function result to conversation
                messages.append({
                    "role": "function",
                    "name": function_name,
                    "content": str(function_result)
                })
                
                # Get final response
                final_response = self.client.chat.completions.create(
                    model="gpt-4",
                    messages=messages
                )
                
                return final_response.choices[0].message.content
        
        return message.content

# Example functions to register
def get_weather(location: str) -> str:
    """Mock weather function"""
    return f"The weather in {location} is sunny, 72°F"

def calculate(expression: str) -> float:
    """Safe calculator function"""
    try:
        # In production, use a safe evaluator
        result = eval(expression)
        return result
    except:
        return "Calculation error"

def search_web(query: str) -> str:
    """Mock web search function"""
    return f"Search results for '{query}': Found 10 relevant articles"

def send_email(to: str, subject: str, body: str) -> str:
    """Mock email function"""
    return f"Email sent to {to} with subject '{subject}'"

def read_file_content(file_path: str) -> str:
    """Read file content function"""
    try:
        with open(file_path, 'r') as f:
            content = f.read()[:500]  # Limit content length
        return f"File content: {content}"
    except Exception as e:
        return f"Error reading file: {str(e)}"

# Example usage
if __name__ == "__main__":
    # Create agent
    agent = FunctionCallingAgent()
    
    # Register functions
    agent.register_function(
        name="get_weather",
        func=get_weather,
        description="Get current weather for a location",
        parameters={
            "type": "object",
            "properties": {
                "location": {"type": "string", "description": "City name"}
            },
            "required": ["location"]
        }
    )
    
    agent.register_function(
        name="calculate",
        func=calculate,
        description="Perform mathematical calculations",
        parameters={
            "type": "object",
            "properties": {
                "expression": {"type": "string", "description": "Mathematical expression to evaluate"}
            },
            "required": ["expression"]
        }
    )
    
    agent.register_function(
        name="search_web",
        func=search_web,
        description="Search the web for information",
        parameters={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query"}
            },
            "required": ["query"]
        }
    )
    
    agent.register_function(
        name="send_email",
        func=send_email,
        description="Send an email",
        parameters={
            "type": "object",
            "properties": {
                "to": {"type": "string", "description": "Recipient email address"},
                "subject": {"type": "string", "description": "Email subject"},
                "body": {"type": "string", "description": "Email body"}
            },
            "required": ["to", "subject", "body"]
        }
    )
    
    # Test the agent
    print("=== Function Calling Agent Test ===")
    
    # Test queries
    test_queries = [
        "What's the weather like in New York?",
        "Calculate 25 * 4 + 10",
        "Search for information about AI agents",
        "Send an email to john@example.com with subject 'Meeting' and body 'Let's meet tomorrow'"
    ]
    
    for query in test_queries:
        print(f"\nQuery: {query}")
        try:
            result = agent.execute_with_tools(query)
            print(f"Result: {result}")
        except Exception as e:
            print(f"Error: {e}")
    
    print(f"\nRegistered functions: {list(agent.available_functions.keys())}")
