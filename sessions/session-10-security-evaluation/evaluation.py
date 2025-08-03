#!/usr/bin/env python3
"""
Session 10: Security, Evaluation & Advanced Patterns - Evaluation Module
Comprehensive evaluation framework for AI agent systems

This module provides tools for testing, benchmarking, A/B testing,
and performance evaluation of agent systems.
"""

import json
import asyncio
import time
from typing import Dict, List, Any, Tuple, Callable, Optional
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
import statistics
import sqlite3
from concurrent.futures import ThreadPoolExecutor
import hashlib
import random

# Evaluation configuration
@dataclass
class EvaluationConfig:
    """Configuration for evaluation framework"""
    
    # Test execution
    max_concurrent_tests: int = 10
    test_timeout_seconds: int = 30
    retry_failed_tests: bool = True
    max_retries: int = 3
    
    # Metrics
    response_time_percentiles: List[float] = None
    accuracy_threshold: float = 0.8
    
    # Storage
    results_retention_days: int = 90
    store_detailed_results: bool = True
    
    # A/B testing
    min_sample_size: int = 100
    confidence_level: float = 0.95
    
    def __post_init__(self):
        if self.response_time_percentiles is None:
            self.response_time_percentiles = [50, 90, 95, 99]

# Test case definition
@dataclass
class TestCase:
    """Individual test case"""
    id: str
    input_data: str
    expected_output: str
    category: str
    difficulty: str
    metadata: Dict[str, Any] = None
    timeout: float = 30.0
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

@dataclass
class TestResult:
    """Result of a single test case execution"""
    test_id: str
    input_data: str
    expected_output: str
    actual_output: str
    passed: bool
    score: float
    execution_time: float
    error: Optional[str]
    metadata: Dict[str, Any]
    timestamp: datetime

