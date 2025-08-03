#!/usr/bin/env python3
"""
Session 9: Deployment & Production Systems - Monitoring Module
Comprehensive monitoring, logging, and alerting for production agent systems

This module provides monitoring capabilities including metrics collection,
dashboard generation, and alerting systems.
"""

import time
import json
import logging
import asyncio
from typing import Dict, List, Any, Optional, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
import sqlite3
import threading
from collections import defaultdict, deque
import functools

# Monitoring configuration
@dataclass
class MonitoringConfig:
    """Configuration for monitoring system"""
    metrics_retention_days: int = 30
    alert_cooldown_minutes: int = 15
    health_check_interval_seconds: int = 60
    log_rotation_size_mb: int = 100
    enable_detailed_logging: bool = True
    dashboard_update_interval_seconds: int = 30

# Metrics data structures
@dataclass
class MetricPoint:
    """Single metric data point"""
    timestamp: float
    value: float
    labels: Dict[str, str]

@dataclass
class Alert:
    """Alert definition"""
    name: str
    condition: str
    threshold: float
    message: str
    severity: str  # info, warning, error, critical
    cooldown_until: Optional[float] = None
    triggered_count: int = 0

# Enhanced metrics collector
class MetricsCollector:
    """Collect and store metrics with time series support"""
    
    def __init__(self, config: MonitoringConfig):
        self.config = config
        self.metrics_db = self._init_metrics_db()
        self.in_memory_metrics = defaultdict(lambda: deque(maxlen=1000))
        self.lock = threading.Lock()
        
        # Start background cleanup task
        self.cleanup_task = asyncio.create_task(self._cleanup_old_metrics())
    
    def _init_metrics_db(self) -> sqlite3.Connection:
        """Initialize metrics database"""
        conn = sqlite3.connect("metrics.db", check_same_thread=False)
        
        conn.execute("""
            CREATE TABLE IF NOT EXISTS metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                metric_name TEXT NOT NULL,
                timestamp REAL NOT NULL,
                value REAL NOT NULL,
                labels TEXT,
                INDEX(metric_name, timestamp)
            )
        """)
        
        conn.execute("""
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                alert_name TEXT NOT NULL,
                timestamp REAL NOT NULL,
                severity TEXT NOT NULL,
                message TEXT NOT NULL,
                resolved BOOLEAN DEFAULT FALSE,
                INDEX(timestamp, resolved)
            )
        """)
        
        conn.commit()
        return conn
    
    def record_metric(self, name: str, value: float, labels: Dict[str, str] = None):
        """Record a metric data point"""
        timestamp = time.time()
        labels = labels or {}
        
        metric_point = MetricPoint(timestamp, value, labels)
        
        with self.lock:
            # Store in memory for fast access
            self.in_memory_metrics[name].append(metric_point)
            
            # Store in database for persistence
            try:
                self.metrics_db.execute("""
                    INSERT INTO metrics (metric_name, timestamp, value, labels)
                    VALUES (?, ?, ?, ?)
                """, (name, timestamp, value, json.dumps(labels)))
                self.metrics_db.commit()
            except Exception as e:
                logging.error(f"Failed to store metric in database: {e}")
    
    def get_metric_history(self, name: str, start_time: float = None, end_time: float = None) -> List[MetricPoint]:
        """Get metric history from database"""
        if start_time is None:
            start_time = time.time() - 3600  # Last hour by default
        if end_time is None:
            end_time = time.time()
        
        cursor = self.metrics_db.execute("""
            SELECT timestamp, value, labels
            FROM metrics
            WHERE metric_name = ? AND timestamp BETWEEN ? AND ?
            ORDER BY timestamp
        """, (name, start_time, end_time))
        
        return [
            MetricPoint(timestamp, value, json.loads(labels))
            for timestamp, value, labels in cursor.fetchall()
        ]
    
    def get_recent_metrics(self, name: str, count: int = 100) -> List[MetricPoint]:
        """Get recent metrics from in-memory storage"""
        with self.lock:
            metrics = list(self.in_memory_metrics[name])
            return metrics[-count:]
    
    def get_metric_summary(self, name: str, duration_seconds: int = 3600) -> Dict[str, float]:
        """Get metric summary statistics"""
        start_time = time.time() - duration_seconds
        metrics = self.get_metric_history(name, start_time)
        
        if not metrics:
            return {"count": 0}
        
        values = [m.value for m in metrics]
        
        return {
            "count": len(values),
            "min": min(values),
            "max": max(values),
            "avg": sum(values) / len(values),
            "latest": values[-1],
            "p95": sorted(values)[int(len(values) * 0.95)] if len(values) > 0 else 0
        }
    
    async def _cleanup_old_metrics(self):
        """Clean up old metrics from database"""
        while True:
            try:
                cutoff_time = time.time() - (self.config.metrics_retention_days * 24 * 3600)
                
                with self.lock:
                    self.metrics_db.execute("""
                        DELETE FROM metrics WHERE timestamp < ?
                    """, (cutoff_time,))
                    self.metrics_db.commit()
                
                await asyncio.sleep(3600)  # Run every hour
                
            except Exception as e:
                logging.error(f"Metrics cleanup failed: {e}")
                await asyncio.sleep(300)  # Retry after 5 minutes

