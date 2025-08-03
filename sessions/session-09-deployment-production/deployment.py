#!/usr/bin/env python3
"""
Session 9: Deployment & Production Systems - Deployment Module
FastAPI deployment setup for production agent systems

This module provides a production-ready FastAPI application for deploying
AI agents with proper authentication, rate limiting, monitoring, and error handling.
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from typing import Dict, List, Optional, Any
import asyncio
import uvicorn
import os
from datetime import datetime
import logging
import redis
from contextlib import asynccontextmanager
import time

# Request/Response models
class AgentRequest(BaseModel):
    message: str = Field(..., description="User message to process")
    conversation_id: Optional[str] = Field(None, description="Conversation identifier")
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict)
    agent_type: Optional[str] = Field("general", description="Type of agent to use")

class AgentResponse(BaseModel):
    response: str
    conversation_id: str
    timestamp: datetime
    metadata: Dict[str, Any] = Field(default_factory=dict)
    processing_time: float

class HealthResponse(BaseModel):
    status: str
    timestamp: datetime
    version: str
    components: Dict[str, str]

# Global state management
class AppState:
    def __init__(self):
        self.agents = {}
        self.redis_client = None
        self.is_healthy = True

app_state = AppState()

# Lifespan management
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    await initialize_agents()
    yield
    # Shutdown
    await cleanup_agents()

# FastAPI app
app = FastAPI(
    title="Agentic AI API",
    description="Production API for AI agents",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security
security = HTTPBearer()

async def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Verify API token"""
    token = credentials.credentials
    # Implement actual token verification
    if token != os.getenv("API_TOKEN", "default-token"):
        raise HTTPException(status_code=401, detail="Invalid token")
    return token

# Logging setup
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Mock agent classes for demonstration
class MockAgent:
    """Mock agent for demonstration purposes"""
    
    def __init__(self, agent_type: str):
        self.agent_type = agent_type
        self.request_count = 0
    
    async def process_message(self, message: str) -> str:
        """Process a message and return a response"""
        self.request_count += 1
        await asyncio.sleep(0.1)  # Simulate processing time
        return f"[{self.agent_type.upper()}] Processed: {message}"
    
    def get_stats(self) -> Dict[str, Any]:
        """Get agent statistics"""
        return {
            "type": self.agent_type,
            "requests_processed": self.request_count,
            "status": "active"
        }

# Agent management
async def initialize_agents():
    """Initialize all agents on startup"""
    try:
        # Initialize Redis connection
        try:
            app_state.redis_client = redis.Redis(
                host=os.getenv("REDIS_HOST", "localhost"),
                port=int(os.getenv("REDIS_PORT", 6379)),
                decode_responses=True
            )
            # Test Redis connection
            app_state.redis_client.ping()
            logger.info("Redis connection established")
        except Exception as e:
            logger.warning(f"Redis connection failed: {e}")
            app_state.redis_client = None
        
        # Initialize different agent types
        app_state.agents = {
            "general": MockAgent("general"),
            "research": MockAgent("research"),
            "writing": MockAgent("writing"),
            "coding": MockAgent("coding")
        }
        
        logger.info("Agents initialized successfully")
        
    except Exception as e:
        logger.error(f"Failed to initialize agents: {e}")
        app_state.is_healthy = False

async def cleanup_agents():
    """Cleanup agents on shutdown"""
    logger.info("Cleaning up agents...")
    if app_state.redis_client:
        app_state.redis_client.close()

# Rate limiting
class RateLimiter:
    def __init__(self, redis_client, max_requests: int = 100, window: int = 3600):
        self.redis = redis_client
        self.max_requests = max_requests
        self.window = window
        self.local_cache = {}  # Fallback when Redis is unavailable
    
    async def is_allowed(self, client_id: str) -> bool:
        """Check if client is within rate limits"""
        if self.redis:
            try:
                key = f"rate_limit:{client_id}"
                current = self.redis.get(key)
                
                if current is None:
                    self.redis.setex(key, self.window, 1)
                    return True
                
                if int(current) >= self.max_requests:
                    return False
                
                self.redis.incr(key)
                return True
            except Exception as e:
                logger.warning(f"Redis rate limiting failed: {e}")
        
        # Fallback to local cache
        now = time.time()
        if client_id not in self.local_cache:
            self.local_cache[client_id] = []
        
        # Remove old requests
        self.local_cache[client_id] = [
            req_time for req_time in self.local_cache[client_id]
            if now - req_time < self.window
        ]
        
        if len(self.local_cache[client_id]) >= self.max_requests:
            return False
        
        self.local_cache[client_id].append(now)
        return True