# Agent evaluation framework
class AgentEvaluator:
    """Comprehensive evaluation framework for AI agents"""
    
    def __init__(self, config: EvaluationConfig):
        self.config = config
        self.test_cases = []
        self.evaluation_functions = {}
        self.results_db = self._init_results_db()
        self.executor = ThreadPoolExecutor(max_workers=config.max_concurrent_tests)
    
    def _init_results_db(self) -> sqlite3.Connection:
        """Initialize results database"""
        conn = sqlite3.connect("evaluation_results.db", check_same_thread=False)
        
        conn.execute("""
            CREATE TABLE IF NOT EXISTS test_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                test_id TEXT NOT NULL,
                agent_id TEXT NOT NULL,
                input_data TEXT,
                expected_output TEXT,
                actual_output TEXT,
                passed BOOLEAN,
                score REAL,
                execution_time REAL,
                error_message TEXT,
                metadata TEXT,
                timestamp REAL,
                INDEX(test_id, agent_id, timestamp)
            )
        """)
        
        conn.execute("""
            CREATE TABLE IF NOT EXISTS evaluation_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL,
                agent_id TEXT NOT NULL,
                config TEXT,
                start_time REAL,
                end_time REAL,
                total_tests INTEGER,
                passed_tests INTEGER,
                average_score REAL,
                metadata TEXT,
                INDEX(run_id, agent_id)
            )
        """)
        
        conn.commit()
        return conn
    
    def add_test_case(self, test_case: TestCase):
        """Add a test case to the evaluation suite"""
        self.test_cases.append(test_case)
    
    def add_test_cases_from_file(self, file_path: str, format_type: str = "json"):
        """Load test cases from file"""
        if format_type == "json":
            with open(file_path, 'r') as f:
                data = json.load(f)
                for item in data:
                    test_case = TestCase(
                        id=item['id'],
                        input_data=item['input'],
                        expected_output=item['expected'],
                        category=item.get('category', 'general'),
                        difficulty=item.get('difficulty', 'medium'),
                        metadata=item.get('metadata', {})
                    )
                    self.add_test_case(test_case)
    
    def register_evaluation_function(self, category: str, func: Callable[[str, str], Tuple[bool, float]]):
        """Register custom evaluation function for a category"""
        self.evaluation_functions[category] = func
    
    async def evaluate_agent(self, agent, agent_id: str, test_subset: str = None) -> Dict[str, Any]:
        """Evaluate agent performance across test cases"""
        run_id = f"eval_{int(time.time())}_{agent_id}"
        start_time = time.time()
        
        # Select test cases
        if test_subset:
            test_cases = self._get_test_subset(test_subset)
        else:
            test_cases = self.test_cases
        
        if not test_cases:
            raise ValueError("No test cases available for evaluation")
        
        print(f"Starting evaluation run {run_id} with {len(test_cases)} test cases")
        
        # Execute tests concurrently
        tasks = [
            self._execute_test_case(agent, test_case)
            for test_case in test_cases
        ]
        
        test_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results
        valid_results = []
        errors = []
        
        for i, result in enumerate(test_results):
            if isinstance(result, Exception):
                errors.append({
                    'test_id': test_cases[i].id,
                    'error': str(result)
                })
            else:
                valid_results.append(result)
                # Store in database
                self._store_test_result(result, agent_id, run_id)
        
        # Calculate metrics
        end_time = time.time()
        metrics = self._calculate_metrics(valid_results)
        
        # Store evaluation run
        self._store_evaluation_run(run_id, agent_id, start_time, end_time, valid_results, metrics)
        
        return {
            'run_id': run_id,
            'agent_id': agent_id,
            'start_time': start_time,
            'end_time': end_time,
            'duration': end_time - start_time,
            'total_tests': len(test_cases),
            'successful_tests': len(valid_results),
            'failed_tests': len(errors),
            'test_results': valid_results,
            'errors': errors,
            'metrics': metrics
        }
    
    async def _execute_test_case(self, agent, test_case: TestCase) -> TestResult:
        """Execute a single test case"""
        start_time = time.time()
        
        try:
            # Execute with timeout
            response = await asyncio.wait_for(
                self._call_agent(agent, test_case.input_data),
                timeout=test_case.timeout
            )
            
            execution_time = time.time() - start_time
            
            # Evaluate response
            passed, score = self._evaluate_response(
                response, 
                test_case.expected_output, 
                test_case.category
            )
            
            return TestResult(
                test_id=test_case.id,
                input_data=test_case.input_data,
                expected_output=test_case.expected_output,
                actual_output=response,
                passed=passed,
                score=score,
                execution_time=execution_time,
                error=None,
                metadata=test_case.metadata,
                timestamp=datetime.now()
            )
            
        except asyncio.TimeoutError:
            execution_time = time.time() - start_time
            return TestResult(
                test_id=test_case.id,
                input_data=test_case.input_data,
                expected_output=test_case.expected_output,
                actual_output="",
                passed=False,
                score=0.0,
                execution_time=execution_time,
                error="Timeout",
                metadata=test_case.metadata,
                timestamp=datetime.now()
            )
            
        except Exception as e:
            execution_time = time.time() - start_time
            return TestResult(
                test_id=test_case.id,
                input_data=test_case.input_data,
                expected_output=test_case.expected_output,
                actual_output="",
                passed=False,
                score=0.0,
                execution_time=execution_time,
                error=str(e),
                metadata=test_case.metadata,
                timestamp=datetime.now()
            )
    
    async def _call_agent(self, agent, input_data: str) -> str:
        """Call agent with input data"""
        if hasattr(agent, 'process_message'):
            return await agent.process_message(input_data)
        elif hasattr(agent, 'process'):
            return await agent.process(input_data)
        elif callable(agent):
            return await agent(input_data)
        else:
            raise ValueError("Agent does not have a recognized interface")
    
    def _evaluate_response(self, actual: str, expected: str, category: str) -> Tuple[bool, float]:
        """Evaluate the quality of an agent response"""
        
        # Use custom evaluation function if available
        if category in self.evaluation_functions:
            return self.evaluation_functions[category](actual, expected)
        
        # Default evaluation strategies
        if category == 'exact_match':
            passed = actual.strip().lower() == expected.strip().lower()
            score = 1.0 if passed else 0.0
            
        elif category == 'contains_keywords':
            expected_keywords = expected.lower().split()
            actual_lower = actual.lower()
            matched_keywords = sum(1 for keyword in expected_keywords if keyword in actual_lower)
            score = matched_keywords / len(expected_keywords) if expected_keywords else 0.0
            passed = score >= 0.8
            
        elif category == 'semantic_similarity':
            # Simplified semantic similarity (would use embeddings in practice)
            actual_words = set(actual.lower().split())
            expected_words = set(expected.lower().split())
            
            if not expected_words:
                score = 0.0
            else:
                intersection = actual_words.intersection(expected_words)
                union = actual_words.union(expected_words)
                score = len(intersection) / len(union) if union else 0.0
            
            passed = score >= 0.6
            
        elif category == 'numerical':
            try:
                actual_num = float(actual.strip())
                expected_num = float(expected.strip())
                diff = abs(actual_num - expected_num)
                tolerance = abs(expected_num) * 0.05  # 5% tolerance
                passed = diff <= tolerance
                score = max(0.0, 1.0 - (diff / max(abs(expected_num), 1.0)))
            except ValueError:
                passed = False
                score = 0.0
                
        elif category == 'code_execution':
            try:
                # Test if generated code executes without errors
                exec(actual)
                passed = True
                score = 1.0
            except Exception:
                passed = False
                score = 0.0
                
        else:
            # Default: non-empty response
            passed = len(actual.strip()) > 0
            score = min(1.0, len(actual.strip()) / 100)  # Normalized by length
        
        return passed, score
    
    def _calculate_metrics(self, results: List[TestResult]) -> Dict[str, Any]:
        """Calculate comprehensive evaluation metrics"""
        if not results:
            return {}
        
        # Basic metrics
        total_tests = len(results)
        passed_tests = sum(1 for r in results if r.passed)
        failed_tests = total_tests - passed_tests
        
        scores = [r.score for r in results]
        execution_times = [r.execution_time for r in results]
        
        # Category-specific metrics
        category_metrics = {}
        for result in results:
            category = result.metadata.get('category', 'unknown')
            if category not in category_metrics:
                category_metrics[category] = {'scores': [], 'passed': 0, 'total': 0}
            
            category_metrics[category]['scores'].append(result.score)
            category_metrics[category]['total'] += 1
            if result.passed:
                category_metrics[category]['passed'] += 1
        
        # Difficulty-specific metrics
        difficulty_metrics = {}
        for result in results:
            difficulty = result.metadata.get('difficulty', 'unknown')
            if difficulty not in difficulty_metrics:
                difficulty_metrics[difficulty] = {'scores': [], 'passed': 0, 'total': 0}
            
            difficulty_metrics[difficulty]['scores'].append(result.score)
            difficulty_metrics[difficulty]['total'] += 1
            if result.passed:
                difficulty_metrics[difficulty]['passed'] += 1
        
        metrics = {
            # Overall metrics
            'total_tests': total_tests,
            'passed_tests': passed_tests,
            'failed_tests': failed_tests,
            'pass_rate': passed_tests / total_tests,
            'fail_rate': failed_tests / total_tests,
            
            # Score metrics
            'average_score': statistics.mean(scores),
            'median_score': statistics.median(scores),
            'min_score': min(scores),
            'max_score': max(scores),
            'score_std': statistics.stdev(scores) if len(scores) > 1 else 0.0,
            
            # Performance metrics
            'average_execution_time': statistics.mean(execution_times),
            'median_execution_time': statistics.median(execution_times),
            'min_execution_time': min(execution_times),
            'max_execution_time': max(execution_times),
        }
        
        # Add percentiles for execution time
        for p in self.config.response_time_percentiles:
            metrics[f'p{int(p)}_execution_time'] = np.percentile(execution_times, p)
        
        # Add category metrics
        for category, cat_data in category_metrics.items():
            if cat_data['scores']:
                metrics[f'{category}_pass_rate'] = cat_data['passed'] / cat_data['total']
                metrics[f'{category}_average_score'] = statistics.mean(cat_data['scores'])
        
        # Add difficulty metrics
        for difficulty, diff_data in difficulty_metrics.items():
            if diff_data['scores']:
                metrics[f'{difficulty}_pass_rate'] = diff_data['passed'] / diff_data['total']
                metrics[f'{difficulty}_average_score'] = statistics.mean(diff_data['scores'])
        
        return metrics
    
    def _get_test_subset(self, subset_name: str) -> List[TestCase]:
        """Get a subset of test cases"""
        if subset_name == 'quick':
            return [tc for tc in self.test_cases if tc.difficulty == 'easy'][:10]
        elif subset_name == 'comprehensive':
            return self.test_cases
        elif subset_name == 'smoke':
            return self.test_cases[:5]  # First 5 tests
        else:
            return [tc for tc in self.test_cases if tc.category == subset_name]
    
    def _store_test_result(self, result: TestResult, agent_id: str, run_id: str):
        """Store test result in database"""
        try:
            self.results_db.execute("""
                INSERT INTO test_results 
                (test_id, agent_id, input_data, expected_output, actual_output, 
                 passed, score, execution_time, error_message, metadata, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                result.test_id, agent_id, result.input_data, result.expected_output,
                result.actual_output, result.passed, result.score, result.execution_time,
                result.error, json.dumps(result.metadata), result.timestamp.timestamp()
            ))
            self.results_db.commit()
        except Exception as e:
            print(f"Failed to store test result: {e}")
    
    def _store_evaluation_run(self, run_id: str, agent_id: str, start_time: float, 
                            end_time: float, results: List[TestResult], metrics: Dict[str, Any]):
        """Store evaluation run summary"""
        try:
            passed_tests = sum(1 for r in results if r.passed)
            average_score = statistics.mean([r.score for r in results]) if results else 0.0
            
            self.results_db.execute("""
                INSERT INTO evaluation_runs 
                (run_id, agent_id, config, start_time, end_time, total_tests, 
                 passed_tests, average_score, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                run_id, agent_id, json.dumps(asdict(self.config)), start_time, end_time,
                len(results), passed_tests, average_score, json.dumps(metrics)
            ))
            self.results_db.commit()
        except Exception as e:
            print(f"Failed to store evaluation run: {e}")
    
    def generate_report(self, evaluation_result: Dict[str, Any]) -> str:
        """Generate a human-readable evaluation report"""
        metrics = evaluation_result['metrics']
        
        report = f"""
Agent Evaluation Report
======================
Run ID: {evaluation_result['run_id']}
Agent ID: {evaluation_result['agent_id']}
Date: {datetime.fromtimestamp(evaluation_result['start_time']).strftime('%Y-%m-%d %H:%M:%S')}

Summary:
--------
Total Tests: {evaluation_result['total_tests']}
Successful: {evaluation_result['successful_tests']} ({metrics.get('pass_rate', 0)*100:.1f}%)
Failed: {evaluation_result['failed_tests']} ({metrics.get('fail_rate', 0)*100:.1f}%)
Errors: {len(evaluation_result['errors'])}

Performance:
-----------
Average Score: {metrics.get('average_score', 0):.3f}
Average Execution Time: {metrics.get('average_execution_time', 0):.2f}s
P95 Execution Time: {metrics.get('p95_execution_time', 0):.2f}s

Category Breakdown:
------------------
"""
        
        # Add category-specific metrics
        categories = set()
        for result in evaluation_result['test_results']:
            category = result.metadata.get('category', 'unknown')
            categories.add(category)
        
        for category in sorted(categories):
            pass_rate_key = f'{category}_pass_rate'
            score_key = f'{category}_average_score'
            if pass_rate_key in metrics:
                report += f"{category}: {metrics[pass_rate_key]*100:.1f}% pass rate, "
                report += f"{metrics[score_key]:.3f} avg score\n"
        
        if evaluation_result['errors']:
            report += f"\nErrors:\n-------\n"
            for error in evaluation_result['errors'][:5]:  # Show first 5 errors
                report += f"Test {error['test_id']}: {error['error']}\n"
        
        return report
    
    def compare_evaluations(self, run_id_1: str, run_id_2: str) -> Dict[str, Any]:
        """Compare two evaluation runs"""
        cursor = self.results_db.execute("""
            SELECT * FROM evaluation_runs WHERE run_id IN (?, ?)
        """, (run_id_1, run_id_2))
        
        runs = cursor.fetchall()
        if len(runs) != 2:
            raise ValueError("Could not find both evaluation runs")
        
        run1, run2 = runs
        metrics1 = json.loads(run1[8])  # metadata column
        metrics2 = json.loads(run2[8])
        
        comparison = {
            'run_1': {
                'run_id': run1[1],
                'agent_id': run1[2],
                'metrics': metrics1
            },
            'run_2': {
                'run_id': run2[1],
                'agent_id': run2[2],
                'metrics': metrics2
            },
            'improvements': {},
            'regressions': {}
        }
        
        # Compare key metrics
        key_metrics = ['pass_rate', 'average_score', 'average_execution_time']
        
        for metric in key_metrics:
            if metric in metrics1 and metric in metrics2:
                val1, val2 = metrics1[metric], metrics2[metric]
                change = val2 - val1
                change_pct = (change / val1 * 100) if val1 != 0 else 0
                
                comparison['improvements' if change > 0 else 'regressions'][metric] = {
                    'before': val1,
                    'after': val2,
                    'change': change,
                    'change_percent': change_pct
                }
        
        return comparison

