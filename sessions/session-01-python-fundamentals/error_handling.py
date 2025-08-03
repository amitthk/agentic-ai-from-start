# Error handling patterns for robust agent operations
from typing import Dict, Any, Optional
import logging
import traceback
from functools import wraps

# Custom exception for agent errors
class AgentError(Exception):
    """Custom exception for agent errors"""
    pass

class NetworkError(AgentError):
    """Network-related errors"""
    pass

class ValidationError(AgentError):
    """Input validation errors"""
    pass

def robust_agent_function(data: Any) -> Dict[str, Any]:
    """Agent function with proper error handling"""
    try:
        # Process data
        if not data:
            raise ValidationError("No data provided")
        
        if isinstance(data, str) and len(data) == 0:
            raise ValidationError("Empty string provided")
        
        # Mock processing
        result = f"Processed: {data}"
        return {"status": "success", "result": result}
        
    except ValidationError as e:
        return {"status": "validation_error", "message": str(e)}
    except AgentError as e:
        return {"status": "agent_error", "message": str(e)}
    except Exception as e:
        # Log unexpected errors
        logging.error(f"Unexpected error in agent function: {e}")
        logging.error(traceback.format_exc())
        return {"status": "error", "message": "An unexpected error occurred"}

def retry_on_failure(max_retries: int = 3, delay: float = 1.0):
    """Decorator to retry function calls on failure"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    if attempt < max_retries - 1:
                        print(f"Attempt {attempt + 1} failed: {e}. Retrying in {delay}s...")
                        import time
                        time.sleep(delay)
                    else:
                        print(f"All {max_retries} attempts failed.")
            
            raise last_exception
        return wrapper
    return decorator

@retry_on_failure(max_retries=3, delay=0.5)
def unreliable_api_call(success_rate: float = 0.3) -> Dict[str, Any]:
    """Simulates an unreliable API call for testing retry logic"""
    import random
    
    if random.random() < success_rate:
        return {"status": "success", "data": "API call successful"}
    else:
        raise NetworkError("Simulated network failure")

class AgentLogger:
    """Centralized logging for agent operations"""
    
    def __init__(self, name: str = "agent"):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(logging.INFO)
        
        # Create console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        
        # Create file handler
        file_handler = logging.FileHandler('agent.log')
        file_handler.setLevel(logging.DEBUG)
        
        # Create formatter
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        console_handler.setFormatter(formatter)
        file_handler.setFormatter(formatter)
        
        # Add handlers to logger
        if not self.logger.handlers:
            self.logger.addHandler(console_handler)
            self.logger.addHandler(file_handler)
    
    def log_action(self, action: str, result: str, level: str = "info"):
        """Log agent actions with different severity levels"""
        message = f"Action: {action} | Result: {result}"
        
        if level == "debug":
            self.logger.debug(message)
        elif level == "info":
            self.logger.info(message)
        elif level == "warning":
            self.logger.warning(message)
        elif level == "error":
            self.logger.error(message)
        elif level == "critical":
            self.logger.critical(message)
    
    def log_error(self, error: Exception, context: str = ""):
        """Log errors with full context"""
        self.logger.error(f"Error in {context}: {str(error)}")
        self.logger.debug(f"Full traceback:\n{traceback.format_exc()}")

# Example usage and testing
if __name__ == "__main__":
    # Setup logging
    agent_logger = AgentLogger("test_agent")
    
    # Test robust function
    print("Testing robust_agent_function:")
    print(robust_agent_function("valid data"))
    print(robust_agent_function(""))
    print(robust_agent_function(None))
    
    # Test retry mechanism
    print("\nTesting retry mechanism:")
    try:
        result = unreliable_api_call(success_rate=0.3)
        print(f"Success: {result}")
    except Exception as e:
        print(f"Final failure: {e}")
        agent_logger.log_error(e, "unreliable_api_call")
    
    # Test logging
    agent_logger.log_action("test_action", "completed successfully")
    agent_logger.log_action("another_action", "failed", "error")
