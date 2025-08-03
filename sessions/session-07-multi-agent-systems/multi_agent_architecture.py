from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional
from enum import Enum
import asyncio
import json
from dataclasses import dataclass, asdict
from datetime import datetime
import uuid
from collections import defaultdict

class MessageType(Enum):
    TASK_REQUEST = "task_request"
    TASK_RESPONSE = "task_response"
    COORDINATION = "coordination"
    STATUS_UPDATE = "status_update"
    BROADCAST = "broadcast"

@dataclass
class Message:
    sender: str
    receiver: str
    message_type: MessageType
    content: Dict[str, Any]
    timestamp: str
    message_id: str

class MessageBus:
    """Central message bus for agent communication"""
    
    def __init__(self):
        self.subscribers: Dict[str, List[callable]] = {}
        self.message_history: List[Message] = []
        self.message_queue: Dict[str, List[Message]] = defaultdict(list)
    
    def subscribe(self, agent_id: str, callback: callable):
        """Subscribe agent to message bus"""
        if agent_id not in self.subscribers:
            self.subscribers[agent_id] = []
        self.subscribers[agent_id].append(callback)
    
    def publish(self, message: Message):
        """Publish message to subscribers"""
        self.message_history.append(message)
        
        # Direct message to specific agent
        if message.receiver in self.subscribers:
            for callback in self.subscribers[message.receiver]:
                try:
                    callback(message)
                except Exception as e:
                    print(f"Error delivering message to {message.receiver}: {e}")
        
        # Broadcast messages (receiver = "all")
        if message.receiver == "all":
            for agent_id, callbacks in self.subscribers.items():
                if agent_id != message.sender:
                    for callback in callbacks:
                        try:
                            callback(message)
                        except Exception as e:
                            print(f"Error broadcasting to {agent_id}: {e}")
    
    def get_message_history(self, agent_id: str = None) -> List[Message]:
        """Get message history for specific agent or all"""
        if agent_id:
            return [msg for msg in self.message_history 
                   if msg.sender == agent_id or msg.receiver == agent_id]
        return self.message_history