# Alert manager
class AlertManager:
    """Manage alerts and notifications"""
    
    def __init__(self, config: MonitoringConfig, metrics_collector: MetricsCollector):
        self.config = config
        self.metrics_collector = metrics_collector
        self.alerts = {}
        self.alert_handlers = []
        
        # Built-in alert conditions
        self.register_default_alerts()
    
    def register_alert(self, alert: Alert):
        """Register a new alert"""
        self.alerts[alert.name] = alert
    
    def register_default_alerts(self):
        """Register default system alerts"""
        default_alerts = [
            Alert(
                name="high_error_rate",
                condition="error_rate > threshold",
                threshold=0.1,  # 10% error rate
                message="High error rate detected: {value:.2%}",
                severity="warning"
            ),
            Alert(
                name="slow_response_time",
                condition="avg_response_time > threshold",
                threshold=5.0,  # 5 seconds
                message="Slow response time detected: {value:.2f}s",
                severity="warning"
            ),
            Alert(
                name="circuit_breaker_open",
                condition="circuit_breaker_state == 'open'",
                threshold=1,
                message="Circuit breaker is open",
                severity="error"
            ),
            Alert(
                name="low_success_rate",
                condition="success_rate < threshold",
                threshold=0.95,  # 95% success rate
                message="Low success rate detected: {value:.2%}",
                severity="error"
            )
        ]
        
        for alert in default_alerts:
            self.register_alert(alert)
    
    def add_alert_handler(self, handler: Callable[[Alert, float, str], None]):
        """Add alert handler function"""
        self.alert_handlers.append(handler)
    
    async def check_alerts(self):
        """Check all alerts and trigger notifications"""
        current_time = time.time()
        
        for alert_name, alert in self.alerts.items():
            # Skip if in cooldown
            if alert.cooldown_until and current_time < alert.cooldown_until:
                continue
            
            # Check alert condition
            triggered, value, message = self._evaluate_alert_condition(alert)
            
            if triggered:
                # Set cooldown
                alert.cooldown_until = current_time + (self.config.alert_cooldown_minutes * 60)
                alert.triggered_count += 1
                
                # Store alert in database
                self._store_alert(alert, message)
                
                # Notify handlers
                for handler in self.alert_handlers:
                    try:
                        handler(alert, value, message)
                    except Exception as e:
                        logging.error(f"Alert handler failed: {e}")
    
    def _evaluate_alert_condition(self, alert: Alert) -> tuple[bool, float, str]:
        """Evaluate if alert condition is met"""
        try:
            if alert.name == "high_error_rate":
                summary = self.metrics_collector.get_metric_summary("requests_failed")
                total_summary = self.metrics_collector.get_metric_summary("requests_total")
                
                if total_summary["count"] > 0:
                    error_rate = summary["count"] / total_summary["count"]
                    if error_rate > alert.threshold:
                        return True, error_rate, alert.message.format(value=error_rate)
            
            elif alert.name == "slow_response_time":
                summary = self.metrics_collector.get_metric_summary("response_time")
                if summary["count"] > 0 and summary["avg"] > alert.threshold:
                    return True, summary["avg"], alert.message.format(value=summary["avg"])
            
            elif alert.name == "low_success_rate":
                success_summary = self.metrics_collector.get_metric_summary("requests_successful")
                total_summary = self.metrics_collector.get_metric_summary("requests_total")
                
                if total_summary["count"] > 0:
                    success_rate = success_summary["count"] / total_summary["count"]
                    if success_rate < alert.threshold:
                        return True, success_rate, alert.message.format(value=success_rate)
            
            return False, 0, ""
            
        except Exception as e:
            logging.error(f"Error evaluating alert {alert.name}: {e}")
            return False, 0, ""
    
    def _store_alert(self, alert: Alert, message: str):
        """Store alert in database"""
        try:
            self.metrics_collector.metrics_db.execute("""
                INSERT INTO alerts (alert_name, timestamp, severity, message)
                VALUES (?, ?, ?, ?)
            """, (alert.name, time.time(), alert.severity, message))
            self.metrics_collector.metrics_db.commit()
        except Exception as e:
            logging.error(f"Failed to store alert: {e}")
    
    def get_recent_alerts(self, hours: int = 24) -> List[Dict[str, Any]]:
        """Get recent alerts"""
        start_time = time.time() - (hours * 3600)
        
        cursor = self.metrics_collector.metrics_db.execute("""
            SELECT alert_name, timestamp, severity, message, resolved
            FROM alerts
            WHERE timestamp > ?
            ORDER BY timestamp DESC
        """, (start_time,))
        
        return [
            {
                "name": name,
                "timestamp": timestamp,
                "severity": severity,
                "message": message,
                "resolved": bool(resolved)
            }
            for name, timestamp, severity, message, resolved in cursor.fetchall()
        ]