# A/B testing framework
class ABTester:
    """A/B testing framework for comparing agent versions"""
    
    def __init__(self, config: EvaluationConfig):
        self.config = config
        self.experiments = {}
        self.results = {}
        self.evaluator = AgentEvaluator(config)
    
    def create_experiment(self, experiment_id: str, agent_a, agent_b, 
                         test_cases: List[TestCase], description: str = ""):
        """Create an A/B test experiment"""
        self.experiments[experiment_id] = {
            'agent_a': agent_a,
            'agent_b': agent_b,
            'test_cases': test_cases,
            'description': description,
            'created_at': datetime.now()
        }
    
    async def run_experiment(self, experiment_id: str) -> Dict[str, Any]:
        """Run A/B test experiment"""
        if experiment_id not in self.experiments:
            raise ValueError(f"Experiment {experiment_id} not found")
        
        experiment = self.experiments[experiment_id]
        
        # Add test cases to evaluator
        self.evaluator.test_cases = experiment['test_cases']
        
        # Evaluate both agents
        print(f"Evaluating Agent A...")
        results_a = await self.evaluator.evaluate_agent(
            experiment['agent_a'], f"{experiment_id}_agent_a"
        )
        
        print(f"Evaluating Agent B...")
        results_b = await self.evaluator.evaluate_agent(
            experiment['agent_b'], f"{experiment_id}_agent_b"
        )
        
        # Statistical comparison
        comparison = self._compare_results(results_a, results_b)
        
        experiment_result = {
            'experiment_id': experiment_id,
            'description': experiment['description'],
            'timestamp': datetime.now(),
            'agent_a_results': results_a,
            'agent_b_results': results_b,
            'comparison': comparison,
            'winner': comparison['winner'],
            'confidence': comparison['confidence']
        }
        
        self.results[experiment_id] = experiment_result
        return experiment_result
    
    def _compare_results(self, results_a: Dict, results_b: Dict) -> Dict[str, Any]:
        """Compare results between two agents with statistical analysis"""
        comparison = {
            'winner': 'tie',
            'confidence': 0.0,
            'metrics_comparison': {},
            'statistical_significance': False,
            'effect_size': 0.0
        }
        
        # Extract metrics for comparison
        metrics_a = results_a['metrics']
        metrics_b = results_b['metrics']
        
        # Compare key metrics
        key_metrics = ['pass_rate', 'average_score', 'average_execution_time']
        
        wins_a = 0
        wins_b = 0
        
        for metric in key_metrics:
            if metric in metrics_a and metric in metrics_b:
                val_a = metrics_a[metric]
                val_b = metrics_b[metric]
                
                # For execution time, lower is better
                if metric == 'average_execution_time':
                    better = 'A' if val_a < val_b else 'B' if val_b < val_a else 'tie'
                    improvement = abs(val_a - val_b) / max(val_a, val_b) * 100 if max(val_a, val_b) > 0 else 0
                else:
                    # For other metrics, higher is better
                    better = 'A' if val_a > val_b else 'B' if val_b > val_a else 'tie'
                    improvement = abs(val_a - val_b) / max(val_a, val_b) * 100 if max(val_a, val_b) > 0 else 0
                
                comparison['metrics_comparison'][metric] = {
                    'agent_a': val_a,
                    'agent_b': val_b,
                    'better': better,
                    'improvement_percent': improvement
                }
                
                if better == 'A':
                    wins_a += 1
                elif better == 'B':
                    wins_b += 1
        
        # Determine overall winner
        if wins_a > wins_b:
            comparison['winner'] = 'A'
            comparison['confidence'] = wins_a / (wins_a + wins_b) if (wins_a + wins_b) > 0 else 0.5
        elif wins_b > wins_a:
            comparison['winner'] = 'B'
            comparison['confidence'] = wins_b / (wins_a + wins_b) if (wins_a + wins_b) > 0 else 0.5
        else:
            comparison['winner'] = 'tie'
            comparison['confidence'] = 0.5
        
        # Simple effect size calculation (Cohen's d approximation)
        if 'average_score' in metrics_a and 'average_score' in metrics_b:
            scores_a = [r.score for r in results_a['test_results']]
            scores_b = [r.score for r in results_b['test_results']]
            
            if len(scores_a) > 1 and len(scores_b) > 1:
                mean_diff = statistics.mean(scores_b) - statistics.mean(scores_a)
                pooled_std = ((statistics.stdev(scores_a) ** 2 + statistics.stdev(scores_b) ** 2) / 2) ** 0.5
                
                if pooled_std > 0:
                    comparison['effect_size'] = mean_diff / pooled_std
        
        return comparison

