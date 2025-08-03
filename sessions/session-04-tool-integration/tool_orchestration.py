from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
import requests
import json
import os

class Tool(ABC):
    """Abstract base class for all tools"""
    
    @property
    @abstractmethod
    def name(self) -> str:
        """Tool name"""
        pass
    
    @property
    @abstractmethod
    def description(self) -> str:
        """Tool description"""
        pass
    
    @property
    @abstractmethod
    def parameters(self) -> Dict[str, Any]:
        """Tool parameters schema"""
        pass
    
    @abstractmethod
    def execute(self, **kwargs) -> Any:
        """Execute the tool"""
        pass

class WebSearchTool(Tool):
    """Tool for searching the web"""
    
    @property
    def name(self) -> str:
        return "web_search"
    
    @property
    def description(self) -> str:
        return "Search the web for information on any topic"
    
    @property
    def parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The search query"
                },
                "num_results": {
                    "type": "integer",
                    "description": "Number of results to return",
                    "default": 5
                }
            },
            "required": ["query"]
        }
    
    def execute(self, query: str, num_results: int = 5) -> str:
        """Execute web search"""
        # Mock implementation - in real scenario, use actual search API
        results = [
            f"Result {i+1}: Information about {query} from source {i+1}"
            for i in range(num_results)
        ]
        return "\n".join(results)

