from agent_base import Agent, AgentAction, AgentState
from typing import Dict, Any
import json
from datetime import datetime

class SimpleTaskAgent(Agent):
    """Simple agent that can execute basic tasks"""
    
    def __init__(self, name: str, llm_client=None):
        super().__init__(name)
        self.llm = llm_client
        self.tools = {
            "think": self._think_tool,
            "search": self._search_tool,
            "calculate": self._calculate_tool,
            "write": self._write_tool
        }
    
    def perceive(self, environment: Dict) -> Dict:
        """Extract relevant information from environment"""
        perception = {
            "task": environment.get("task", ""),
            "available_tools": list(self.tools.keys()),
            "context": environment.get("context", ""),
            "constraints": environment.get("constraints", [])
        }
        
        self.add_memory(f"Perceived environment: {perception}", "observation")
        return perception
    
    def decide(self, perception: Dict) -> AgentAction:
        """Decide on action based on perception"""
        task = perception["task"]
        available_tools = perception["available_tools"]
        context = perception["context"]
        
        # Simple rule-based decision making
        if "calculate" in task.lower() or "math" in task.lower():
            tool = "calculate"
            params = {"expression": task}
        elif "search" in task.lower() or "find" in task.lower():
            tool = "search"
            params = {"query": task}
        elif "write" in task.lower() or "create" in task.lower():
            tool = "write"
            params = {"content": task}
        else:
            tool = "think"
            params = {"topic": task}
        
        action = AgentAction(
            name=tool,
            parameters=params,
            timestamp=datetime.now().isoformat()
        )
        
        self.add_memory(f"Decided on action: {action.name}", "thought")
        return action
    
    def act(self, action: AgentAction) -> Dict:
        """Execute the decided action"""
        if action.name in self.tools:
            try:
                result = self.tools[action.name](action.parameters)
                self.add_memory(f"Executed {action.name} successfully", "result")
                return {"success": True, "result": result, "action": action.name}
            except Exception as e:
                error_msg = f"Error executing {action.name}: {str(e)}"
                self.add_memory(error_msg, "result", importance=0.8)
                return {"success": False, "error": str(e), "action": action.name}
        else:
            error_msg = f"Unknown action: {action.name}"
            self.add_memory(error_msg, "result", importance=0.8)
            return {"success": False, "error": error_msg}
    
    def _think_tool(self, params: Dict) -> str:
        """Simple thinking tool"""
        topic = params.get("topic", "general topic")
        return f"I'm thinking about: {topic}. This requires careful consideration of multiple factors."
    
    def _search_tool(self, params: Dict) -> str:
        """Mock search tool"""
        query = params.get("query", "")
        return f"Search results for '{query}': Found 3 relevant results about {query}."
    
    def _calculate_tool(self, params: Dict) -> str:
        """Simple calculator tool"""
        expression = params.get("expression", "0")
        try:
            # Extract numbers for simple calculation
            if "+" in expression:
                parts = expression.split("+")
                if len(parts) == 2:
                    num1 = float(parts[0].strip())
                    num2 = float(parts[1].strip())
                    result = num1 + num2
                    return f"Calculation: {num1} + {num2} = {result}"
            elif "*" in expression:
                parts = expression.split("*")
                if len(parts) == 2:
                    num1 = float(parts[0].strip())
                    num2 = float(parts[1].strip())
                    result = num1 * num2
                    return f"Calculation: {num1} * {num2} = {result}"
            
            return f"Calculation not supported for: {expression}"
        except:
            return f"Error in calculation: {expression}"
    
    def _write_tool(self, params: Dict) -> str:
        """Simple writing tool"""
        content = params.get("content", "")
        return f"Written content about: {content}. This would be a detailed response about the topic."

