#!/usr/bin/env python3
"""
Session 9: Deployment & Production Systems - Production Setup Module
Production configuration and monitoring setup for agent systems

This module provides production-ready configuration, monitoring,
circuit breaker patterns, and deployment utilities.
"""

import os
import time
import asyncio
import logging
import json
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
import hashlib
import secrets
from dataclasses import dataclass, asdict
import sqlite3
from concurrent.futures import ThreadPoolExecutor

# Production configuration
@dataclass
class ProductionConfig:
    """Production configuration settings"""
    
    # Redis configuration
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_password: Optional[str] = None
    redis_ssl: bool = False
    
    # Database configuration
    database_url: Optional[str] = None
    db_pool_size: int = 10
    db_max_overflow: int = 20
    
    # LLM configuration
    openai_api_key: Optional[str] = None
    anthropic_api_key: Optional[str] = None
    llm_rate_limit: int = 100
    llm_timeout: int = 30
    
    # Monitoring configuration
    log_level: str = "INFO"
    metrics_enabled: bool = True
    tracing_enabled: bool = True
    
    # Security configuration
    api_token: str = "default-token"
    secret_key: str = "your-secret-key"
    max_requests_per_hour: int = 1000
    
    @classmethod
    def from_env(cls) -> "ProductionConfig":
        """Create configuration from environment variables"""
        return cls(
            redis_host=os.getenv("REDIS_HOST", "localhost"),
            redis_port=int(os.getenv("REDIS_PORT", 6379)),
            redis_password=os.getenv("REDIS_PASSWORD"),
            redis_ssl=os.getenv("REDIS_SSL", "false").lower() == "true",
            
            database_url=os.getenv("DATABASE_URL"),
            db_pool_size=int(os.getenv("DB_POOL_SIZE", 10)),
            db_max_overflow=int(os.getenv("DB_MAX_OVERFLOW", 20)),
            
            openai_api_key=os.getenv("OPENAI_API_KEY"),
            anthropic_api_key=os.getenv("ANTHROPIC_API_KEY"),
            llm_rate_limit=int(os.getenv("LLM_RATE_LIMIT", 100)),
            llm_timeout=int(os.getenv("LLM_TIMEOUT", 30)),
            
            log_level=os.getenv("LOG_LEVEL", "INFO"),
            metrics_enabled=os.getenv("METRICS_ENABLED", "true").lower() == "true",
            tracing_enabled=os.getenv("TRACING_ENABLED", "true").lower() == "true",
            
            api_token=os.getenv("API_TOKEN", secrets.token_urlsafe(32)),
            secret_key=os.getenv("SECRET_KEY", secrets.token_urlsafe(32)),
            max_requests_per_hour=int(os.getenv("MAX_REQUESTS_PER_HOUR", 1000))
        )

# Circuit breaker pattern for fault tolerance
class CircuitBreaker:
    """Circuit breaker pattern for fault tolerance"""
    
    def __init__(self, failure_threshold: int = 5, timeout: int = 60):
        self.failure_threshold = failure_threshold
        self.timeout = timeout
        self.failure_count = 0
        self.last_failure_time = None
        self.state = "closed"  # closed, open, half-open
        self.success_threshold = 3  # For half-open state
        self.success_count = 0
    
    def can_execute(self) -> bool:
        """Check if circuit breaker allows execution"""
        if self.state == "closed":
            return True
        
        if self.state == "open":
            if self.last_failure_time and time.time() - self.last_failure_time > self.timeout:
                self.state = "half-open"
                self.success_count = 0
                return True
            return False
        
        if self.state == "half-open":
            return True
        
        return False
    
    def record_success(self):
        """Record successful execution"""
        if self.state == "half-open":
            self.success_count += 1
            if self.success_count >= self.success_threshold:
                self.state = "closed"
                self.failure_count = 0
        elif self.state == "closed":
            self.failure_count = 0
    
    def record_failure(self):
        """Record failed execution"""
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        if self.failure_count >= self.failure_threshold:
            self.state = "open"
        elif self.state == "half-open":
            self.state = "open"

# Retry decorator with exponential backoff
def retry_with_backoff(max_retries: int = 3, backoff_factor: float = 1.0):
    """Decorator for retrying operations with exponential backoff"""
    def decorator(func):
        async def async_wrapper(*args, **kwargs):
            last_exception = None
            
            for attempt in range(max_retries + 1):
                try:
                    if asyncio.iscoroutinefunction(func):
                        return await func(*args, **kwargs)
                    else:
                        return func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    if attempt < max_retries:
                        sleep_time = backoff_factor * (2 ** attempt)
                        await asyncio.sleep(sleep_time)
                    else:
                        raise last_exception
            
            raise last_exception
        
        def sync_wrapper(*args, **kwargs):
            last_exception = None
            
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    if attempt < max_retries:
                        sleep_time = backoff_factor * (2 ** attempt)
                        time.sleep(sleep_time)
                    else:
                        raise last_exception
            
            raise last_exception
        
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator

