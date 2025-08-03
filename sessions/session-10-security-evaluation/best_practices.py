#!/usr/bin/env python3
"""
Session 10: Security, Evaluation & Advanced Patterns - Best Practices Module
Collection of best practices, patterns, and utilities for production agent systems

This module provides reusable patterns, utilities, and best practices
for building robust, secure, and maintainable agent systems.
"""

import asyncio
import logging
import time
from typing import Dict, List, Any, Optional, Callable, TypeVar, Generic
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
from contextlib import asynccontextmanager
from enum import Enum
import json
import traceback
from functools import wraps
import inspect

# Type definitions
T = TypeVar('T')
AgentType = TypeVar('AgentType')

# Best practice patterns and interfaces

class AgentState(Enum):
    """Standard agent states"""
    INITIALIZING = "initializing"
    READY = "ready"
    PROCESSING = "processing"
    ERROR = "error"
    SHUTTING_DOWN = "shutting_down"
    STOPPED = "stopped"

@dataclass
class AgentConfig:
    """Standard agent configuration"""
    agent_id: str
    max_concurrent_requests: int = 10
    request_timeout: float = 30.0
    enable_metrics: bool = True
    enable_logging: bool = True
    log_level: str = "INFO"
    retry_attempts: int = 3
    circuit_breaker_threshold: int = 5
    circuit_breaker_timeout: float = 60.0
    metadata: Dict[str, Any] = field(default_factory=dict)

class BaseAgent(ABC):
    """Abstract base class for all agents following best practices"""
    
    def __init__(self, config: AgentConfig):
        self.config = config
        self.state = AgentState.INITIALIZING
        self.logger = self._setup_logger()
        self.metrics = {}
        self.request_count = 0
        self.error_count = 0
        self.start_time = time.time()
        
    def _setup_logger(self) -> logging.Logger:
        """Setup structured logging for the agent"""
        logger = logging.getLogger(f"agent.{self.config.agent_id}")
        logger.setLevel(getattr(logging, self.config.log_level))
        
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)
        
        return logger
    
    @abstractmethod
    async def initialize(self) -> bool:
        """Initialize the agent - must be implemented by subclasses"""
        pass
    
    @abstractmethod
    async def process_request(self, request: Any) -> Any:
        """Process a request - must be implemented by subclasses"""
        pass
    
    @abstractmethod
    async def cleanup(self):
        """Cleanup resources - must be implemented by subclasses"""
        pass
    
    async def start(self):
        """Start the agent with proper lifecycle management"""
        try:
            self.logger.info(f"Starting agent {self.config.agent_id}")
            self.state = AgentState.INITIALIZING
            
            success = await self.initialize()
            if success:
                self.state = AgentState.READY
                self.logger.info(f"Agent {self.config.agent_id} is ready")
            else:
                self.state = AgentState.ERROR
                self.logger.error(f"Failed to initialize agent {self.config.agent_id}")
                
        except Exception as e:
            self.state = AgentState.ERROR
            self.logger.error(f"Error starting agent {self.config.agent_id}: {e}")
            raise
    
    async def stop(self):
        """Stop the agent gracefully"""
        try:
            self.logger.info(f"Stopping agent {self.config.agent_id}")
            self.state = AgentState.SHUTTING_DOWN
            
            await self.cleanup()
            self.state = AgentState.STOPPED
            self.logger.info(f"Agent {self.config.agent_id} stopped")
            
        except Exception as e:
            self.logger.error(f"Error stopping agent {self.config.agent_id}: {e}")
            self.state = AgentState.ERROR
            raise
    
    async def handle_request(self, request: Any) -> Dict[str, Any]:
        """Handle request with error handling and metrics"""
        if self.state != AgentState.READY:
            raise Exception(f"Agent not ready, current state: {self.state}")
        
        start_time = time.time()
        self.request_count += 1
        
        try:
            self.state = AgentState.PROCESSING
            result = await self.process_request(request)
            
            processing_time = time.time() - start_time
            self._update_metrics(processing_time, True)
            
            self.state = AgentState.READY
            
            return {
                'success': True,
                'result': result,
                'processing_time': processing_time,
                'agent_id': self.config.agent_id
            }
            
        except Exception as e:
            self.error_count += 1
            processing_time = time.time() - start_time
            self._update_metrics(processing_time, False)
            
            self.logger.error(f"Error processing request: {e}")
            self.state = AgentState.READY  # Return to ready state
            
            return {
                'success': False,
                'error': str(e),
                'processing_time': processing_time,
                'agent_id': self.config.agent_id
            }
    
    def _update_metrics(self, processing_time: float, success: bool):
        """Update agent metrics"""
        if not hasattr(self, '_response_times'):
            self._response_times = []
        
        self._response_times.append(processing_time)
        
        # Keep only last 1000 response times
        if len(self._response_times) > 1000:
            self._response_times = self._response_times[-1000:]
    
    def get_status(self) -> Dict[str, Any]:
        """Get current agent status"""
        uptime = time.time() - self.start_time
        
        avg_response_time = 0
        if hasattr(self, '_response_times') and self._response_times:
            avg_response_time = sum(self._response_times) / len(self._response_times)
        
        success_rate = 0
        if self.request_count > 0:
            success_rate = (self.request_count - self.error_count) / self.request_count
        
        return {
            'agent_id': self.config.agent_id,
            'state': self.state.value,
            'uptime_seconds': uptime,
            'request_count': self.request_count,
            'error_count': self.error_count,
            'success_rate': success_rate,
            'avg_response_time': avg_response_time
        }

