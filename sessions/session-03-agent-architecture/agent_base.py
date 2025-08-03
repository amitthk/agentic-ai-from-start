from abc import ABC, abstractmethod
from enum import Enum
from dataclasses import dataclass
from typing import Any, Dict, List, Optional
from datetime import datetime

class AgentState(Enum):
    """Possible states for an agent"""
    IDLE = "idle"
    THINKING = "thinking"
    ACTING = "acting"
    COMPLETE = "complete"
    ERROR = "error"

@dataclass
class AgentAction:
    """Represents an action taken by an agent"""
    name: str
    parameters: Dict[str, Any]
    timestamp: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "parameters": self.parameters,
            "timestamp": self.timestamp
        }

@dataclass
class AgentMemory:
    """Represents a memory entry for an agent"""
    content: str
    memory_type: str  # "observation", "thought", "action", "result"
    timestamp: str
    importance: float = 0.5
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "content": self.content,
            "memory_type": self.memory_type,
            "timestamp": self.timestamp,
            "importance": self.importance
        }

class Agent(ABC):
    """Base class for all agents"""
    
    def __init__(self, name: str):
        self.name = name
        self.state = AgentState.IDLE
        self.memory: List[AgentMemory] = []
        self.actions_taken: List[AgentAction] = []
        self.current_task = None
        
    @abstractmethod
    def perceive(self, environment: Dict) -> Dict:
        """Perceive the current environment"""
        pass
    
    @abstractmethod
    def decide(self, perception: Dict) -> AgentAction:
        """Decide what action to take"""
        pass
    
    @abstractmethod
    def act(self, action: AgentAction) -> Dict:
        """Execute the decided action"""
        pass
    
    def add_memory(self, content: str, memory_type: str, importance: float = 0.5):
        """Add a memory entry"""
        memory = AgentMemory(
            content=content,
            memory_type=memory_type,
            timestamp=datetime.now().isoformat(),
            importance=importance
        )
        self.memory.append(memory)
        
        # Keep only recent memories (last 100)
        if len(self.memory) > 100:
            self.memory = self.memory[-100:]
    
    def get_recent_memories(self, count: int = 10, memory_type: str = None) -> List[AgentMemory]:
        """Get recent memories, optionally filtered by type"""
        memories = self.memory
        
        if memory_type:
            memories = [m for m in memories if m.memory_type == memory_type]
        
        return memories[-count:] if memories else []
    
    def run_cycle(self, environment: Dict) -> Dict:
        """Main agent loop: perceive -> decide -> act"""
        try:
            self.state = AgentState.THINKING
            self.add_memory(f"Starting cycle with environment: {environment}", "observation")
            
            # Perceive
            perception = self.perceive(environment)
            self.add_memory(f"Perceived: {perception}", "observation")
            
            # Decide
            action = self.decide(perception)
            self.add_memory(f"Decided on action: {action.name}", "thought")
            
            # Act
            self.state = AgentState.ACTING
            result = self.act(action)
            self.add_memory(f"Action result: {result}", "result")
            
            self.actions_taken.append(action)
            self.state = AgentState.COMPLETE
            
            return result
            
        except Exception as e:
            self.state = AgentState.ERROR
            error_msg = f"Error in agent cycle: {str(e)}"
            self.add_memory(error_msg, "result", importance=0.8)
            return {"error": str(e)}
    
    def get_status(self) -> Dict[str, Any]:
        """Get current agent status"""
        return {
            "name": self.name,
            "state": self.state.value,
            "memory_count": len(self.memory),
            "actions_taken": len(self.actions_taken),
            "current_task": self.current_task
        }
    
    def reset(self):
        """Reset agent to initial state"""
        self.state = AgentState.IDLE
        self.memory.clear()
        self.actions_taken.clear()
        self.current_task = None