class FileReaderTool(Tool):
    """Tool for reading file contents"""
    
    @property
    def name(self) -> str:
        return "read_file"
    
    @property
    def description(self) -> str:
        return "Read the contents of a file"
    
    @property
    def parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Path to the file to read"
                },
                "max_chars": {
                    "type": "integer",
                    "description": "Maximum characters to read",
                    "default": 1000
                }
            },
            "required": ["file_path"]
        }
    
    def execute(self, file_path: str, max_chars: int = 1000) -> str:
        """Read file contents"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read(max_chars)
            return f"File contents ({len(content)} chars):\n{content}"
        except FileNotFoundError:
            return f"Error: File '{file_path}' not found"
        except Exception as e:
            return f"Error reading file: {str(e)}"

class FileWriterTool(Tool):
    """Tool for writing to files"""
    
    @property
    def name(self) -> str:
        return "write_file"
    
    @property
    def description(self) -> str:
        return "Write content to a file"
    
    @property
    def parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Path to the file to write"
                },
                "content": {
                    "type": "string",
                    "description": "Content to write to the file"
                },
                "mode": {
                    "type": "string",
                    "description": "Write mode: 'w' for overwrite, 'a' for append",
                    "default": "w"
                }
            },
            "required": ["file_path", "content"]
        }
    
    def execute(self, file_path: str, content: str, mode: str = "w") -> str:
        """Write content to file"""
        try:
            with open(file_path, mode, encoding='utf-8') as f:
                f.write(content)
            return f"Successfully wrote {len(content)} characters to '{file_path}'"
        except Exception as e:
            return f"Error writing file: {str(e)}"

class EmailTool(Tool):
    """Tool for sending emails"""
    
    @property
    def name(self) -> str:
        return "send_email"
    
    @property
    def description(self) -> str:
        return "Send an email to specified recipients"
    
    @property
    def parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "to": {
                    "type": "string",
                    "description": "Recipient email address"
                },
                "subject": {
                    "type": "string",
                    "description": "Email subject"
                },
                "body": {
                    "type": "string",
                    "description": "Email body content"
                },
                "cc": {
                    "type": "string",
                    "description": "CC email addresses (comma-separated)",
                    "default": ""
                }
            },
            "required": ["to", "subject", "body"]
        }
    
    def execute(self, to: str, subject: str, body: str, cc: str = "") -> str:
        """Send email (mock implementation)"""
        # Mock implementation - in real scenario, use SMTP or email service API
        recipients = [to]
        if cc:
            recipients.extend([email.strip() for email in cc.split(",")])
        
        return f"Email sent successfully!\nTo: {', '.join(recipients)}\nSubject: {subject}\nBody: {body[:100]}..."

class WeatherTool(Tool):
    """Tool for getting weather information"""
    
    @property
    def name(self) -> str:
        return "get_weather"
    
    @property
    def description(self) -> str:
        return "Get current weather information for a location"
    
    @property
    def parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "location": {
                    "type": "string",
                    "description": "City name or location"
                },
                "units": {
                    "type": "string",
                    "description": "Temperature units: 'celsius' or 'fahrenheit'",
                    "default": "celsius"
                }
            },
            "required": ["location"]
        }
    
    def execute(self, location: str, units: str = "celsius") -> str:
        """Get weather information"""
        # Mock implementation - in real scenario, use weather API
        temp_c = 22
        temp_f = temp_c * 9/5 + 32
        
        if units == "fahrenheit":
            temp_display = f"{temp_f:.1f}°F"
        else:
            temp_display = f"{temp_c}°C"
        
        return f"Weather in {location}: Sunny, {temp_display}, Humidity: 65%, Wind: 10 km/h"

class CalculatorTool(Tool):
    """Tool for mathematical calculations"""
    
    @property
    def name(self) -> str:
        return "calculate"
    
    @property
    def description(self) -> str:
        return "Perform mathematical calculations"
    
    @property
    def parameters(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "Mathematical expression to evaluate (e.g., '2+2', '10*5', 'sqrt(16)')"
                }
            },
            "required": ["expression"]
        }
    
    def execute(self, expression: str) -> str:
        """Calculate mathematical expression"""
        try:
            # Safe evaluation - restrict to basic operations
            allowed_names = {
                "abs": abs, "round": round, "min": min, "max": max,
                "sum": sum, "pow": pow, "sqrt": lambda x: x**0.5,
                "sin": lambda x: __import__("math").sin(x),
                "cos": lambda x: __import__("math").cos(x),
                "tan": lambda x: __import__("math").tan(x),
                "log": lambda x: __import__("math").log(x),
                "pi": __import__("math").pi,
                "e": __import__("math").e
            }
            
            # Remove potentially dangerous operations
            code = compile(expression, "<string>", "eval")
            result = eval(code, {"__builtins__": {}}, allowed_names)
            return f"Result: {result}"
        except Exception as e:
            return f"Calculation error: {str(e)}"

class ToolManager:
    """Manages a collection of tools"""
    
    def __init__(self):
        self.tools: Dict[str, Tool] = {}
    
    def register_tool(self, tool: Tool):
        """Register a tool"""
        self.tools[tool.name] = tool
    
    def get_tool(self, name: str) -> Optional[Tool]:
        """Get a tool by name"""
        return self.tools.get(name)
    
    def list_tools(self) -> List[str]:
        """List all available tools"""
        return list(self.tools.keys())
    
    def get_tool_definitions(self) -> List[Dict[str, Any]]:
        """Get tool definitions for OpenAI function calling"""
        definitions = []
        for tool in self.tools.values():
            definitions.append({
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters
            })
        return definitions
    
    def execute_tool(self, tool_name: str, **kwargs) -> Any:
        """Execute a tool with given parameters"""
        tool = self.get_tool(tool_name)
        if not tool:
            raise ValueError(f"Tool '{tool_name}' not found")
        
        return tool.execute(**kwargs)

# Example usage
if __name__ == "__main__":
    # Create tool manager
    tool_manager = ToolManager()
    
    # Register tools
    tools = [
        WebSearchTool(),
        FileReaderTool(),
        FileWriterTool(),
        EmailTool(),
        WeatherTool(),
        CalculatorTool()
    ]
    
    for tool in tools:
        tool_manager.register_tool(tool)
    
    print("=== Tool System Test ===")
    print(f"Registered tools: {tool_manager.list_tools()}")
    
    # Test each tool
    test_cases = [
        ("web_search", {"query": "Python programming", "num_results": 3}),
        ("get_weather", {"location": "San Francisco", "units": "fahrenheit"}),
        ("calculate", {"expression": "2**8 + sqrt(16)"}),
        ("write_file", {"file_path": "test_output.txt", "content": "Hello from AI agent!"}),
        ("read_file", {"file_path": "test_output.txt"}),
        ("send_email", {"to": "test@example.com", "subject": "Test", "body": "This is a test email"})
    ]
    
    for tool_name, params in test_cases:
        print(f"\n--- Testing {tool_name} ---")
        try:
            result = tool_manager.execute_tool(tool_name, **params)
            print(f"Result: {result}")
        except Exception as e:
            print(f"Error: {e}")
    
    # Show tool definitions for OpenAI
    print("\n=== Tool Definitions for OpenAI ===")
    definitions = tool_manager.get_tool_definitions()
    for definition in definitions:
        print(f"Tool: {definition['name']}")
        print(f"Description: {definition['description']}")
        print(f"Parameters: {json.dumps(definition['parameters'], indent=2)}")
        print("---")