# System monitor
class SystemMonitor:
    """Monitor system health and performance"""
    
    def __init__(self, config: MonitoringConfig):
        self.config = config
        self.metrics_collector = MetricsCollector(config)
        self.alert_manager = AlertManager(config, self.metrics_collector)
        self.components = {}
        self.is_running = False
        
        # Register alert handlers
        self.alert_manager.add_alert_handler(self._log_alert)
        self.alert_manager.add_alert_handler(self._console_alert)
    
    def register_component(self, name: str, health_check_func: Callable[[], Dict[str, Any]]):
        """Register a component for monitoring"""
        self.components[name] = {
            "health_check": health_check_func,
            "last_check": 0,
            "status": "unknown"
        }
    
    async def start_monitoring(self):
        """Start the monitoring system"""
        self.is_running = True
        
        # Start monitoring tasks
        tasks = [
            asyncio.create_task(self._monitoring_loop()),
            asyncio.create_task(self._alert_loop())
        ]
        
        await asyncio.gather(*tasks)
    
    def stop_monitoring(self):
        """Stop the monitoring system"""
        self.is_running = False
    
    async def _monitoring_loop(self):
        """Main monitoring loop"""
        while self.is_running:
            try:
                # Check component health
                for name, component in self.components.items():
                    try:
                        health_status = component["health_check"]()
                        component["status"] = health_status.get("status", "unknown")
                        component["last_check"] = time.time()
                        
                        # Record health metric
                        health_value = 1 if health_status.get("status") == "healthy" else 0
                        self.metrics_collector.record_metric(
                            f"component_health",
                            health_value,
                            {"component": name}
                        )
                        
                    except Exception as e:
                        logging.error(f"Health check failed for {name}: {e}")
                        component["status"] = "error"
                
                await asyncio.sleep(self.config.health_check_interval_seconds)
                
            except Exception as e:
                logging.error(f"Monitoring loop error: {e}")
                await asyncio.sleep(5)
    
    async def _alert_loop(self):
        """Alert checking loop"""
        while self.is_running:
            try:
                await self.alert_manager.check_alerts()
                await asyncio.sleep(60)  # Check alerts every minute
                
            except Exception as e:
                logging.error(f"Alert loop error: {e}")
                await asyncio.sleep(30)
    
    def _log_alert(self, alert: Alert, value: float, message: str):
        """Log alert to file"""
        logging.warning(f"ALERT [{alert.severity.upper()}] {alert.name}: {message}")
    
    def _console_alert(self, alert: Alert, value: float, message: str):
        """Print alert to console"""
        print(f"🚨 [{alert.severity.upper()}] {alert.name}: {message}")
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get overall system status"""
        healthy_components = sum(1 for c in self.components.values() if c["status"] == "healthy")
        total_components = len(self.components)
        
        return {
            "overall_status": "healthy" if healthy_components == total_components else "degraded",
            "healthy_components": healthy_components,
            "total_components": total_components,
            "components": {
                name: {
                    "status": comp["status"],
                    "last_check": comp["last_check"]
                }
                for name, comp in self.components.items()
            },
            "recent_alerts": self.alert_manager.get_recent_alerts(1),  # Last hour
            "timestamp": time.time()
        }
    
    def get_dashboard_data(self) -> Dict[str, Any]:
        """Get data for monitoring dashboard"""
        return {
            "system_status": self.get_system_status(),
            "metrics_summary": {
                "requests_total": self.metrics_collector.get_metric_summary("requests_total"),
                "requests_successful": self.metrics_collector.get_metric_summary("requests_successful"),
                "requests_failed": self.metrics_collector.get_metric_summary("requests_failed"),
                "response_time": self.metrics_collector.get_metric_summary("response_time"),
            },
            "recent_alerts": self.alert_manager.get_recent_alerts(24),
            "timestamp": time.time()
        }

# Decorator for automatic monitoring
def monitor_function(metric_name: str = None, labels: Dict[str, str] = None):
    """Decorator to automatically monitor function execution"""
    def decorator(func):
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            start_time = time.time()
            name = metric_name or f"{func.__module__}.{func.__name__}"
            
            try:
                result = await func(*args, **kwargs)
                
                # Record success metrics
                execution_time = time.time() - start_time
                monitor_instance = getattr(func, '_monitor_instance', None)
                
                if monitor_instance:
                    monitor_instance.metrics_collector.record_metric(
                        f"{name}_duration", execution_time, labels
                    )
                    monitor_instance.metrics_collector.record_metric(
                        f"{name}_success", 1, labels
                    )
                
                return result
                
            except Exception as e:
                # Record failure metrics
                execution_time = time.time() - start_time
                monitor_instance = getattr(func, '_monitor_instance', None)
                
                if monitor_instance:
                    monitor_instance.metrics_collector.record_metric(
                        f"{name}_duration", execution_time, labels
                    )
                    monitor_instance.metrics_collector.record_metric(
                        f"{name}_failure", 1, labels
                    )
                
                raise
        
        def sync_wrapper(*args, **kwargs):
            start_time = time.time()
            name = metric_name or f"{func.__module__}.{func.__name__}"
            
            try:
                result = func(*args, **kwargs)
                
                # Record success metrics
                execution_time = time.time() - start_time
                monitor_instance = getattr(func, '_monitor_instance', None)
                
                if monitor_instance:
                    monitor_instance.metrics_collector.record_metric(
                        f"{name}_duration", execution_time, labels
                    )
                    monitor_instance.metrics_collector.record_metric(
                        f"{name}_success", 1, labels
                    )
                
                return result
                
            except Exception as e:
                # Record failure metrics
                execution_time = time.time() - start_time
                monitor_instance = getattr(func, '_monitor_instance', None)
                
                if monitor_instance:
                    monitor_instance.metrics_collector.record_metric(
                        f"{name}_duration", execution_time, labels
                    )
                    monitor_instance.metrics_collector.record_metric(
                        f"{name}_failure", 1, labels
                    )
                
                raise
        
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator

# Example usage
async def monitoring_example():
    """Example of setting up monitoring"""
    
    # Create monitoring system
    config = MonitoringConfig()
    monitor = SystemMonitor(config)
    
    # Register components for monitoring
    def agent_health_check():
        return {"status": "healthy", "timestamp": time.time()}
    
    def database_health_check():
        return {"status": "healthy", "connection_pool": "active"}
    
    monitor.register_component("agent", agent_health_check)
    monitor.register_component("database", database_health_check)
    
    # Add custom alert
    custom_alert = Alert(
        name="custom_metric_alert",
        condition="custom_metric > threshold",
        threshold=100,
        message="Custom metric exceeded threshold: {value}",
        severity="info"
    )
    monitor.alert_manager.register_alert(custom_alert)
    
    # Record some test metrics
    for i in range(10):
        monitor.metrics_collector.record_metric("test_metric", i * 10)
        monitor.metrics_collector.record_metric("requests_total", 1)
        if i % 3 == 0:
            monitor.metrics_collector.record_metric("requests_failed", 1)
        else:
            monitor.metrics_collector.record_metric("requests_successful", 1)
        
        await asyncio.sleep(0.1)
    
    # Get dashboard data
    dashboard_data = monitor.get_dashboard_data()
    print("Dashboard Data:")
    print(json.dumps(dashboard_data, indent=2, default=str))
    
    # Check alerts manually
    await monitor.alert_manager.check_alerts()
    
    return monitor

if __name__ == "__main__":
    # Run monitoring example
    asyncio.run(monitoring_example())