class GoalOrientedAgent(SimpleTaskAgent):
    """Agent that works towards specific goals"""
    
    def __init__(self, name: str, llm_client=None):
        super().__init__(name, llm_client)
        self.goals = []
        self.current_goal = None
        self.goal_progress = {}
    
    def set_goal(self, goal: str, priority: int = 1):
        """Set a goal for the agent"""
        goal_obj = {
            "id": len(self.goals),
            "description": goal,
            "priority": priority,
            "status": "active",
            "created": datetime.now().isoformat(),
            "progress": 0.0
        }
        
        self.goals.append(goal_obj)
        self.current_goal = goal_obj
        self.add_memory(f"New goal set: {goal}", "thought", importance=0.9)
        
        return goal_obj["id"]
    
    def update_goal_progress(self, goal_id: int, progress: float):
        """Update progress on a goal"""
        if goal_id < len(self.goals):
            self.goals[goal_id]["progress"] = min(progress, 1.0)
            if progress >= 1.0:
                self.goals[goal_id]["status"] = "completed"
                self.add_memory(f"Goal completed: {self.goals[goal_id]['description']}", "result", importance=1.0)
    
    def get_active_goals(self):
        """Get all active goals"""
        return [goal for goal in self.goals if goal["status"] == "active"]
    
    def decide(self, perception: Dict) -> AgentAction:
        """Enhanced decision making based on current goals"""
        # If we have an active goal, factor it into decision making
        if self.current_goal and self.current_goal["status"] == "active":
            goal_description = self.current_goal["description"]
            
            # Modify the task to align with the goal
            original_task = perception["task"]
            goal_aware_task = f"Working towards goal '{goal_description}': {original_task}"
            
            # Update perception with goal context
            perception["task"] = goal_aware_task
            perception["current_goal"] = goal_description
        
        return super().decide(perception)
    
    def act(self, action: AgentAction) -> Dict:
        """Enhanced action execution with goal tracking"""
        result = super().act(action)
        
        # Update goal progress if action was successful
        if result.get("success") and self.current_goal:
            current_progress = self.current_goal["progress"]
            new_progress = min(current_progress + 0.1, 1.0)  # Simple progress increment
            self.update_goal_progress(self.current_goal["id"], new_progress)
        
        return result

# Example usage and testing
if __name__ == "__main__":
    print("=== Testing Simple Task Agent ===")
    
    # Create and test simple agent
    agent = SimpleTaskAgent("SimpleAgent")
    
    # Test different types of tasks
    environments = [
        {"task": "calculate 15 + 25", "context": "math problem"},
        {"task": "search for information about AI", "context": "research task"},
        {"task": "write a summary about agents", "context": "writing task"},
        {"task": "think about the future of AI", "context": "philosophical task"}
    ]
    
    for env in environments:
        print(f"\nTesting task: {env['task']}")
        result = agent.run_cycle(env)
        print(f"Result: {result}")
        print(f"Agent state: {agent.state.value}")
    
    print(f"\nAgent status: {agent.get_status()}")
    print(f"Recent memories: {len(agent.get_recent_memories())}")
    
    print("\n=== Testing Goal-Oriented Agent ===")
    
    # Create and test goal-oriented agent
    goal_agent = GoalOrientedAgent("GoalAgent")
    
    # Set a goal
    goal_id = goal_agent.set_goal("Learn about AI agent architectures", priority=1)
    print(f"Set goal with ID: {goal_id}")
    
    # Execute tasks related to the goal
    goal_environments = [
        {"task": "search for agent architecture patterns", "context": "research"},
        {"task": "think about different agent types", "context": "analysis"},
        {"task": "write notes about agent design", "context": "documentation"}
    ]
    
    for env in goal_environments:
        print(f"\nExecuting goal-related task: {env['task']}")
        result = goal_agent.run_cycle(env)
        print(f"Result: {result}")
        print(f"Goal progress: {goal_agent.current_goal['progress']:.1%}")
    
    print(f"\nActive goals: {len(goal_agent.get_active_goals())}")
    print(f"Current goal status: {goal_agent.current_goal['status']}")
