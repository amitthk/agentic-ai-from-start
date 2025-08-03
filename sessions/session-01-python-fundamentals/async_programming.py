# Async programming for concurrent agent operations
import asyncio
import aiohttp
from typing import Dict, List

async def async_api_call(session, url: str) -> Dict:
    """Async API call for better performance"""
    try:
        async with session.get(url) as response:
            return await response.json()
    except Exception as e:
        return {"error": str(e)}

async def parallel_agent_tasks():
    """Run multiple agent tasks concurrently"""
    async with aiohttp.ClientSession() as session:
        tasks = [
            async_api_call(session, "https://jsonplaceholder.typicode.com/users/1"),
            async_api_call(session, "https://jsonplaceholder.typicode.com/users/2")
        ]
        results = await asyncio.gather(*tasks)
        return results

async def sequential_vs_parallel_demo():
    """Demonstrate the difference between sequential and parallel execution"""
    import time
    
    # Sequential execution
    start_time = time.time()
    async with aiohttp.ClientSession() as session:
        result1 = await async_api_call(session, "https://jsonplaceholder.typicode.com/users/1")
        result2 = await async_api_call(session, "https://jsonplaceholder.typicode.com/users/2")
    sequential_time = time.time() - start_time
    
    # Parallel execution
    start_time = time.time()
    parallel_results = await parallel_agent_tasks()
    parallel_time = time.time() - start_time
    
    print(f"Sequential execution time: {sequential_time:.2f}s")
    print(f"Parallel execution time: {parallel_time:.2f}s")
    print(f"Speed improvement: {sequential_time/parallel_time:.2f}x")

# Example usage
if __name__ == "__main__":
    print("Running async programming examples...")
    
    # Run parallel tasks
    results = asyncio.run(parallel_agent_tasks())
    print(f"Parallel results: {len(results)} responses received")
    
    # Run performance comparison
    asyncio.run(sequential_vs_parallel_demo())