# Load testing framework
class LoadTester:
    """Load testing framework for agent performance under stress"""
    
    def __init__(self, config: EvaluationConfig):
        self.config = config
        self.results = []
    
    async def run_load_test(self, agent, test_config: Dict[str, Any]) -> Dict[str, Any]:
        """Run load test with specified configuration"""
        config = {
            'concurrent_users': test_config.get('concurrent_users', 10),
            'requests_per_user': test_config.get('requests_per_user', 10),
            'ramp_up_time': test_config.get('ramp_up_time', 30),
            'test_duration': test_config.get('test_duration', 300),
            'test_message': test_config.get('test_message', 'Load test message'),
            'think_time': test_config.get('think_time', 1.0)  # Delay between requests
        }
        
        results = {
            'config': config,
            'start_time': datetime.now(),
            'responses': [],
            'errors': [],
            'metrics': {}
        }
        
        print(f"Starting load test with {config['concurrent_users']} concurrent users")
        
        # Create semaphore for controlling concurrency
        semaphore = asyncio.Semaphore(config['concurrent_users'])
        
        async def simulate_user(user_id: int):
            """Simulate a single user's load"""
            user_responses = []
            
            # Ramp-up delay
            ramp_delay = (config['ramp_up_time'] / config['concurrent_users']) * user_id
            await asyncio.sleep(ramp_delay)
            
            for request_num in range(config['requests_per_user']):
                async with semaphore:
                    start_time = time.time()
                    
                    try:
                        if hasattr(agent, 'process_message'):
                            response = await agent.process_message(config['test_message'])
                        else:
                            response = f"Mock response for user {user_id} request {request_num}"
                        
                        response_time = time.time() - start_time
                        
                        user_responses.append({
                            'user_id': user_id,
                            'request_num': request_num,
                            'response_time': response_time,
                            'success': True,
                            'response_length': len(str(response)),
                            'timestamp': time.time()
                        })
                        
                    except Exception as e:
                        response_time = time.time() - start_time
                        results['errors'].append({
                            'user_id': user_id,
                            'request_num': request_num,
                            'error': str(e),
                            'response_time': response_time,
                            'timestamp': time.time()
                        })
                    
                    # Think time between requests
                    if request_num < config['requests_per_user'] - 1:
                        await asyncio.sleep(config['think_time'])
            
            return user_responses
        
        # Run all user simulations
        user_tasks = [simulate_user(i) for i in range(config['concurrent_users'])]
        user_results = await asyncio.gather(*user_tasks, return_exceptions=True)
        
        # Collect all responses
        for user_result in user_results:
            if isinstance(user_result, list):
                results['responses'].extend(user_result)
        
        # Calculate metrics
        results['end_time'] = datetime.now()
        results['metrics'] = self._calculate_load_metrics(results)
        
        self.results.append(results)
        return results
    
    def _calculate_load_metrics(self, results: Dict) -> Dict[str, Any]:
        """Calculate load test metrics"""
        responses = results['responses']
        errors = results['errors']
        
        if not responses and not errors:
            return {'error': 'No responses recorded'}
        
        total_requests = len(responses) + len(errors)
        successful_requests = len(responses)
        
        if responses:
            response_times = [r['response_time'] for r in responses]
            
            # Calculate throughput
            start_timestamp = min(r['timestamp'] for r in responses)
            end_timestamp = max(r['timestamp'] for r in responses)
            duration = end_timestamp - start_timestamp
            
            metrics = {
                'total_requests': total_requests,
                'successful_requests': successful_requests,
                'failed_requests': len(errors),
                'success_rate': successful_requests / total_requests,
                'error_rate': len(errors) / total_requests,
                
                # Response time metrics
                'avg_response_time': statistics.mean(response_times),
                'median_response_time': statistics.median(response_times),
                'min_response_time': min(response_times),
                'max_response_time': max(response_times),
                'p95_response_time': np.percentile(response_times, 95),
                'p99_response_time': np.percentile(response_times, 99),
                
                # Throughput metrics
                'duration_seconds': duration,
                'requests_per_second': successful_requests / duration if duration > 0 else 0,
                'avg_response_size': statistics.mean([r['response_length'] for r in responses])
            }
        else:
            metrics = {
                'total_requests': total_requests,
                'successful_requests': 0,
                'failed_requests': len(errors),
                'success_rate': 0.0,
                'error_rate': 1.0
            }
        
        return metrics