# Error handling patterns
class AgentError(Exception):
    """Base exception for agent errors"""
    
    def __init__(self, message: str, error_code: str = None, details: Dict[str, Any] = None):
        super().__init__(message)
        self.error_code = error_code
        self.details = details or {}
        self.timestamp = time.time()

class ValidationError(AgentError):
    """Error for input validation failures"""
    pass

class ProcessingError(AgentError):
    """Error during request processing"""
    pass

class ConfigurationError(AgentError):
    """Error in agent configuration"""
    pass

# Retry patterns
def with_retry(max_attempts: int = 3, backoff_factor: float = 1.0, 
               exceptions: tuple = (Exception,)):
    """Decorator for retrying operations with exponential backoff"""
    def decorator(func):
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            last_exception = None
            
            for attempt in range(max_attempts):
                try:
                    if asyncio.iscoroutinefunction(func):
                        return await func(*args, **kwargs)
                    else:
                        return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_attempts - 1:
                        delay = backoff_factor * (2 ** attempt)
                        await asyncio.sleep(delay)
                    else:
                        raise last_exception
            
            raise last_exception
        
        def sync_wrapper(*args, **kwargs):
            last_exception = None
            
            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_attempts - 1:
                        delay = backoff_factor * (2 ** attempt)
                        time.sleep(delay)
                    else:
                        raise last_exception
            
            raise last_exception
        
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator

# Configuration patterns
class ConfigManager:
    """Centralized configuration management"""
    
    def __init__(self):
        self.configs = {}
        self.watchers = []
    
    def register_config(self, name: str, config: Any):
        """Register a configuration"""
        self.configs[name] = config
        self._notify_watchers(name, config)
    
    def get_config(self, name: str, default: Any = None) -> Any:
        """Get configuration by name"""
        return self.configs.get(name, default)
    
    def update_config(self, name: str, updates: Dict[str, Any]):
        """Update configuration"""
        if name in self.configs:
            if hasattr(self.configs[name], '__dict__'):
                for key, value in updates.items():
                    setattr(self.configs[name], key, value)
            else:
                self.configs[name].update(updates)
            
            self._notify_watchers(name, self.configs[name])
    
    def add_watcher(self, callback: Callable[[str, Any], None]):
        """Add configuration change watcher"""
        self.watchers.append(callback)
    
    def _notify_watchers(self, name: str, config: Any):
        """Notify watchers of configuration changes"""
        for watcher in self.watchers:
            try:
                watcher(name, config)
            except Exception as e:
                logging.error(f"Configuration watcher error: {e}")

# Dependency injection pattern
class ServiceContainer:
    """Simple dependency injection container"""
    
    def __init__(self):
        self._services = {}
        self._factories = {}
        self._singletons = {}
    
    def register_service(self, name: str, service: Any):
        """Register a service instance"""
        self._services[name] = service
    
    def register_factory(self, name: str, factory: Callable[[], Any]):
        """Register a service factory"""
        self._factories[name] = factory
    
    def register_singleton(self, name: str, factory: Callable[[], Any]):
        """Register a singleton service"""
        self._factories[name] = factory
        self._singletons[name] = None
    
    def get_service(self, name: str) -> Any:
        """Get service by name"""
        # Check for direct service registration
        if name in self._services:
            return self._services[name]
        
        # Check for singleton
        if name in self._singletons:
            if self._singletons[name] is None:
                self._singletons[name] = self._factories[name]()
            return self._singletons[name]
        
        # Check for factory
        if name in self._factories:
            return self._factories[name]()
        
        raise ValueError(f"Service '{name}' not found")
    
    def inject_dependencies(self, func: Callable) -> Callable:
        """Decorator to inject dependencies based on function parameters"""
        sig = inspect.signature(func)
        
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Inject missing parameters
            for param_name, param in sig.parameters.items():
                if param_name not in kwargs and param_name in self._services:
                    kwargs[param_name] = self.get_service(param_name)
            
            return func(*args, **kwargs)
        
        return wrapper

