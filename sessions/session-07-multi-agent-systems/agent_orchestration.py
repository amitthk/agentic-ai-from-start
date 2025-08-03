from typing import Dict, List, Any, Optional, Tuple
import asyncio
import json
from datetime import datetime
from dataclasses import dataclass, asdict
from multi_agent_architecture import BaseAgent, MessageBus, MessageType, Message
import uuid

class CoordinatorAgent(BaseAgent):
    """Central coordinator that manages task distribution and workflow orchestration"""
    
    def __init__(self, agent_id: str, message_bus: MessageBus):
        super().__init__(agent_id, message_bus, ["coordination", "task_planning", "workflow_management"])
        self.agent_registry: Dict[str, Dict[str, Any]] = {}
        self.active_workflows: Dict[str, Dict] = {}
        self.task_history: List[Dict] = []
        self.performance_tracker = {}
    
    def register_agent(self, agent_id: str, capabilities: List[str], metadata: Dict[str, Any] = None):
        """Register an agent with the coordinator"""
        self.agent_registry[agent_id] = {
            "capabilities": capabilities,
            "status": "idle",
            "last_seen": datetime.now(),
            "performance": {
                "tasks_assigned": 0,
                "success_rate": 1.0,
                "avg_response_time": 0.0
            },
            "metadata": metadata or {}
        }
        print(f"Registered agent {agent_id} with capabilities: {capabilities}")
    
    async def process_task(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """Process coordination tasks"""
        task_type = task.get("type", "")
        
        if task_type == "complex_workflow":
            return await self._execute_complex_workflow(task)
        elif task_type == "simple_delegation":
            return await self._delegate_simple_task(task)
        elif task_type == "parallel_tasks":
            return await self._execute_parallel_tasks(task)
        elif task_type == "sequential_tasks":
            return await self._execute_sequential_tasks(task)
        
        return {"error": f"Unknown coordination task type: {task_type}"}
    
    async def _execute_complex_workflow(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a complex multi-step workflow with dependencies"""
        workflow_id = f"workflow_{uuid.uuid4().hex[:8]}"
        workflow_name = task.get("name", "Unnamed Workflow")
        steps = task.get("steps", [])
        
        print(f"\n🚀 Starting workflow '{workflow_name}' (ID: {workflow_id})")
        
        workflow_state = {
            "id": workflow_id,
            "name": workflow_name,
            "steps": steps,
            "current_step": 0,
            "results": {},
            "status": "running",
            "start_time": datetime.now(),
            "dependencies": task.get("dependencies", {})
        }
        
        self.active_workflows[workflow_id] = workflow_state
        
        try:
            # Execute steps based on dependencies
            completed_steps = set()
            step_results = {}
            
            while len(completed_steps) < len(steps):
                # Find executable steps (dependencies satisfied)
                executable_steps = []
                
                for i, step in enumerate(steps):
                    step_id = f"step_{i}"
                    if step_id not in completed_steps:
                        dependencies = workflow_state["dependencies"].get(step_id, [])
                        if all(dep in completed_steps for dep in dependencies):
                            executable_steps.append((i, step))
                
                if not executable_steps:
                    raise Exception("Workflow deadlock: no executable steps found")
                
                # Execute available steps
                step_tasks = []
                for step_index, step in executable_steps:
                    step_id = f"step_{step_index}"
                    print(f"  📋 Executing step {step_index + 1}: {step.get('description', 'No description')}")
                    
                    # Find capable agent
                    agent_id = self._find_best_agent(step.get("required_capability"))
                    if not agent_id:
                        raise Exception(f"No agent available for step {step_index + 1}")
                    
                    # Prepare step task with context from previous steps
                    step_task = step.copy()
                    step_task["workflow_context"] = step_results
                    step_task["step_id"] = step_id
                    
                    # Create task for agent
                    task_coroutine = self._execute_step(agent_id, step_task)
                    step_tasks.append((step_id, task_coroutine))
                
                # Wait for all executable steps to complete
                for step_id, task_coroutine in step_tasks:
                    try:
                        result = await task_coroutine
                        step_results[step_id] = result
                        completed_steps.add(step_id)
                        print(f"  ✅ Completed {step_id}")
                    except Exception as e:
                        print(f"  ❌ Failed {step_id}: {e}")
                        raise e
            
            # Workflow completed successfully
            workflow_state["status"] = "completed"
            workflow_state["end_time"] = datetime.now()
            workflow_state["results"] = step_results
            
            duration = (workflow_state["end_time"] - workflow_state["start_time"]).total_seconds()
            print(f"🎉 Workflow '{workflow_name}' completed in {duration:.2f} seconds")
            
            return {
                "workflow_id": workflow_id,
                "status": "completed",
                "results": step_results,
                "duration": duration,
                "steps_completed": len(completed_steps)
            }
            
        except Exception as e:
            workflow_state["status"] = "failed"
            workflow_state["error"] = str(e)
            print(f"💥 Workflow '{workflow_name}' failed: {e}")
            
            return {
                "workflow_id": workflow_id,
                "status": "failed",
                "error": str(e)
            }
    
    async def _execute_parallel_tasks(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """Execute multiple tasks in parallel"""
        tasks = task.get("tasks", [])
        print(f"\n⚡ Executing {len(tasks)} tasks in parallel")
        
        # Create tasks for parallel execution
        task_coroutines = []
        for i, subtask in enumerate(tasks):
            agent_id = self._find_best_agent(subtask.get("required_capability"))
            if agent_id:
                task_coroutines.append(self._execute_step(agent_id, subtask))
            else:
                print(f"⚠️  No agent available for task {i+1}")
        
        # Wait for all tasks to complete
        results = await asyncio.gather(*task_coroutines, return_exceptions=True)
        
        # Process results
        successful_results = []
        failed_results = []
        
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                failed_results.append({"task_index": i, "error": str(result)})
            else:
                successful_results.append({"task_index": i, "result": result})
        
        print(f"✅ Parallel execution: {len(successful_results)} succeeded, {len(failed_results)} failed")
        
        return {
            "type": "parallel_execution",
            "successful": successful_results,
            "failed": failed_results,
            "total_tasks": len(tasks)
        }
    
    async def _execute_sequential_tasks(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """Execute tasks in sequence, passing results between them"""
        tasks = task.get("tasks", [])
        print(f"\n🔄 Executing {len(tasks)} tasks sequentially")
        
        results = []
        context = {}
        
        for i, subtask in enumerate(tasks):
            print(f"  📋 Step {i+1}/{len(tasks)}: {subtask.get('description', 'Processing...')}")
            
            # Add previous results to context
            subtask["context"] = context
            
            agent_id = self._find_best_agent(subtask.get("required_capability"))
            if not agent_id:
                error_msg = f"No agent available for step {i+1}"
                print(f"  ❌ {error_msg}")
                return {"error": error_msg, "completed_steps": i}
            
            try:
                result = await self._execute_step(agent_id, subtask)
                results.append(result)
                context[f"step_{i}"] = result
                print(f"  ✅ Step {i+1} completed")
            except Exception as e:
                print(f"  ❌ Step {i+1} failed: {e}")
                return {"error": str(e), "completed_steps": i, "partial_results": results}
        
        print(f"🎉 Sequential execution completed successfully")
        
        return {
            "type": "sequential_execution",
            "results": results,
            "final_context": context,
            "total_steps": len(tasks)
        }
    
    async def _delegate_simple_task(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """Delegate a simple task to the best available agent"""
        required_capability = task.get("required_capability")
        agent_id = self._find_best_agent(required_capability)
        
        if not agent_id:
            return {"error": f"No agent capable of handling {required_capability}"}
        
        print(f"📤 Delegating task to {agent_id}")
        
        try:
            result = await self._execute_step(agent_id, task)
            return {
                "status": "completed",
                "assigned_agent": agent_id,
                "result": result
            }
        except Exception as e:
            return {
                "status": "failed",
                "assigned_agent": agent_id,
                "error": str(e)
            }
    
    async def _execute_step(self, agent_id: str, step_task: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a single step by sending task to agent and waiting for response"""
        # Create a unique response channel
        response_channel = f"response_{uuid.uuid4().hex[:8]}"
        response_received = asyncio.Event()
        response_data = {}
        
        def response_handler(message: Message):
            if (message.sender == agent_id and 
                message.message_type == MessageType.TASK_RESPONSE and
                message.content.get("response_channel") == response_channel):
                response_data.update(message.content)
                response_received.set()
        
        # Subscribe to responses
        self.message_bus.subscribe(response_channel, response_handler)
        
        try:
            # Add response channel to task
            step_task["response_channel"] = response_channel
            
            # Send task to agent
            task_message = Message(
                sender=self.agent_id,
                receiver=agent_id,
                message_type=MessageType.TASK_REQUEST,
                content=step_task,
                timestamp=datetime.now().isoformat(),
                message_id=str(uuid.uuid4())
            )
            
            self.message_bus.publish(task_message)
            
            # Wait for response with timeout
            try:
                await asyncio.wait_for(response_received.wait(), timeout=30.0)
            except asyncio.TimeoutError:
                raise Exception(f"Timeout waiting for response from {agent_id}")
            
            if "error" in response_data:
                raise Exception(response_data["error"])
            
            return response_data.get("result", {})
            
        finally:
            # Clean up subscription
            if response_channel in self.message_bus.subscribers:
                del self.message_bus.subscribers[response_channel]
    
    def _find_best_agent(self, required_capability: str) -> Optional[str]:
        """Find the best available agent for a capability"""
        candidates = []
        
        for agent_id, info in self.agent_registry.items():
            if required_capability in info["capabilities"] and info["status"] != "busy":
                performance = info["performance"]
                score = performance["success_rate"] * 0.7 + (1.0 / max(performance["avg_response_time"], 0.1)) * 0.3
                candidates.append((score, agent_id))
        
        if not candidates:
            return None
        
        # Return agent with highest score
        candidates.sort(reverse=True)
        return candidates[0][1]
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get comprehensive system status"""
        return {
            "agents": dict(self.agent_registry),
            "active_workflows": len(self.active_workflows),
            "total_tasks_processed": len(self.task_history),
            "coordinator_status": self.status
        }
    
    def get_workflow_status(self, workflow_id: str) -> Optional[Dict[str, Any]]:
        """Get status of a specific workflow"""
        return self.active_workflows.get(workflow_id)

class WorkflowBuilder:
    """Helper class to build complex workflows"""
    
    def __init__(self):
        self.steps = []
        self.dependencies = {}
        self.metadata = {}
    
    def add_step(self, step_id: str, description: str, capability: str, 
                 params: Dict[str, Any] = None, depends_on: List[str] = None):
        """Add a step to the workflow"""
        step = {
            "step_id": step_id,
            "description": description,
            "required_capability": capability,
            "params": params or {}
        }
        
        self.steps.append(step)
        
        if depends_on:
            self.dependencies[step_id] = depends_on
        
        return self
    
    def set_metadata(self, **kwargs):
        """Set workflow metadata"""
        self.metadata.update(kwargs)
        return self
    
    def build(self) -> Dict[str, Any]:
        """Build the final workflow configuration"""
        return {
            "type": "complex_workflow",
            "name": self.metadata.get("name", "Custom Workflow"),
            "description": self.metadata.get("description", ""),
            "steps": self.steps,
            "dependencies": self.dependencies,
            "metadata": self.metadata
        }

# Example workflow patterns
class WorkflowPatterns:
    """Common workflow patterns for multi-agent systems"""
    
    @staticmethod
    def content_creation_workflow(topic: str) -> Dict[str, Any]:
        """Create a content creation workflow"""
        builder = WorkflowBuilder()
        
        workflow = (builder
            .set_metadata(name="Content Creation", description=f"Create content about {topic}")
            .add_step("research", f"Research {topic}", "research", 
                     {"query": topic, "depth": "comprehensive"})
            .add_step("outline", "Create content outline", "writing",
                     {"type": "outline", "topic": topic}, depends_on=["research"])
            .add_step("write", "Write main content", "writing",
                     {"type": "write", "topic": topic, "style": "blog"}, 
                     depends_on=["research", "outline"])
            .add_step("review", "Review and edit content", "writing",
                     {"type": "edit", "edit_type": "comprehensive"}, depends_on=["write"])
            .build())
        
        return workflow
    
    @staticmethod
    def data_analysis_workflow(dataset: str) -> Dict[str, Any]:
        """Create a data analysis workflow"""
        builder = WorkflowBuilder()
        
        workflow = (builder
            .set_metadata(name="Data Analysis", description=f"Analyze dataset: {dataset}")
            .add_step("load", "Load and validate data", "data_processing",
                     {"dataset": dataset, "validation": True})
            .add_step("clean", "Clean and preprocess data", "data_processing",
                     {"operations": ["remove_nulls", "normalize"]}, depends_on=["load"])
            .add_step("analyze", "Perform statistical analysis", "analysis",
                     {"type": "descriptive_stats"}, depends_on=["clean"])
            .add_step("visualize", "Create visualizations", "analysis",
                     {"type": "charts", "format": "png"}, depends_on=["analyze"])
            .add_step("report", "Generate analysis report", "writing",
                     {"type": "report", "style": "technical"}, 
                     depends_on=["analyze", "visualize"])
            .build())
        
        return workflow
    
    @staticmethod
    def research_workflow(topic: str, depth: str = "standard") -> Dict[str, Any]:
        """Create a research workflow"""
        builder = WorkflowBuilder()
        
        workflow = (builder
            .set_metadata(name="Research Project", description=f"Research {topic}")
            .add_step("preliminary", "Preliminary research", "research",
                     {"query": topic, "type": "overview"})
            .add_step("deep_dive", "Deep research", "research",
                     {"query": topic, "type": "comprehensive", "depth": depth},
                     depends_on=["preliminary"])
            .add_step("analyze", "Analyze findings", "analysis",
                     {"type": "research_analysis"}, depends_on=["deep_dive"])
            .add_step("synthesize", "Synthesize insights", "writing",
                     {"type": "synthesis", "style": "academic"}, 
                     depends_on=["analyze"])
            .build())
        
        return workflow

# Example usage and testing
if __name__ == "__main__":
    async def test_orchestration():
        print("=== Multi-Agent Orchestration Test ===")
        
        # Import agents from the architecture module
        from multi_agent_architecture import ResearchAgent, WritingAgent, AnalysisAgent
        
        # Create message bus and coordinator
        message_bus = MessageBus()
        coordinator = CoordinatorAgent("coordinator", message_bus)
        
        # Create worker agents
        researcher = ResearchAgent("researcher_1", message_bus)
        writer = WritingAgent("writer_1", message_bus)
        analyst = AnalysisAgent("analyst_1", message_bus)
        
        # Register agents with coordinator
        coordinator.register_agent(researcher.agent_id, researcher.capabilities)
        coordinator.register_agent(writer.agent_id, writer.capabilities)
        coordinator.register_agent(analyst.agent_id, analyst.capabilities)
        
        print(f"System initialized with {len(coordinator.agent_registry)} agents")
        
        # Test 1: Simple delegation
        print("\n1. Testing Simple Delegation")
        simple_task = {
            "type": "simple_delegation",
            "description": "Research AI trends",
            "required_capability": "research",
            "query": "latest AI trends 2024"
        }
        
        result = await coordinator.process_task(simple_task)
        print(f"Simple delegation result: {result.get('status', 'unknown')}")
        
        # Test 2: Sequential workflow
        print("\n2. Testing Sequential Workflow")
        sequential_tasks = {
            "type": "sequential_tasks",
            "tasks": [
                {"description": "Research AI agents", "required_capability": "research", "query": "AI agents"},
                {"description": "Analyze research", "required_capability": "analysis", "type": "analyze"},
                {"description": "Write article", "required_capability": "writing", "type": "write", "topic": "AI Agents"}
            ]
        }
        
        result = await coordinator.process_task(sequential_tasks)
        print(f"Sequential workflow: {result.get('type', 'unknown')} - {len(result.get('results', []))} steps")
        
        # Test 3: Parallel workflow
        print("\n3. Testing Parallel Workflow")
        parallel_tasks = {
            "type": "parallel_tasks",
            "tasks": [
                {"description": "Research topic A", "required_capability": "research", "query": "machine learning"},
                {"description": "Research topic B", "required_capability": "research", "query": "deep learning"},
                {"description": "Analyze data", "required_capability": "analysis", "type": "statistics"}
            ]
        }
        
        result = await coordinator.process_task(parallel_tasks)
        print(f"Parallel workflow: {result.get('successful', [])} successful, {len(result.get('failed', []))} failed")
        
        # Test 4: Complex workflow with dependencies
        print("\n4. Testing Complex Workflow")
        content_workflow = WorkflowPatterns.content_creation_workflow("Artificial Intelligence")
        
        result = await coordinator.process_task(content_workflow)
        print(f"Complex workflow: {result.get('status', 'unknown')} - {result.get('steps_completed', 0)} steps")
        
        # Show system status
        print("\n5. System Status")
        status = coordinator.get_system_status()
        print(f"Active workflows: {status['active_workflows']}")
        print(f"Total tasks: {status['total_tasks_processed']}")
        
        for agent_id, info in status['agents'].items():
            perf = info['performance']
            print(f"  {agent_id}: {perf['tasks_assigned']} tasks, {perf['success_rate']:.2f} success rate")
    
    # Run the test
    asyncio.run(test_orchestration())