# Example usage and test cases
def create_sample_test_cases() -> List[TestCase]:
    """Create sample test cases for demonstration"""
    test_cases = [
        TestCase(
            id="basic_greeting",
            input_data="Hello, how are you?",
            expected_output="hello greeting response",
            category="contains_keywords",
            difficulty="easy"
        ),
        TestCase(
            id="math_simple",
            input_data="What is 2 + 2?",
            expected_output="4",
            category="exact_match",
            difficulty="easy"
        ),
        TestCase(
            id="math_complex",
            input_data="Calculate the square root of 144",
            expected_output="12",
            category="numerical",
            difficulty="medium"
        ),
        TestCase(
            id="reasoning",
            input_data="If all cats are animals and Fluffy is a cat, is Fluffy an animal?",
            expected_output="yes animal logical",
            category="contains_keywords",
            difficulty="medium"
        ),
        TestCase(
            id="code_generation",
            input_data="Write a Python function to calculate factorial",
            expected_output="def factorial(n):\n    if n <= 1:\n        return 1\n    return n * factorial(n-1)",
            category="code_execution",
            difficulty="hard"
        )
    ]
    
    return test_cases

# Mock agent for testing
class MockAgent:
    """Mock agent for testing purposes"""
    
    def __init__(self, name: str, response_delay: float = 0.1, error_rate: float = 0.0):
        self.name = name
        self.response_delay = response_delay
        self.error_rate = error_rate
        self.request_count = 0
    
    async def process_message(self, message: str) -> str:
        """Process message with simulated delay and potential errors"""
        self.request_count += 1
        
        # Simulate processing time
        await asyncio.sleep(self.response_delay)
        
        # Simulate errors
        if random.random() < self.error_rate:
            raise Exception(f"Simulated error in {self.name}")
        
        # Generate response based on input
        if "hello" in message.lower():
            return "Hello! I'm doing well, thank you for asking."
        elif "2 + 2" in message or "2+2" in message:
            return "4"
        elif "square root of 144" in message.lower():
            return "12"
        elif "fluffy" in message.lower() and "animal" in message.lower():
            return "Yes, Fluffy is an animal because all cats are animals."
        elif "factorial" in message.lower():
            return "def factorial(n):\n    if n <= 1:\n        return 1\n    return n * factorial(n-1)"
        else:
            return f"[{self.name}] I processed your message: {message[:50]}..."

