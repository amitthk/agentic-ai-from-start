import openai
import os
from typing import List, Dict, Optional
import json
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class LLMAgent:
    def __init__(self, api_key: Optional[str] = None):
        self.client = openai.OpenAI(
            api_key=api_key or os.getenv("OPENAI_API_KEY")
        )
    
    def chat_completion(self, messages: List[Dict], model: str = "gpt-4") -> str:
        """Basic chat completion"""
        try:
            response = self.client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=0.7,
                max_tokens=1000
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"Error: {str(e)}"
    
    def structured_prompt(self, task: str, context: str) -> str:
        """Create structured prompt for consistent results"""
        messages = [
            {"role": "system", "content": "You are a helpful AI assistant."},
            {"role": "user", "content": f"Task: {task}\nContext: {context}"}
        ]
        return self.chat_completion(messages)
    
    def chat_with_system_prompt(self, system_prompt: str, user_message: str, model: str = "gpt-4") -> str:
        """Chat with custom system prompt"""
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message}
        ]
        return self.chat_completion(messages, model)
    
    def multi_turn_conversation(self, conversation_history: List[Dict], new_message: str) -> str:
        """Continue a multi-turn conversation"""
        messages = conversation_history.copy()
        messages.append({"role": "user", "content": new_message})
        return self.chat_completion(messages)
    
    def structured_output(self, prompt: str, output_format: Dict) -> str:
        """Request structured output in specific format"""
        format_instruction = f"Please respond in the following JSON format: {json.dumps(output_format)}"
        full_prompt = f"{prompt}\n\n{format_instruction}"
        
        messages = [
            {"role": "system", "content": "You are a helpful assistant that always responds in valid JSON format."},
            {"role": "user", "content": full_prompt}
        ]
        return self.chat_completion(messages)

# Example usage and testing
if __name__ == "__main__":
    # Initialize agent (make sure you have OPENAI_API_KEY in your .env file)
    agent = LLMAgent()
    
    # Test basic completion
    print("=== Basic Chat Completion ===")
    messages = [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Explain what an AI agent is in one sentence."}
    ]
    result = agent.chat_completion(messages)
    print(f"Response: {result}")
    
    # Test structured prompt
    print("\n=== Structured Prompt ===")
    result = agent.structured_prompt(
        task="Summarize the key benefits",
        context="AI agents can automate tasks, provide 24/7 availability, and scale efficiently."
    )
    print(f"Response: {result}")
    
    # Test system prompt
    print("\n=== Custom System Prompt ===")
    system_prompt = "You are a Python programming expert. Provide concise, practical advice."
    result = agent.chat_with_system_prompt(
        system_prompt,
        "How do I handle exceptions in Python?"
    )
    print(f"Response: {result}")
    
    # Test structured output
    print("\n=== Structured Output ===")
    output_format = {
        "summary": "brief summary",
        "pros": ["list", "of", "pros"],
        "cons": ["list", "of", "cons"]
    }
    result = agent.structured_output(
        "Analyze the use of Python for AI development",
        output_format
    )
    print(f"Response: {result}")
    
    # Test multi-turn conversation
    print("\n=== Multi-turn Conversation ===")
    conversation = [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "I'm building an AI agent."},
        {"role": "assistant", "content": "That sounds interesting! What kind of AI agent are you planning to build?"}
    ]
    result = agent.multi_turn_conversation(conversation, "I want it to help with customer service.")
    print(f"Response: {result}")
