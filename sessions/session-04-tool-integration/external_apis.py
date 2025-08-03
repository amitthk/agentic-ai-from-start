import openai
import requests
import json
import asyncio
import aiohttp
from typing import Dict, Any, List
import os
from dotenv import load_dotenv

load_dotenv()

class ExternalAPITool:
    """Base class for external API integrations"""
    
    def __init__(self, api_key: str = None, base_url: str = None):
        self.api_key = api_key
        self.base_url = base_url
        self.session = requests.Session()
        if api_key:
            self.session.headers.update({"Authorization": f"Bearer {api_key}"})
    
    def make_request(self, endpoint: str, method: str = "GET", data: Dict = None) -> Dict:
        """Make HTTP request to external API"""
        url = f"{self.base_url}/{endpoint}" if self.base_url else endpoint
        
        try:
            if method == "GET":
                response = self.session.get(url, params=data)
            elif method == "POST":
                response = self.session.post(url, json=data)
            elif method == "PUT":
                response = self.session.put(url, json=data)
            elif method == "DELETE":
                response = self.session.delete(url)
            
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            return {"error": str(e)}

class WeatherAPI(ExternalAPITool):
    """Integration with weather API"""
    
    def __init__(self, api_key: str):
        super().__init__(api_key, "https://api.openweathermap.org/data/2.5")
    
    def get_current_weather(self, city: str, units: str = "metric") -> Dict:
        """Get current weather for a city"""
        endpoint = "weather"
        params = {
            "q": city,
            "appid": self.api_key,
            "units": units
        }
        return self.make_request(endpoint, data=params)
    
    def get_forecast(self, city: str, days: int = 5) -> Dict:
        """Get weather forecast"""
        endpoint = "forecast"
        params = {
            "q": city,
            "appid": self.api_key,
            "cnt": days * 8  # 8 forecasts per day (3-hour intervals)
        }
        return self.make_request(endpoint, data=params)

class NewsAPI(ExternalAPITool):
    """Integration with news API"""
    
    def __init__(self, api_key: str):
        super().__init__(api_key, "https://newsapi.org/v2")
    
    def get_top_headlines(self, country: str = "us", category: str = None) -> Dict:
        """Get top headlines"""
        endpoint = "top-headlines"
        params = {
            "country": country,
            "apiKey": self.api_key
        }
        if category:
            params["category"] = category
        return self.make_request(endpoint, data=params)
    
    def search_news(self, query: str, language: str = "en") -> Dict:
        """Search for news articles"""
        endpoint = "everything"
        params = {
            "q": query,
            "language": language,
            "apiKey": self.api_key,
            "sortBy": "publishedAt"
        }
        return self.make_request(endpoint, data=params)

class SlackAPI(ExternalAPITool):
    """Integration with Slack API"""
    
    def __init__(self, bot_token: str):
        super().__init__(bot_token, "https://slack.com/api")
        self.session.headers.update({"Authorization": f"Bearer {bot_token}"})
    
    def send_message(self, channel: str, text: str) -> Dict:
        """Send message to Slack channel"""
        endpoint = "chat.postMessage"
        data = {
            "channel": channel,
            "text": text
        }
        return self.make_request(endpoint, method="POST", data=data)
    
    def get_channel_history(self, channel: str, limit: int = 10) -> Dict:
        """Get channel message history"""
        endpoint = "conversations.history"
        params = {
            "channel": channel,
            "limit": limit
        }
        return self.make_request(endpoint, data=params)

class DatabaseAPI:
    """Integration with database systems"""
    
    def __init__(self, connection_string: str):
        self.connection_string = connection_string
        # In a real implementation, you'd use appropriate database drivers
    
    def execute_query(self, query: str, params: List = None) -> List[Dict]:
        """Execute database query (mock implementation)"""
        # Mock response - in real implementation, use actual database connection
        if "SELECT" in query.upper():
            return [
                {"id": 1, "name": "John Doe", "email": "john@example.com"},
                {"id": 2, "name": "Jane Smith", "email": "jane@example.com"}
            ]
        elif "INSERT" in query.upper():
            return [{"affected_rows": 1, "last_insert_id": 123}]
        elif "UPDATE" in query.upper():
            return [{"affected_rows": 1}]
        elif "DELETE" in query.upper():
            return [{"affected_rows": 1}]
        else:
            return [{"result": "Query executed successfully"}]

class EmailServiceAPI(ExternalAPITool):
    """Integration with email service API"""
    
    def __init__(self, api_key: str, service_url: str):
        super().__init__(api_key, service_url)
    
    def send_email(self, to: str, subject: str, body: str, 
                   sender: str = None, html: bool = False) -> Dict:
        """Send email via API"""
        endpoint = "send"
        data = {
            "to": to,
            "subject": subject,
            "body": body,
            "html": html
        }
        if sender:
            data["from"] = sender
        
        return self.make_request(endpoint, method="POST", data=data)
    
    def get_email_status(self, message_id: str) -> Dict:
        """Get email delivery status"""
        endpoint = f"status/{message_id}"
        return self.make_request(endpoint)