# Resource management patterns
@asynccontextmanager
async def managed_resource(resource_factory: Callable, cleanup_func: Callable = None):
    """Context manager for resource lifecycle management"""
    resource = None
    try:
        resource = await resource_factory() if asyncio.iscoroutinefunction(resource_factory) else resource_factory()
        yield resource
    finally:
        if resource and cleanup_func:
            if asyncio.iscoroutinefunction(cleanup_func):
                await cleanup_func(resource)
            else:
                cleanup_func(resource)

class ResourcePool(Generic[T]):
    """Generic resource pool for managing expensive resources"""
    
    def __init__(self, factory: Callable[[], T], max_size: int = 10, 
                 cleanup_func: Optional[Callable[[T], None]] = None):
        self.factory = factory
        self.max_size = max_size
        self.cleanup_func = cleanup_func
        self._pool = asyncio.Queue(maxsize=max_size)
        self._created_count = 0
        self._lock = asyncio.Lock()
    
    async def acquire(self) -> T:
        """Acquire a resource from the pool"""
        try:
            # Try to get from pool (non-blocking)
            return self._pool.get_nowait()
        except asyncio.QueueEmpty:
            # Create new resource if under limit
            async with self._lock:
                if self._created_count < self.max_size:
                    self._created_count += 1
                    return self.factory()
                else:
                    # Wait for resource to become available
                    return await self._pool.get()
    
    async def release(self, resource: T):
        """Release a resource back to the pool"""
        try:
            self._pool.put_nowait(resource)
        except asyncio.QueueFull:
            # Pool is full, cleanup the resource
            if self.cleanup_func:
                self.cleanup_func(resource)
            async with self._lock:
                self._created_count -= 1
    
    async def cleanup_all(self):
        """Cleanup all resources in the pool"""
        while not self._pool.empty():
            try:
                resource = self._pool.get_nowait()
                if self.cleanup_func:
                    self.cleanup_func(resource)
            except asyncio.QueueEmpty:
                break
        
        async with self._lock:
            self._created_count = 0

# Monitoring and observability patterns
class HealthChecker:
    """Health checking utility for agents and services"""
    
    def __init__(self):
        self.checks = {}
        self.results = {}
    
    def register_check(self, name: str, check_func: Callable[[], Dict[str, Any]], 
                      timeout: float = 5.0, critical: bool = False):
        """Register a health check"""
        self.checks[name] = {
            'func': check_func,
            'timeout': timeout,
            'critical': critical
        }
    
    async def run_all_checks(self) -> Dict[str, Any]:
        """Run all registered health checks"""
        results = {}
        overall_healthy = True
        
        for name, check_config in self.checks.items():
            try:
                # Run check with timeout
                if asyncio.iscoroutinefunction(check_config['func']):
                    result = await asyncio.wait_for(
                        check_config['func'](), 
                        timeout=check_config['timeout']
                    )
                else:
                    result = check_config['func']()
                
                is_healthy = result.get('healthy', True)
                results[name] = {
                    'healthy': is_healthy,
                    'details': result,
                    'critical': check_config['critical']
                }
                
                if check_config['critical'] and not is_healthy:
                    overall_healthy = False
                    
            except Exception as e:
                results[name] = {
                    'healthy': False,
                    'error': str(e),
                    'critical': check_config['critical']
                }
                
                if check_config['critical']:
                    overall_healthy = False
        
        self.results = results
        
        return {
            'overall_healthy': overall_healthy,
            'checks': results,
            'timestamp': time.time()
        }
    
    def get_status(self) -> Dict[str, Any]:
        """Get last health check status"""
        return self.results

