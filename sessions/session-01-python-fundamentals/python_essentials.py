# Essential Python for AI Agents
import requests
import json
import asyncio
from typing import Dict, List, Optional

# Basic HTTP requests
def make_api_call(url: str, params: Dict = None) -> Dict:
    """Basic API call function"""
    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as e:
        print(f"API call failed: {e}")
        return {}

# File operations for agents
def read_config(file_path: str) -> Dict:
    """Read configuration from JSON file"""
    with open(file_path, 'r') as f:
        return json.load(f)

def log_agent_action(action: str, result: str):
    """Log agent actions"""
    with open('agent_log.txt', 'a') as f:
        f.write(f"{action}: {result}\n")

# Example usage
if __name__ == "__main__":
    # Example API call
    result = make_api_call("https://jsonplaceholder.typicode.com/users/1")
    print(f"API result: {result}")
    
    # Example logging
    log_agent_action("test_action", "successful completion")
    
    # Example config reading (create a sample config first)
    sample_config = {"api_key": "your-key-here", "model": "gpt-4"}
    with open("config.json", "w") as f:
        json.dump(sample_config, f)
    
    config = read_config("config.json")
    print(f"Config loaded: {config}")