# Production-ready agent with monitoring
class ProductionAgent:
    """Production-ready agent with error handling and monitoring"""
    
    def __init__(self, config: ProductionConfig, agent_id: str):
        self.config = config
        self.agent_id = agent_id
        self.circuit_breaker = CircuitBreaker()
        self.metrics = ProductionMetrics(agent_id)
        self.logger = self._setup_logger()
        
        # Initialize components
        self.memory_store = self._init_memory_store()
        self.executor = ThreadPoolExecutor(max_workers=4)
    
    def _setup_logger(self) -> logging.Logger:
        """Setup structured logging"""
        logger = logging.getLogger(f"agent.{self.agent_id}")
        logger.setLevel(getattr(logging, self.config.log_level))
        
        # Create formatter
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
        
        # File handler
        file_handler = logging.FileHandler(f'agent_{self.agent_id}.log')
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
        
        return logger
    
    def _init_memory_store(self):
        """Initialize persistent memory store"""
        db_path = f"agent_{self.agent_id}_memory.db"
        conn = sqlite3.connect(db_path, check_same_thread=False)
        
        # Create tables if they don't exist
        conn.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                user_id TEXT,
                timestamp REAL,
                message TEXT,
                response TEXT,
                metadata TEXT
            )
        """)
        
        conn.execute("""
            CREATE TABLE IF NOT EXISTS agent_state (
                key TEXT PRIMARY KEY,
                value TEXT,
                timestamp REAL
            )
        """)
        
        conn.commit()
        return conn
    
    @retry_with_backoff(max_retries=3, backoff_factor=1.0)
    async def process_with_retry(self, message: str, user_id: str = None) -> str:
        """Process message with retry logic and monitoring"""
        if not self.circuit_breaker.can_execute():
            raise Exception("Circuit breaker open - service temporarily unavailable")
        
        start_time = time.time()
        
        try:
            # Record metrics
            self.metrics.record_request_start()
            
            # Process message
            response = await self._process_message_internal(message, user_id)
            
            # Record success
            processing_time = time.time() - start_time
            self.circuit_breaker.record_success()
            self.metrics.record_request_success(processing_time)
            
            # Store conversation
            self._store_conversation(message, response, user_id)
            
            self.logger.info(f"Successfully processed message in {processing_time:.2f}s")
            return response
            
        except Exception as e:
            processing_time = time.time() - start_time
            self.circuit_breaker.record_failure()
            self.metrics.record_request_failure(processing_time)
            
            self.logger.error(f"Processing failed after {processing_time:.2f}s: {e}")
            raise
    
    async def _process_message_internal(self, message: str, user_id: str = None) -> str:
        """Internal message processing logic"""
        # Simulate processing with potential for failure
        await asyncio.sleep(0.1)
        
        # Basic message processing (would integrate with actual LLM here)
        if "error" in message.lower():
            raise Exception("Simulated processing error")
        
        return f"[{self.agent_id}] Processed: {message}"
    
    def _store_conversation(self, message: str, response: str, user_id: str = None):
        """Store conversation in persistent storage"""
        try:
            conversation_id = hashlib.md5(f"{time.time()}{message}".encode()).hexdigest()
            
            self.memory_store.execute("""
                INSERT INTO conversations (id, user_id, timestamp, message, response, metadata)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                conversation_id,
                user_id or "anonymous",
                time.time(),
                message,
                response,
                json.dumps({"agent_id": self.agent_id})
            ))
            
            self.memory_store.commit()
            
        except Exception as e:
            self.logger.warning(f"Failed to store conversation: {e}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get agent statistics"""
        return {
            "agent_id": self.agent_id,
            "circuit_breaker_state": self.circuit_breaker.state,
            "metrics": self.metrics.get_metrics(),
            "uptime": time.time() - getattr(self, 'start_time', time.time()),
        }
    
    def health_check(self) -> Dict[str, Any]:
        """Perform health check"""
        return {
            "status": "healthy" if self.circuit_breaker.state != "open" else "degraded",
            "circuit_breaker": self.circuit_breaker.state,
            "memory_store": "connected" if self.memory_store else "disconnected",
            "timestamp": datetime.now().isoformat()
        }
    
    def __del__(self):
        """Cleanup resources"""
        if hasattr(self, 'memory_store') and self.memory_store:
            self.memory_store.close()
        if hasattr(self, 'executor') and self.executor:
            self.executor.shutdown(wait=True)

# Metrics collection
class ProductionMetrics:
    """Collect and manage production metrics"""
    
    def __init__(self, agent_id: str):
        self.agent_id = agent_id
        self.reset_metrics()
    
    def reset_metrics(self):
        """Reset all metrics"""
        self.metrics = {
            "requests_total": 0,
            "requests_successful": 0,
            "requests_failed": 0,
            "response_times": [],
            "last_reset": time.time()
        }
    
    def record_request_start(self):
        """Record start of request processing"""
        self.metrics["requests_total"] += 1
    
    def record_request_success(self, response_time: float):
        """Record successful request"""
        self.metrics["requests_successful"] += 1
        self.metrics["response_times"].append(response_time)
        
        # Keep only last 1000 response times
        if len(self.metrics["response_times"]) > 1000:
            self.metrics["response_times"] = self.metrics["response_times"][-1000:]
    
    def record_request_failure(self, response_time: float):
        """Record failed request"""
        self.metrics["requests_failed"] += 1
        self.metrics["response_times"].append(response_time)
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get current metrics"""
        response_times = self.metrics["response_times"]
        
        if response_times:
            avg_response_time = sum(response_times) / len(response_times)
            p95_response_time = sorted(response_times)[int(len(response_times) * 0.95)]
        else:
            avg_response_time = 0
            p95_response_time = 0
        
        success_rate = (
            self.metrics["requests_successful"] / self.metrics["requests_total"]
            if self.metrics["requests_total"] > 0 else 0
        )
        
        return {
            "agent_id": self.agent_id,
            "requests_total": self.metrics["requests_total"],
            "requests_successful": self.metrics["requests_successful"],
            "requests_failed": self.metrics["requests_failed"],
            "success_rate": success_rate,
            "avg_response_time": avg_response_time,
            "p95_response_time": p95_response_time,
            "uptime": time.time() - self.metrics["last_reset"]
        }

# Load balancer for multiple agent instances
class AgentLoadBalancer:
    """Load balancer for distributing requests across agent instances"""
    
    def __init__(self):
        self.agents = []
        self.current_index = 0
        self.health_check_interval = 30
        self.last_health_check = 0
    
    def add_agent(self, agent: ProductionAgent):
        """Add agent to load balancer"""
        self.agents.append({
            "agent": agent,
            "healthy": True,
            "last_health_check": time.time(),
            "request_count": 0,
            "error_count": 0
        })
    
    def get_next_agent(self) -> ProductionAgent:
        """Get next available agent using round-robin with health checks"""
        if not self.agents:
            raise Exception("No agents available")
        
        # Perform health checks if needed
        current_time = time.time()
        if current_time - self.last_health_check > self.health_check_interval:
            self._health_check_all()
            self.last_health_check = current_time
        
        # Find healthy agents
        healthy_agents = [a for a in self.agents if a["healthy"]]
        
        if not healthy_agents:
            raise Exception("No healthy agents available")
        
        # Round-robin selection
        agent_info = healthy_agents[self.current_index % len(healthy_agents)]
        self.current_index += 1
        
        return agent_info["agent"]
    
    def _health_check_all(self):
        """Perform health check on all agents"""
        for agent_info in self.agents:
            try:
                health_status = agent_info["agent"].health_check()
                agent_info["healthy"] = health_status["status"] == "healthy"
                agent_info["last_health_check"] = time.time()
            except Exception:
                agent_info["healthy"] = False
    
    def get_load_balancer_stats(self) -> Dict[str, Any]:
        """Get load balancer statistics"""
        total_agents = len(self.agents)
        healthy_agents = sum(1 for a in self.agents if a["healthy"])
        
        return {
            "total_agents": total_agents,
            "healthy_agents": healthy_agents,
            "agent_stats": [
                {
                    "agent_id": a["agent"].agent_id,
                    "healthy": a["healthy"],
                    "request_count": a["request_count"],
                    "error_count": a["error_count"]
                }
                for a in self.agents
            ]
        }

# Example usage and testing
async def production_setup_example():
    """Example of setting up production environment"""
    
    # Initialize configuration
    config = ProductionConfig.from_env()
    
    # Create load balancer
    load_balancer = AgentLoadBalancer()
    
    # Create multiple agent instances
    for i in range(3):
        agent = ProductionAgent(config, f"agent_{i}")
        load_balancer.add_agent(agent)
    
    print("Production environment initialized!")
    print(f"Configuration: {asdict(config)}")
    
    # Example request processing
    try:
        agent = load_balancer.get_next_agent()
        result = await agent.process_with_retry("Hello, production system!")
        print(f"Result: {result}")
        
        # Get statistics
        stats = agent.get_stats()
        print(f"Agent stats: {stats}")
        
        # Load balancer stats
        lb_stats = load_balancer.get_load_balancer_stats()
        print(f"Load balancer stats: {lb_stats}")
        
    except Exception as e:
        print(f"Production processing failed: {e}")
    
    return load_balancer

if __name__ == "__main__":
    # Run production setup example
    asyncio.run(production_setup_example())