# Event system for decoupled communication
class EventBus:
    """Simple event bus for decoupled communication"""
    
    def __init__(self):
        self.subscribers = {}
        self.middleware = []
    
    def subscribe(self, event_type: str, handler: Callable):
        """Subscribe to an event type"""
        if event_type not in self.subscribers:
            self.subscribers[event_type] = []
        self.subscribers[event_type].append(handler)
    
    def unsubscribe(self, event_type: str, handler: Callable):
        """Unsubscribe from an event type"""
        if event_type in self.subscribers:
            self.subscribers[event_type].remove(handler)
    
    def add_middleware(self, middleware_func: Callable):
        """Add middleware to process all events"""
        self.middleware.append(middleware_func)
    
    async def publish(self, event_type: str, data: Any = None):
        """Publish an event"""
        event = {
            'type': event_type,
            'data': data,
            'timestamp': time.time()
        }
        
        # Apply middleware
        for middleware in self.middleware:
            try:
                if asyncio.iscoroutinefunction(middleware):
                    event = await middleware(event)
                else:
                    event = middleware(event)
                
                if event is None:
                    return  # Middleware stopped the event
            except Exception as e:
                logging.error(f"Event middleware error: {e}")
        
        # Notify subscribers
        if event_type in self.subscribers:
            for handler in self.subscribers[event_type]:
                try:
                    if asyncio.iscoroutinefunction(handler):
                        await handler(event)
                    else:
                        handler(event)
                except Exception as e:
                    logging.error(f"Event handler error: {e}")

# Example implementation using best practices
class ExampleAgent(BaseAgent):
    """Example agent implementing best practices"""
    
    def __init__(self, config: AgentConfig):
        super().__init__(config)
        self.initialized = False
    
    async def initialize(self) -> bool:
        """Initialize the agent"""
        try:
            self.logger.info("Initializing example agent")
            
            # Simulate initialization work
            await asyncio.sleep(0.1)
            
            self.initialized = True
            return True
            
        except Exception as e:
            self.logger.error(f"Initialization failed: {e}")
            return False
    
    async def process_request(self, request: str) -> str:
        """Process a request"""
        if not self.initialized:
            raise ProcessingError("Agent not initialized")
        
        # Simulate processing
        await asyncio.sleep(0.1)
        
        if "error" in request.lower():
            raise ProcessingError("Simulated processing error")
        
        return f"Processed: {request}"
    
    async def cleanup(self):
        """Cleanup resources"""
        self.logger.info("Cleaning up example agent")
        self.initialized = False

# Utility functions for best practices
def setup_logging(log_level: str = "INFO", log_file: str = None) -> logging.Logger:
    """Setup standardized logging configuration"""
    logging.basicConfig(
        level=getattr(logging, log_level),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(),
            *([] if log_file is None else [logging.FileHandler(log_file)])
        ]
    )
    
    return logging.getLogger(__name__)

def create_agent_factory(agent_class: type, config_template: Dict[str, Any]) -> Callable:
    """Create a factory function for agents"""
    def factory(agent_id: str, **config_overrides) -> BaseAgent:
        config_dict = {**config_template, **config_overrides}
        config = AgentConfig(agent_id=agent_id, **config_dict)
        return agent_class(config)
    
    return factory

# Example usage demonstrating best practices
async def best_practices_example():
    """Example demonstrating best practices implementation"""
    
    # Setup logging
    logger = setup_logging("INFO")
    logger.info("Starting best practices example")
    
    # Configuration management
    config_manager = ConfigManager()
    agent_config = AgentConfig(
        agent_id="example_agent",
        max_concurrent_requests=5,
        request_timeout=10.0
    )
    config_manager.register_config("agent", agent_config)
    
    # Service container
    container = ServiceContainer()
    container.register_service("config_manager", config_manager)
    container.register_service("logger", logger)
    
    # Event bus
    event_bus = EventBus()
    
    # Add event middleware for logging
    async def log_events(event):
        logger.info(f"Event: {event['type']} at {event['timestamp']}")
        return event
    
    event_bus.add_middleware(log_events)
    
    # Health checker
    health_checker = HealthChecker()
    
    def check_memory():
        import psutil
        memory_percent = psutil.virtual_memory().percent
        return {
            'healthy': memory_percent < 90,
            'memory_percent': memory_percent
        }
    
    health_checker.register_check("memory", check_memory, critical=True)
    
    # Create and start agent
    agent = ExampleAgent(agent_config)
    await agent.start()
    
    try:
        # Test agent functionality
        result = await agent.handle_request("Hello, world!")
        logger.info(f"Agent result: {result}")
        
        # Publish event
        await event_bus.publish("agent_request_processed", result)
        
        # Run health checks
        health_status = await health_checker.run_all_checks()
        logger.info(f"Health status: {health_status}")
        
        # Get agent status
        status = agent.get_status()
        logger.info(f"Agent status: {status}")
        
    finally:
        # Cleanup
        await agent.stop()
    
    logger.info("Best practices example completed")

if __name__ == "__main__":
    # Run best practices example
    asyncio.run(best_practices_example())