class PlanningAgent(Agent):
    """Agent that can plan multi-step tasks"""
    
    def __init__(self, name: str):
        super().__init__(name)
        self.current_plan: List[Dict] = []
        self.plan_step = 0
    
    def create_plan(self, task: str) -> List[Dict]:
        """Create a plan for executing a task"""
        # This would typically use an LLM to generate the plan
        # For now, we'll create a simple plan structure
        plan_steps = [
            {"step": 1, "action": "analyze_task", "description": f"Analyze the task: {task}"},
            {"step": 2, "action": "gather_resources", "description": "Gather necessary resources"},
            {"step": 3, "action": "execute_task", "description": "Execute the main task"},
            {"step": 4, "action": "verify_completion", "description": "Verify task completion"}
        ]
        
        self.current_plan = plan_steps
        self.plan_step = 0
        self.add_memory(f"Created plan for task: {task}", "thought", importance=0.9)
        
        return plan_steps
    
    def get_current_step(self) -> Optional[Dict]:
        """Get the current step in the plan"""
        if self.plan_step < len(self.current_plan):
            return self.current_plan[self.plan_step]
        return None
    
    def advance_plan(self):
        """Move to the next step in the plan"""
        if self.plan_step < len(self.current_plan) - 1:
            self.plan_step += 1
            current_step = self.get_current_step()
            self.add_memory(f"Advanced to step {self.plan_step + 1}: {current_step['description']}", "thought")
        else:
            self.add_memory("Plan completed", "thought", importance=0.9)
    
    def is_plan_complete(self) -> bool:
        """Check if the current plan is complete"""
        return self.plan_step >= len(self.current_plan)

class MonitoringAgent(Agent):
    """Agent with enhanced monitoring and logging capabilities"""
    
    def __init__(self, name: str):
        super().__init__(name)
        self.performance_metrics = {
            "cycles_completed": 0,
            "errors_encountered": 0,
            "average_cycle_time": 0.0,
            "success_rate": 0.0
        }
        self.cycle_times = []
    
    def run_cycle(self, environment: Dict) -> Dict:
        """Enhanced run cycle with performance monitoring"""
        start_time = datetime.now()
        
        try:
            result = super().run_cycle(environment)
            
            # Update metrics
            cycle_time = (datetime.now() - start_time).total_seconds()
            self.cycle_times.append(cycle_time)
            self.performance_metrics["cycles_completed"] += 1
            
            if "error" not in result:
                success_count = self.performance_metrics["cycles_completed"] - self.performance_metrics["errors_encountered"]
                self.performance_metrics["success_rate"] = success_count / self.performance_metrics["cycles_completed"]
            else:
                self.performance_metrics["errors_encountered"] += 1
            
            # Calculate average cycle time
            self.performance_metrics["average_cycle_time"] = sum(self.cycle_times) / len(self.cycle_times)
            
            return result
            
        except Exception as e:
            self.performance_metrics["errors_encountered"] += 1
            raise e
    
    def get_performance_report(self) -> Dict[str, Any]:
        """Get detailed performance report"""
        return {
            "agent_name": self.name,
            "performance_metrics": self.performance_metrics.copy(),
            "recent_memory_count": len(self.get_recent_memories(10)),
            "state": self.state.value,
            "total_actions": len(self.actions_taken)
        }

# Example usage and testing
if __name__ == "__main__":
    print("=== Testing Base Agent Classes ===")
    
    # Test planning agent
    planning_agent = PlanningAgent("planner")
    plan = planning_agent.create_plan("Build a web application")
    
    print("Created plan:")
    for step in plan:
        print(f"  Step {step['step']}: {step['description']}")
    
    print(f"\nCurrent step: {planning_agent.get_current_step()}")
    planning_agent.advance_plan()
    print(f"After advance: {planning_agent.get_current_step()}")
    
    # Test monitoring agent
    monitoring_agent = MonitoringAgent("monitor")
    print(f"\nMonitoring agent status: {monitoring_agent.get_status()}")
    print(f"Performance report: {monitoring_agent.get_performance_report()}")
    
    # Add some test memories
    monitoring_agent.add_memory("Test observation", "observation")
    monitoring_agent.add_memory("Test thought", "thought", importance=0.8)
    
    print(f"\nRecent memories: {len(monitoring_agent.get_recent_memories())}")
    for memory in monitoring_agent.get_recent_memories(5):
        print(f"  {memory.memory_type}: {memory.content[:50]}...")