class BaseAgent(ABC):
    """Base class for all agents in the multi-agent system"""
    
    def __init__(self, agent_id: str, message_bus: MessageBus, capabilities: List[str]):
        self.agent_id = agent_id
        self.capabilities = capabilities
        self.message_bus = message_bus
        self.status = "idle"
        self.current_task = None
        self.task_queue = []
        self.performance_metrics = {
            "tasks_completed": 0,
            "tasks_failed": 0,
            "average_response_time": 0.0,
            "last_active": datetime.now()
        }
        
        # Subscribe to message bus
        self.message_bus.subscribe(self.agent_id, self.handle_message)
    
    @abstractmethod
    async def process_task(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """Process a specific task - must be implemented by subclasses"""
        pass
    
    def handle_message(self, message: Message):
        """Handle incoming messages"""
        if message.message_type == MessageType.TASK_REQUEST:
            self.task_queue.append(message)
            if self.status == "idle":
                asyncio.create_task(self._process_task_queue())
        elif message.message_type == MessageType.COORDINATION:
            self._handle_coordination(message)
        elif message.message_type == MessageType.STATUS_UPDATE:
            self._handle_status_update(message)
    
    async def _process_task_queue(self):
        """Process tasks from the queue"""
        while self.task_queue and self.status == "idle":
            message = self.task_queue.pop(0)
            await self._handle_task_request(message)
    
    async def _handle_task_request(self, message: Message):
        """Handle task request message"""
        task = message.content
        
        if not self._can_handle_task(task):
            self._send_error_response(message, "Cannot handle this task type")
            return
        
        self.status = "working"
        self.current_task = task
        start_time = datetime.now()
        
        try:
            result = await self.process_task(task)
            
            # Calculate response time
            response_time = (datetime.now() - start_time).total_seconds()
            self._update_performance_metrics(True, response_time)
            
            response = Message(
                sender=self.agent_id,
                receiver=message.sender,
                message_type=MessageType.TASK_RESPONSE,
                content={"result": result, "status": "completed", "response_time": response_time},
                timestamp=datetime.now().isoformat(),
                message_id=str(uuid.uuid4())
            )
            
            self.message_bus.publish(response)
            
        except Exception as e:
            self._update_performance_metrics(False, 0)
            self._send_error_response(message, str(e))
        
        finally:
            self.status = "idle"
            self.current_task = None
    
    def _can_handle_task(self, task: Dict[str, Any]) -> bool:
        """Check if agent can handle the task"""
        required_capability = task.get("required_capability")
        if not required_capability:
            return True  # No specific capability required
        return required_capability in self.capabilities
    
    def _handle_coordination(self, message: Message):
        """Handle coordination messages"""
        coordination_type = message.content.get("type")
        
        if coordination_type == "status_request":
            self._send_status_update()
        elif coordination_type == "capability_request":
            self._send_capabilities()
    
    def _handle_status_update(self, message: Message):
        """Handle status update messages"""
        pass  # Override in subclasses if needed
    
    def _send_error_response(self, original_message: Message, error_message: str):
        """Send error response"""
        error_response = Message(
            sender=self.agent_id,
            receiver=original_message.sender,
            message_type=MessageType.TASK_RESPONSE,
            content={"error": error_message, "status": "failed"},
            timestamp=datetime.now().isoformat(),
            message_id=str(uuid.uuid4())
        )
        self.message_bus.publish(error_response)
    
    def _send_status_update(self):
        """Send status update to coordinator"""
        status_message = Message(
            sender=self.agent_id,
            receiver="coordinator",
            message_type=MessageType.STATUS_UPDATE,
            content={
                "status": self.status,
                "capabilities": self.capabilities,
                "current_task": self.current_task,
                "queue_length": len(self.task_queue),
                "performance": self.performance_metrics
            },
            timestamp=datetime.now().isoformat(),
            message_id=str(uuid.uuid4())
        )
        self.message_bus.publish(status_message)
    
    def _send_capabilities(self):
        """Send capabilities to requester"""
        capabilities_message = Message(
            sender=self.agent_id,
            receiver="coordinator",
            message_type=MessageType.COORDINATION,
            content={
                "type": "capability_response",
                "capabilities": self.capabilities,
                "agent_id": self.agent_id
            },
            timestamp=datetime.now().isoformat(),
            message_id=str(uuid.uuid4())
        )
        self.message_bus.publish(capabilities_message)
    
    def _update_performance_metrics(self, success: bool, response_time: float):
        """Update performance metrics"""
        if success:
            self.performance_metrics["tasks_completed"] += 1
        else:
            self.performance_metrics["tasks_failed"] += 1
        
        # Update average response time
        total_tasks = self.performance_metrics["tasks_completed"] + self.performance_metrics["tasks_failed"]
        current_avg = self.performance_metrics["average_response_time"]
        self.performance_metrics["average_response_time"] = (
            (current_avg * (total_tasks - 1) + response_time) / total_tasks
        )
        
        self.performance_metrics["last_active"] = datetime.now()
    
    def send_message(self, receiver: str, message_type: MessageType, content: Dict[str, Any]):
        """Send message to another agent"""
        message = Message(
            sender=self.agent_id,
            receiver=receiver,
            message_type=message_type,
            content=content,
            timestamp=datetime.now().isoformat(),
            message_id=str(uuid.uuid4())
        )
        self.message_bus.publish(message)

class ResearchAgent(BaseAgent):
    """Agent specialized in research and information gathering"""
    
    def __init__(self, agent_id: str, message_bus: MessageBus):
        super().__init__(agent_id, message_bus, ["research", "web_search", "data_collection", "summarization"])
        self.knowledge_cache = {}
    
    async def process_task(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """Process research task"""
        task_type = task.get("type", "research")
        query = task.get("query", "")
        
        if task_type == "research":
            return await self._conduct_research(query)
        elif task_type == "summarization":
            return await self._summarize_content(task.get("content", ""))
        elif task_type == "web_search":
            return await self._web_search(query)
        
        return {"error": "Unknown research task type"}
    
    async def _conduct_research(self, query: str) -> Dict[str, Any]:
        """Conduct comprehensive research on a topic"""
        # Check cache first
        if query in self.knowledge_cache:
            cached_result = self.knowledge_cache[query]
            cached_result["from_cache"] = True
            return cached_result
        
        # Simulate research process
        await asyncio.sleep(2)  # Simulate research time
        
        research_result = {
            "type": "research_result",
            "query": query,
            "findings": f"Comprehensive research findings for '{query}': Key insights and data points collected from multiple sources.",
            "sources": [
                f"academic_paper_{i}.pdf" for i in range(3)
            ] + [
                f"website_{i}.com" for i in range(3)
            ],
            "confidence": 0.85,
            "timestamp": datetime.now().isoformat(),
            "from_cache": False
        }
        
        # Cache the result
        self.knowledge_cache[query] = research_result
        
        return research_result
    
    async def _summarize_content(self, content: str) -> Dict[str, Any]:
        """Summarize provided content"""
        await asyncio.sleep(1)  # Simulate processing time
        
        # Simple summarization (in production, use advanced NLP)
        sentences = content.split('. ')
        summary = '. '.join(sentences[:3]) + '.' if len(sentences) > 3 else content
        
        return {
            "type": "summary",
            "original_length": len(content),
            "summary": summary,
            "compression_ratio": len(summary) / len(content) if content else 0,
            "key_points": ["Point 1", "Point 2", "Point 3"]  # Mock key points
        }
    
    async def _web_search(self, query: str) -> Dict[str, Any]:
        """Perform web search"""
        await asyncio.sleep(1.5)
        
        return {
            "type": "web_search_result",
            "query": query,
            "results": [
                {
                    "title": f"Result {i+1} for {query}",
                    "url": f"https://example{i+1}.com",
                    "snippet": f"Relevant information about {query} from source {i+1}"
                }
                for i in range(5)
            ],
            "total_results": 5
        }

class WritingAgent(BaseAgent):
    """Agent specialized in content creation and writing"""
    
    def __init__(self, agent_id: str, message_bus: MessageBus):
        super().__init__(agent_id, message_bus, ["writing", "editing", "content_creation", "documentation"])
        self.style_templates = {
            "academic": "formal and research-focused",
            "blog": "engaging and conversational",
            "technical": "precise and detailed",
            "marketing": "persuasive and engaging"
        }
    
    async def process_task(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """Process writing task"""
        task_type = task.get("type", "write")
        
        if task_type == "write":
            return await self._write_content(task)
        elif task_type == "edit":
            return await self._edit_content(task)
        elif task_type == "document":
            return await self._create_documentation(task)
        
        return {"error": "Unknown writing task type"}
    
    async def _write_content(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """Write content based on requirements"""
        topic = task.get("topic", "")
        style = task.get("style", "blog")
        length = task.get("length", "medium")
        research_data = task.get("research_data", {})
        
        # Simulate writing process
        await asyncio.sleep(3)
        
        # Length mapping
        length_mapping = {"short": 200, "medium": 500, "long": 1000}
        target_words = length_mapping.get(length, 500)
        
        content = f"""
        # {topic.title()}
        
        This is a {style} style article about {topic}. 
        
        Based on research findings, we can conclude that {topic} is an important subject 
        that requires careful consideration. The analysis shows multiple perspectives 
        and provides valuable insights for readers interested in this domain.
        
        Key findings from research:
        {self._format_research_data(research_data)}
        
        In conclusion, {topic} presents both opportunities and challenges that 
        need to be addressed through careful planning and implementation.
        """
        
        return {
            "type": "written_content",
            "topic": topic,
            "content": content.strip(),
            "word_count": len(content.split()),
            "style": style,
            "target_length": target_words,
            "metadata": {
                "created_at": datetime.now().isoformat(),
                "writer_id": self.agent_id
            }
        }
    
    async def _edit_content(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """Edit existing content"""
        original_content = task.get("content", "")
        edit_type = task.get("edit_type", "grammar")
        
        await asyncio.sleep(2)
        
        # Simple editing simulation
        edited_content = original_content
        changes_made = []
        
        if edit_type == "grammar":
            # Mock grammar corrections
            edited_content = edited_content.replace(" i ", " I ")
            changes_made.append("Capitalized 'I' pronouns")
        
        elif edit_type == "style":
            # Mock style improvements
            edited_content = edited_content.replace("very", "extremely")
            changes_made.append("Enhanced adjectives for better impact")
        
        return {
            "type": "edited_content",
            "original": original_content,
            "edited": edited_content,
            "edit_type": edit_type,
            "changes_made": changes_made,
            "improvement_score": 0.85
        }
    
    async def _create_documentation(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """Create technical documentation"""
        subject = task.get("subject", "")
        doc_type = task.get("doc_type", "api")
        
        await asyncio.sleep(2.5)
        
        if doc_type == "api":
            content = f"""
# {subject} API Documentation

## Overview
This document describes the {subject} API endpoints and usage.

## Endpoints

### GET /{subject.lower()}
Returns a list of {subject.lower()} items.

**Response:**
```json
{{
  "data": [],
  "status": "success"
}}
```

### POST /{subject.lower()}
Creates a new {subject.lower()} item.

**Request Body:**
```json
{{
  "name": "string",
  "description": "string"
}}
```
"""
        else:
            content = f"Documentation for {subject} - {doc_type} format"
        
        return {
            "type": "documentation",
            "subject": subject,
            "doc_type": doc_type,
            "content": content.strip(),
            "sections": ["Overview", "Endpoints", "Examples"]
        }
    
    def _format_research_data(self, research_data: Dict[str, Any]) -> str:
        """Format research data for inclusion in content"""
        if not research_data:
            return "- Research data not available"
        
        findings = research_data.get("findings", "")
        sources = research_data.get("sources", [])
        
        formatted = f"- {findings[:100]}..."
        if sources:
            formatted += f"\n- Sources: {', '.join(sources[:3])}"
        
        return formatted

class AnalysisAgent(BaseAgent):
    """Agent specialized in data analysis and insights"""
    
    def __init__(self, agent_id: str, message_bus: MessageBus):
        super().__init__(agent_id, message_bus, ["analysis", "data_processing", "statistics", "visualization"])
    
    async def process_task(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """Process analysis task"""
        task_type = task.get("type", "analyze")
        data = task.get("data", {})
        
        if task_type == "analyze":
            return await self._analyze_data(data)
        elif task_type == "statistics":
            return await self._calculate_statistics(data)
        elif task_type == "trends":
            return await self._identify_trends(data)
        
        return {"error": "Unknown analysis task type"}
    
    async def _analyze_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze provided data"""
        await asyncio.sleep(2)
        
        # Mock analysis
        analysis_result = {
            "type": "data_analysis",
            "summary": "Data shows positive trends with some areas for improvement",
            "key_metrics": {
                "total_items": len(str(data)),
                "data_quality": "good",
                "completeness": 0.85
            },
            "insights": [
                "Primary trend shows upward movement",
                "Secondary indicators remain stable",
                "Outliers detected in 3% of data points"
            ],
            "recommendations": [
                "Continue current strategy",
                "Monitor outliers",
                "Collect additional data points"
            ]
        }
        
        return analysis_result
    
    async def _calculate_statistics(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate statistical measures"""
        await asyncio.sleep(1.5)
        
        # Mock statistical calculations
        return {
            "type": "statistical_analysis",
            "measures": {
                "mean": 75.5,
                "median": 78.0,
                "mode": 80.0,
                "std_dev": 12.3,
                "variance": 151.29
            },
            "distribution": "normal",
            "confidence_interval": [70.2, 80.8]
        }
    
    async def _identify_trends(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Identify trends in data"""
        await asyncio.sleep(2.5)
        
        return {
            "type": "trend_analysis",
            "trends": [
                {
                    "name": "Primary Trend",
                    "direction": "upward",
                    "strength": 0.75,
                    "confidence": 0.85
                },
                {
                    "name": "Secondary Trend", 
                    "direction": "stable",
                    "strength": 0.45,
                    "confidence": 0.70
                }
            ],
            "predictions": {
                "short_term": "continued growth",
                "long_term": "plateau expected"
            }
        }

# Example usage and testing
if __name__ == "__main__":
    async def test_multi_agent_system():
        print("=== Multi-Agent System Test ===")
        
        # Create message bus
        message_bus = MessageBus()
        
        # Create agents
        researcher = ResearchAgent("researcher_1", message_bus)
        writer = WritingAgent("writer_1", message_bus)
        analyst = AnalysisAgent("analyst_1", message_bus)
        
        print(f"Created agents: {[agent.agent_id for agent in [researcher, writer, analyst]]}")
        
        # Test research agent
        print("\n1. Testing Research Agent")
        research_task = {
            "type": "research",
            "query": "artificial intelligence trends",
            "required_capability": "research"
        }
        
        research_message = Message(
            sender="user",
            receiver="researcher_1",
            message_type=MessageType.TASK_REQUEST,
            content=research_task,
            timestamp=datetime.now().isoformat(),
            message_id=str(uuid.uuid4())
        )
        
        message_bus.publish(research_message)
        await asyncio.sleep(3)  # Wait for processing
        
        # Test writing agent
        print("\n2. Testing Writing Agent")
        writing_task = {
            "type": "write",
            "topic": "AI Agent Architecture",
            "style": "technical",
            "length": "medium",
            "required_capability": "writing"
        }
        
        writing_message = Message(
            sender="user",
            receiver="writer_1",
            message_type=MessageType.TASK_REQUEST,
            content=writing_task,
            timestamp=datetime.now().isoformat(),
            message_id=str(uuid.uuid4())
        )
        
        message_bus.publish(writing_message)
        await asyncio.sleep(4)  # Wait for processing
        
        # Test analysis agent
        print("\n3. Testing Analysis Agent")
        analysis_task = {
            "type": "analyze",
            "data": {"sample": "data for analysis"},
            "required_capability": "analysis"
        }
        
        analysis_message = Message(
            sender="user",
            receiver="analyst_1", 
            message_type=MessageType.TASK_REQUEST,
            content=analysis_task,
            timestamp=datetime.now().isoformat(),
            message_id=str(uuid.uuid4())
        )
        
        message_bus.publish(analysis_message)
        await asyncio.sleep(3)  # Wait for processing
        
        # Check message history
        print("\n4. Message History")
        history = message_bus.get_message_history()
        print(f"Total messages: {len(history)}")
        
        for msg in history[-6:]:  # Show last 6 messages
            print(f"  {msg.sender} -> {msg.receiver}: {msg.message_type.value}")
        
        # Check agent performance
        print("\n5. Agent Performance")
        for agent in [researcher, writer, analyst]:
            metrics = agent.performance_metrics
            print(f"{agent.agent_id}: {metrics['tasks_completed']} completed, {metrics['tasks_failed']} failed")
    
    # Run the test
    asyncio.run(test_multi_agent_system())