class FileStorageAPI(ExternalAPITool):
    """Integration with cloud file storage API"""
    
    def __init__(self, api_key: str, service_url: str):
        super().__init__(api_key, service_url)
    
    def upload_file(self, file_path: str, remote_path: str) -> Dict:
        """Upload file to cloud storage"""
        # Mock implementation
        return {
            "status": "success",
            "file_id": "file_123456",
            "url": f"{self.base_url}/files/file_123456",
            "remote_path": remote_path
        }
    
    def download_file(self, file_id: str, local_path: str) -> Dict:
        """Download file from cloud storage"""
        # Mock implementation
        return {
            "status": "success",
            "local_path": local_path,
            "size_bytes": 1024
        }
    
    def list_files(self, folder: str = "") -> Dict:
        """List files in cloud storage"""
        # Mock implementation
        return {
            "files": [
                {"id": "file_1", "name": "document1.pdf", "size": 1024},
                {"id": "file_2", "name": "image1.jpg", "size": 2048}
            ]
        }

class APIOrchestrator:
    """Orchestrates multiple API integrations"""
    
    def __init__(self):
        self.apis = {}
        self.openai_client = openai.OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    
    def register_api(self, name: str, api_instance: ExternalAPITool):
        """Register an API integration"""
        self.apis[name] = api_instance
    
    def execute_workflow(self, workflow_steps: List[Dict]) -> List[Dict]:
        """Execute a multi-step workflow across different APIs"""
        results = []
        
        for step in workflow_steps:
            api_name = step.get("api")
            method = step.get("method")
            params = step.get("params", {})
            
            if api_name in self.apis:
                api = self.apis[api_name]
                if hasattr(api, method):
                    try:
                        result = getattr(api, method)(**params)
                        results.append({
                            "step": step,
                            "result": result,
                            "status": "success"
                        })
                    except Exception as e:
                        results.append({
                            "step": step,
                            "error": str(e),
                            "status": "error"
                        })
                else:
                    results.append({
                        "step": step,
                        "error": f"Method '{method}' not found in API '{api_name}'",
                        "status": "error"
                    })
            else:
                results.append({
                    "step": step,
                    "error": f"API '{api_name}' not registered",
                    "status": "error"
                })
        
        return results

class AsyncAPIHandler:
    """Handle multiple API calls asynchronously"""
    
    async def make_async_request(self, session: aiohttp.ClientSession, 
                                url: str, method: str = "GET", 
                                data: Dict = None, headers: Dict = None) -> Dict:
        """Make asynchronous HTTP request"""
        try:
            if method == "GET":
                async with session.get(url, params=data, headers=headers) as response:
                    return await response.json()
            elif method == "POST":
                async with session.post(url, json=data, headers=headers) as response:
                    return await response.json()
        except Exception as e:
            return {"error": str(e)}
    
    async def batch_api_calls(self, requests: List[Dict]) -> List[Dict]:
        """Execute multiple API calls concurrently"""
        async with aiohttp.ClientSession() as session:
            tasks = []
            for req in requests:
                task = self.make_async_request(
                    session,
                    req["url"],
                    req.get("method", "GET"),
                    req.get("data"),
                    req.get("headers")
                )
                tasks.append(task)
            
            return await asyncio.gather(*tasks)

# Example usage and integration patterns
if __name__ == "__main__":
    print("=== External API Integration Examples ===")
    
    # Example 1: Weather API integration
    print("\n1. Weather API Integration (Mock)")
    weather_api = WeatherAPI("mock_api_key")
    weather_result = weather_api.get_current_weather("San Francisco")
    print(f"Weather result: {weather_result}")
    
    # Example 2: Database integration
    print("\n2. Database Integration (Mock)")
    db = DatabaseAPI("mock_connection_string")
    query_result = db.execute_query("SELECT * FROM users LIMIT 5")
    print(f"Query result: {query_result}")
    
    # Example 3: API Orchestration
    print("\n3. API Orchestration Example")
    orchestrator = APIOrchestrator()
    
    # Register APIs
    orchestrator.register_api("weather", weather_api)
    orchestrator.register_api("news", NewsAPI("mock_news_key"))
    
    # Define workflow
    workflow = [
        {
            "api": "weather",
            "method": "get_current_weather",
            "params": {"city": "New York"}
        },
        {
            "api": "news",
            "method": "search_news",
            "params": {"query": "weather New York"}
        }
    ]
    
    # Execute workflow
    workflow_results = orchestrator.execute_workflow(workflow)
    for result in workflow_results:
        print(f"Step result: {result['status']}")
        if result['status'] == 'success':
            print(f"Data: {result['result']}")
        else:
            print(f"Error: {result.get('error', 'Unknown error')}")
    
    # Example 4: Async API calls
    print("\n4. Asynchronous API Calls")
    async_handler = AsyncAPIHandler()
    
    # Mock requests for demonstration
    mock_requests = [
        {"url": "https://jsonplaceholder.typicode.com/posts/1"},
        {"url": "https://jsonplaceholder.typicode.com/posts/2"},
        {"url": "https://jsonplaceholder.typicode.com/posts/3"}
    ]
    
    # Note: In a real scenario, you'd run this with asyncio.run()
    print("Async requests prepared (run with asyncio.run() in real scenario)")
    
    print("\n=== API Integration Setup Complete ===")
