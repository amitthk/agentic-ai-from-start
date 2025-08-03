# Session 9: Deployment & Production Systems

This session covers deploying AI agents to production with proper monitoring, scaling, and reliability patterns.

## Learning Objectives

- Deploy agents as production APIs using FastAPI and containerization
- Implement monitoring, logging, and observability for production agent systems
- Design scalable architectures with load balancing and auto-scaling
- Build CI/CD pipelines for reliable agent deployment and updates

## Files Overview

### Core Implementation Files

- **`deployment.py`** - FastAPI-based production deployment setup
  - Production-ready API endpoints
  - Authentication and security middleware  
  - Rate limiting and request validation
  - Health checks and status monitoring
  - Graceful startup/shutdown handling

- **`production_setup.py`** - Production configuration and infrastructure
  - Environment-based configuration management
  - Circuit breaker patterns for fault tolerance
  - Retry mechanisms with exponential backoff
  - Load balancing across multiple agent instances
  - Production metrics collection and monitoring

- **`monitoring.py`** - Comprehensive monitoring and alerting
  - Metrics collection with time-series storage
  - Alert management with configurable thresholds
  - System health monitoring
  - Dashboard data generation
  - Performance monitoring decorators

## Key Concepts

### 1. Production Deployment Architecture

```python
# FastAPI production setup with proper lifecycle management
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    await initialize_agents()
    yield
    # Shutdown
    await cleanup_agents()

app = FastAPI(lifespan=lifespan)
```

### 2. Circuit Breaker Pattern

```python
class CircuitBreaker:
    def can_execute(self) -> bool:
        if self.state == "open":
            if time.time() - self.last_failure_time > self.timeout:
                self.state = "half-open"
                return True
            return False
        return True
```

### 3. Production Metrics

```python
class MetricsCollector:
    def record_metric(self, name: str, value: float, labels: Dict[str, str] = None):
        # Store in both memory and database for fast access
        self.in_memory_metrics[name].append(metric_point)
        self.metrics_db.execute("INSERT INTO metrics ...")
```

## Installation

```bash
pip install -r requirements.txt
```

## Usage Examples

### 1. Starting the Production API

```bash
# Set environment variables
export API_TOKEN="your-secure-token"
export REDIS_HOST="localhost"
export OPENAI_API_KEY="your-api-key"

# Run the production server
python deployment.py
```

### 2. Setting Up Production Infrastructure

```python
from production_setup import ProductionConfig, AgentLoadBalancer, ProductionAgent

# Initialize configuration from environment
config = ProductionConfig.from_env()

# Create load-balanced agent pool
load_balancer = AgentLoadBalancer()
for i in range(3):
    agent = ProductionAgent(config, f"agent_{i}")
    load_balancer.add_agent(agent)

# Process requests with load balancing
agent = load_balancer.get_next_agent()
result = await agent.process_with_retry("Hello, production!")
```

### 3. Monitoring Setup

```python
from monitoring import SystemMonitor, MonitoringConfig

# Create monitoring system
config = MonitoringConfig()
monitor = SystemMonitor(config)

# Register components for health monitoring
monitor.register_component("agent", agent_health_check)
monitor.register_component("database", database_health_check)

# Start monitoring
await monitor.start_monitoring()
```

## Production Checklist

### Security
- [ ] API authentication implemented
- [ ] Rate limiting configured
- [ ] Input validation in place
- [ ] HTTPS enabled
- [ ] Environment variables secured

### Reliability
- [ ] Circuit breakers configured
- [ ] Retry mechanisms implemented
- [ ] Health checks working
- [ ] Graceful shutdown handling
- [ ] Error monitoring active

### Scalability
- [ ] Load balancing configured
- [ ] Auto-scaling rules defined
- [ ] Database connection pooling
- [ ] Caching strategy implemented
- [ ] Resource limits set

### Monitoring
- [ ] Metrics collection active
- [ ] Alerting rules configured
- [ ] Log aggregation working
- [ ] Dashboard deployed
- [ ] Performance monitoring enabled

## Deployment Options

### Docker Deployment

```bash
# Build image
docker build -t agent-api .

# Run container
docker run -p 8000:8000 \
  -e API_TOKEN=your-token \
  -e REDIS_HOST=redis \
  agent-api
```

### Docker Compose

```bash
# Start full stack
docker-compose up -d

# Scale agents
docker-compose up --scale agent-api=3
```

### Kubernetes

```bash
# Deploy to Kubernetes
kubectl apply -f k8s-deployment.yaml

# Check status
kubectl get pods -l app=agent-api
```

## Performance Considerations

- **Concurrency**: Configure appropriate worker counts based on workload
- **Memory**: Monitor memory usage, implement memory limits
- **Database**: Use connection pooling, implement read replicas
- **Caching**: Cache frequent responses, use Redis for session data
- **Load Testing**: Regular load testing to validate performance

## Troubleshooting

### Common Issues

1. **High Memory Usage**: Check for memory leaks, implement cleanup
2. **Slow Response Times**: Profile bottlenecks, optimize processing
3. **Circuit Breaker Open**: Check error rates, verify dependencies
4. **Rate Limiting**: Monitor request patterns, adjust limits
5. **Health Check Failures**: Verify component status, check connections

### Monitoring Commands

```bash
# Check API health
curl http://localhost:8000/health

# Get agent statistics
curl -H "Authorization: Bearer your-token" \
     http://localhost:8000/agent/stats

# View metrics
curl http://localhost:8000/metrics
```

## Best Practices

1. **Environment Configuration**: Use environment variables for all config
2. **Graceful Degradation**: Implement fallbacks for service failures
3. **Resource Management**: Proper cleanup of connections and resources
4. **Error Handling**: Comprehensive error handling and logging
5. **Documentation**: Keep deployment documentation up to date

## Next Steps

- Implement container orchestration (Kubernetes)
- Set up CI/CD pipelines
- Add distributed tracing
- Implement blue-green deployments
- Set up disaster recovery procedures