rate_limiter = RateLimiter(app_state.redis_client)

# API endpoints
@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    components = {
        "agents": "healthy" if app_state.agents else "unhealthy",
        "redis": "healthy" if app_state.redis_client else "unavailable",
        "overall": "healthy" if app_state.is_healthy else "unhealthy"
    }
    
    return HealthResponse(
        status="healthy" if app_state.is_healthy else "unhealthy",
        timestamp=datetime.now(),
        version="1.0.0",
        components=components
    )

@app.post("/agent/chat", response_model=AgentResponse)
async def chat_with_agent(
    request: AgentRequest,
    background_tasks: BackgroundTasks,
    token: str = Depends(verify_token)
):
    """Main chat endpoint"""
    start_time = datetime.now()
    
    try:
        # Rate limiting (simplified - would use proper client identification)
        client_id = "default"  # Extract from token or IP
        if not await rate_limiter.is_allowed(client_id):
            raise HTTPException(status_code=429, detail="Rate limit exceeded")
        
        # Get appropriate agent
        agent_type = request.agent_type
        if agent_type not in app_state.agents:
            raise HTTPException(status_code=400, detail=f"Unknown agent type: {agent_type}")
        
        agent = app_state.agents[agent_type]
        
        # Process message
        response_text = await agent.process_message(request.message)
        
        # Calculate processing time
        processing_time = (datetime.now() - start_time).total_seconds()
        
        # Log request (background task)
        background_tasks.add_task(log_request, request, response_text, processing_time)
        
        return AgentResponse(
            response=response_text,
            conversation_id=request.conversation_id or f"conv_{start_time.timestamp()}",
            timestamp=datetime.now(),
            metadata={"agent_type": agent_type},
            processing_time=processing_time
        )
        
    except Exception as e:
        logger.error(f"Error processing chat request: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@app.post("/agent/batch")
async def batch_process(
    requests: List[AgentRequest],
    token: str = Depends(verify_token)
):
    """Batch processing endpoint"""
    if len(requests) > 10:  # Limit batch size
        raise HTTPException(status_code=400, detail="Batch size too large")
    
    results = []
    
    # Process requests concurrently
    async def process_single(req):
        return await chat_with_agent(req, BackgroundTasks(), token)
    
    tasks = [process_single(req) for req in requests]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    return {"results": results}

@app.get("/agent/stats")
async def get_agent_stats(token: str = Depends(verify_token)):
    """Get agent statistics"""
    stats = {}
    
    for agent_type, agent in app_state.agents.items():
        stats[agent_type] = agent.get_stats()
    
    return stats

@app.get("/agent/types")
async def get_agent_types():
    """Get available agent types"""
    return {
        "available_types": list(app_state.agents.keys()),
        "descriptions": {
            "general": "General purpose conversational agent",
            "research": "Specialized agent for research tasks",
            "writing": "Agent optimized for writing assistance",
            "coding": "Programming and code assistance agent"
        }
    }

async def log_request(request: AgentRequest, response: str, processing_time: float):
    """Log request for monitoring"""
    log_entry = {
        "timestamp": datetime.now().isoformat(),
        "message_length": len(request.message),
        "response_length": len(response),
        "processing_time": processing_time,
        "agent_type": request.agent_type
    }
    
    logger.info(f"Request processed: {log_entry}")

def create_app():
    """Factory function to create the FastAPI app"""
    return app

if __name__ == "__main__":
    uvicorn.run(
        "deployment:app",
        host="0.0.0.0",
        port=8000,
        reload=False,  # Set to False in production
        workers=1      # Adjust based on your needs
    )