# Example usage
async def evaluation_example():
    """Example of comprehensive agent evaluation"""
    
    # Setup
    config = EvaluationConfig()
    evaluator = AgentEvaluator(config)
    
    # Add test cases
    test_cases = create_sample_test_cases()
    for test_case in test_cases:
        evaluator.add_test_case(test_case)
    
    # Create mock agents
    agent_a = MockAgent("AgentA", response_delay=0.1, error_rate=0.1)
    agent_b = MockAgent("AgentB", response_delay=0.2, error_rate=0.05)
    
    print("=== Single Agent Evaluation ===")
    
    # Evaluate single agent
    results = await evaluator.evaluate_agent(agent_a, "agent_a")
    print(evaluator.generate_report(results))
    
    print("\n=== A/B Testing ===")
    
    # A/B testing
    ab_tester = ABTester(config)
    ab_tester.create_experiment(
        "agent_comparison", 
        agent_a, 
        agent_b, 
        test_cases,
        "Comparing Agent A vs Agent B"
    )
    
    ab_results = await ab_tester.run_experiment("agent_comparison")
    print(f"Winner: Agent {ab_results['winner']}")
    print(f"Confidence: {ab_results['confidence']:.2f}")
    
    print("\n=== Load Testing ===")
    
    # Load testing
    load_tester = LoadTester(config)
    load_config = {
        'concurrent_users': 5,
        'requests_per_user': 10,
        'test_message': 'Hello, this is a load test!'
    }
    
    load_results = await load_tester.run_load_test(agent_a, load_config)
    print(f"Load Test Results:")
    print(f"  Success Rate: {load_results['metrics']['success_rate']*100:.1f}%")
    print(f"  Avg Response Time: {load_results['metrics']['avg_response_time']:.3f}s")
    print(f"  Requests/Second: {load_results['metrics']['requests_per_second']:.2f}")
    
    return {
        'evaluator': evaluator,
        'ab_tester': ab_tester,
        'load_tester': load_tester,
        'results': results,
        'ab_results': ab_results,
        'load_results': load_results
    }

if __name__ == "__main__":
    # Run evaluation example
    asyncio.run(evaluation_example())
