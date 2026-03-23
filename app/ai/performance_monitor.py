"""Performance monitoring and benchmarking for AI processing."""

import logging
import time
import statistics
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from enum import Enum
import json
from pathlib import Path

from app.hardware.fallback import BackendType
from .model_manager import ModelManager, ModelInfo

logger = logging.getLogger(__name__)


class PerformanceLevel(str, Enum):
    """Performance level categories."""
    EXCELLENT = "excellent"
    GOOD = "good"
    ACCEPTABLE = "acceptable"
    POOR = "poor"
    UNACCEPTABLE = "unacceptable"


@dataclass
class PerformanceBudget:
    """Performance budget for different hardware configurations."""
    hardware_config: str
    max_image_processing_time_seconds: float
    max_batch_processing_time_seconds: float
    max_chat_response_time_seconds: float
    max_job_submission_time_seconds: float
    max_websocket_latency_ms: float
    min_images_per_second: float
    max_memory_usage_mb: int
    max_vram_usage_mb: int


@dataclass
class PerformanceMetric:
    """Individual performance measurement."""
    metric_name: str
    value: float
    unit: str
    timestamp: datetime
    hardware_config: str
    model_info: Optional[str] = None
    context: Dict[str, Any] = field(default_factory=dict)


@dataclass
class BenchmarkResult:
    """Result of a performance benchmark."""
    benchmark_name: str
    hardware_config: str
    model_info: str
    start_time: datetime
    end_time: datetime
    duration_seconds: float
    metrics: List[PerformanceMetric]
    success: bool
    error_message: Optional[str] = None
    performance_level: PerformanceLevel = PerformanceLevel.ACCEPTABLE


class PerformanceBudgetManager:
    """Manages performance budgets for different hardware configurations."""
    
    def __init__(self):
        self.budgets: Dict[str, PerformanceBudget] = {}
        self._load_default_budgets()
        
    def _load_default_budgets(self) -> None:
        """Load default performance budgets for common hardware configurations."""
        
        # RTX 4090 - High-end configuration
        self.budgets["rtx_4090"] = PerformanceBudget(
            hardware_config="rtx_4090",
            max_image_processing_time_seconds=0.5,
            max_batch_processing_time_seconds=20.0,  # 20 images
            max_chat_response_time_seconds=1.0,
            max_job_submission_time_seconds=3.0,
            max_websocket_latency_ms=200.0,
            min_images_per_second=2.0,
            max_memory_usage_mb=8192,
            max_vram_usage_mb=16384
        )
        
        # RTX 3080 - High-end configuration
        self.budgets["rtx_3080"] = PerformanceBudget(
            hardware_config="rtx_3080",
            max_image_processing_time_seconds=0.8,
            max_batch_processing_time_seconds=30.0,
            max_chat_response_time_seconds=1.5,
            max_job_submission_time_seconds=4.0,
            max_websocket_latency_ms=300.0,
            min_images_per_second=1.5,
            max_memory_usage_mb=8192,
            max_vram_usage_mb=10240
        )
        
        # RTX 3060 - Mid-range configuration
        self.budgets["rtx_3060"] = PerformanceBudget(
            hardware_config="rtx_3060",
            max_image_processing_time_seconds=1.5,
            max_batch_processing_time_seconds=45.0,
            max_chat_response_time_seconds=2.5,
            max_job_submission_time_seconds=5.0,
            max_websocket_latency_ms=400.0,
            min_images_per_second=1.0,
            max_memory_usage_mb=6144,
            max_vram_usage_mb=8192
        )
        
        # RTX 3050 - Target minimum configuration
        self.budgets["rtx_3050"] = PerformanceBudget(
            hardware_config="rtx_3050",
            max_image_processing_time_seconds=2.0,
            max_batch_processing_time_seconds=60.0,
            max_chat_response_time_seconds=3.0,
            max_job_submission_time_seconds=5.0,
            max_websocket_latency_ms=500.0,
            min_images_per_second=0.8,
            max_memory_usage_mb=6144,
            max_vram_usage_mb=6144
        )
        
        # CPU-only configuration
        self.budgets["cpu_only"] = PerformanceBudget(
            hardware_config="cpu_only",
            max_image_processing_time_seconds=10.0,
            max_batch_processing_time_seconds=300.0,
            max_chat_response_time_seconds=8.0,
            max_job_submission_time_seconds=10.0,
            max_websocket_latency_ms=1000.0,
            min_images_per_second=0.1,
            max_memory_usage_mb=8192,
            max_vram_usage_mb=0
        )
        
    def get_budget(self, hardware_config: str) -> Optional[PerformanceBudget]:
        """Get performance budget for hardware configuration."""
        return self.budgets.get(hardware_config)
        
    def add_custom_budget(self, budget: PerformanceBudget) -> None:
        """Add custom performance budget."""
        self.budgets[budget.hardware_config] = budget
        
    def detect_hardware_config(self, backend_type: BackendType, gpu_name: Optional[str], 
                             vram_mb: int) -> str:
        """Detect hardware configuration string from system info."""
        if backend_type == BackendType.CPU:
            return "cpu_only"
            
        if gpu_name:
            gpu_lower = gpu_name.lower()
            if "4090" in gpu_lower:
                return "rtx_4090"
            elif "3080" in gpu_lower:
                return "rtx_3080"
            elif "3060" in gpu_lower:
                return "rtx_3060"
            elif "3050" in gpu_lower:
                return "rtx_3050"
                
        # Fallback based on VRAM
        if vram_mb >= 16384:
            return "rtx_4090"
        elif vram_mb >= 10240:
            return "rtx_3080"
        elif vram_mb >= 8192:
            return "rtx_3060"
        elif vram_mb >= 6144:
            return "rtx_3050"
        else:
            return "cpu_only"


class PerformanceMonitor:
    """Monitors and tracks AI processing performance."""
    
    def __init__(self, model_manager: ModelManager):
        self.model_manager = model_manager
        self.budget_manager = PerformanceBudgetManager()
        self.logger = logging.getLogger(__name__)
        
        # Performance data storage
        self.metrics: List[PerformanceMetric] = []
        self.benchmark_results: List[BenchmarkResult] = []
        
        # Current session tracking
        self.session_start = datetime.utcnow()
        self.current_hardware_config = "unknown"
        
        # Performance thresholds for alerts
        self.alert_thresholds = {
            "image_processing_time": 5.0,  # seconds
            "memory_usage_percent": 90.0,  # percent
            "error_rate_percent": 10.0,    # percent
        }
        
    def set_hardware_config(self, hardware_config: str) -> None:
        """Set current hardware configuration."""
        self.current_hardware_config = hardware_config
        self.logger.info(f"Performance monitoring set for hardware: {hardware_config}")
        
    def record_metric(self, metric_name: str, value: float, unit: str, 
                     context: Optional[Dict[str, Any]] = None) -> None:
        """Record a performance metric."""
        try:
            model_info = None
            if self.model_manager.is_model_loaded():
                current_model = self.model_manager.get_current_model_info()
                if current_model:
                    model_info = f"{current_model.name}_{current_model.quantization}"
                    
            metric = PerformanceMetric(
                metric_name=metric_name,
                value=value,
                unit=unit,
                timestamp=datetime.utcnow(),
                hardware_config=self.current_hardware_config,
                model_info=model_info,
                context=context or {}
            )
            
            self.metrics.append(metric)
            
            # Check for performance alerts
            self._check_performance_alerts(metric)
            
        except Exception as e:
            self.logger.warning(f"Failed to record metric {metric_name}: {e}")
            
    def _check_performance_alerts(self, metric: PerformanceMetric) -> None:
        """Check if metric triggers performance alerts."""
        try:
            budget = self.budget_manager.get_budget(self.current_hardware_config)
            if not budget:
                return
                
            alert_triggered = False
            alert_message = ""
            
            # Check specific metric thresholds
            if metric.metric_name == "image_processing_time_seconds":
                if metric.value > budget.max_image_processing_time_seconds * 1.5:
                    alert_triggered = True
                    alert_message = f"Image processing time {metric.value:.2f}s exceeds budget {budget.max_image_processing_time_seconds:.2f}s"
                    
            elif metric.metric_name == "chat_response_time_seconds":
                if metric.value > budget.max_chat_response_time_seconds * 1.5:
                    alert_triggered = True
                    alert_message = f"Chat response time {metric.value:.2f}s exceeds budget {budget.max_chat_response_time_seconds:.2f}s"
                    
            elif metric.metric_name == "memory_usage_mb":
                if metric.value > budget.max_memory_usage_mb:
                    alert_triggered = True
                    alert_message = f"Memory usage {metric.value:.0f}MB exceeds budget {budget.max_memory_usage_mb}MB"
                    
            elif metric.metric_name == "vram_usage_mb":
                if metric.value > budget.max_vram_usage_mb:
                    alert_triggered = True
                    alert_message = f"VRAM usage {metric.value:.0f}MB exceeds budget {budget.max_vram_usage_mb}MB"
                    
            if alert_triggered:
                self.logger.warning(f"Performance alert: {alert_message}")
                
        except Exception as e:
            self.logger.warning(f"Failed to check performance alerts: {e}")
            
    def start_benchmark(self, benchmark_name: str) -> str:
        """Start a performance benchmark and return benchmark ID."""
        benchmark_id = f"{benchmark_name}_{int(time.time())}"
        
        model_info = "no_model"
        if self.model_manager.is_model_loaded():
            current_model = self.model_manager.get_current_model_info()
            if current_model:
                model_info = f"{current_model.name}_{current_model.quantization}"
                
        benchmark = BenchmarkResult(
            benchmark_name=benchmark_name,
            hardware_config=self.current_hardware_config,
            model_info=model_info,
            start_time=datetime.utcnow(),
            end_time=datetime.utcnow(),  # Will be updated on completion
            duration_seconds=0.0,
            metrics=[],
            success=False
        )
        
        # Store with benchmark_id as key for retrieval
        setattr(self, f"_benchmark_{benchmark_id}", benchmark)
        
        self.logger.info(f"Started benchmark: {benchmark_name} (ID: {benchmark_id})")
        return benchmark_id
        
    def end_benchmark(self, benchmark_id: str, success: bool = True, 
                     error_message: Optional[str] = None) -> Optional[BenchmarkResult]:
        """End a benchmark and calculate results."""
        try:
            benchmark = getattr(self, f"_benchmark_{benchmark_id}", None)
            if not benchmark:
                self.logger.warning(f"Benchmark {benchmark_id} not found")
                return None
                
            benchmark.end_time = datetime.utcnow()
            benchmark.duration_seconds = (benchmark.end_time - benchmark.start_time).total_seconds()
            benchmark.success = success
            benchmark.error_message = error_message
            
            # Evaluate performance level
            benchmark.performance_level = self._evaluate_performance_level(benchmark)
            
            # Store completed benchmark
            self.benchmark_results.append(benchmark)
            
            # Clean up temporary benchmark storage
            delattr(self, f"_benchmark_{benchmark_id}")
            
            self.logger.info(f"Completed benchmark: {benchmark.benchmark_name} "
                           f"({benchmark.duration_seconds:.2f}s, {benchmark.performance_level.value})")
            
            return benchmark
            
        except Exception as e:
            self.logger.error(f"Failed to end benchmark {benchmark_id}: {e}")
            return None
            
    def _evaluate_performance_level(self, benchmark: BenchmarkResult) -> PerformanceLevel:
        """Evaluate performance level based on benchmark results."""
        try:
            budget = self.budget_manager.get_budget(benchmark.hardware_config)
            if not budget:
                return PerformanceLevel.ACCEPTABLE
                
            # Check different benchmark types
            if "image_processing" in benchmark.benchmark_name:
                if benchmark.duration_seconds <= budget.max_image_processing_time_seconds * 0.5:
                    return PerformanceLevel.EXCELLENT
                elif benchmark.duration_seconds <= budget.max_image_processing_time_seconds:
                    return PerformanceLevel.GOOD
                elif benchmark.duration_seconds <= budget.max_image_processing_time_seconds * 1.5:
                    return PerformanceLevel.ACCEPTABLE
                elif benchmark.duration_seconds <= budget.max_image_processing_time_seconds * 2.0:
                    return PerformanceLevel.POOR
                else:
                    return PerformanceLevel.UNACCEPTABLE
                    
            elif "batch_processing" in benchmark.benchmark_name:
                if benchmark.duration_seconds <= budget.max_batch_processing_time_seconds * 0.7:
                    return PerformanceLevel.EXCELLENT
                elif benchmark.duration_seconds <= budget.max_batch_processing_time_seconds:
                    return PerformanceLevel.GOOD
                elif benchmark.duration_seconds <= budget.max_batch_processing_time_seconds * 1.3:
                    return PerformanceLevel.ACCEPTABLE
                elif benchmark.duration_seconds <= budget.max_batch_processing_time_seconds * 1.8:
                    return PerformanceLevel.POOR
                else:
                    return PerformanceLevel.UNACCEPTABLE
                    
            elif "chat_response" in benchmark.benchmark_name:
                if benchmark.duration_seconds <= budget.max_chat_response_time_seconds * 0.5:
                    return PerformanceLevel.EXCELLENT
                elif benchmark.duration_seconds <= budget.max_chat_response_time_seconds:
                    return PerformanceLevel.GOOD
                elif benchmark.duration_seconds <= budget.max_chat_response_time_seconds * 1.5:
                    return PerformanceLevel.ACCEPTABLE
                elif benchmark.duration_seconds <= budget.max_chat_response_time_seconds * 2.0:
                    return PerformanceLevel.POOR
                else:
                    return PerformanceLevel.UNACCEPTABLE
                    
            return PerformanceLevel.ACCEPTABLE
            
        except Exception as e:
            self.logger.warning(f"Failed to evaluate performance level: {e}")
            return PerformanceLevel.ACCEPTABLE
            
    def get_performance_report(self, hours: int = 24) -> Dict[str, Any]:
        """Generate comprehensive performance report."""
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=hours)
            
            # Filter recent metrics and benchmarks
            recent_metrics = [m for m in self.metrics if m.timestamp >= cutoff_time]
            recent_benchmarks = [b for b in self.benchmark_results if b.start_time >= cutoff_time]
            
            # Calculate statistics
            report = {
                "report_period_hours": hours,
                "hardware_config": self.current_hardware_config,
                "session_uptime_hours": (datetime.utcnow() - self.session_start).total_seconds() / 3600,
                "total_metrics": len(recent_metrics),
                "total_benchmarks": len(recent_benchmarks),
                "performance_summary": self._calculate_performance_summary(recent_metrics, recent_benchmarks),
                "benchmark_results": self._summarize_benchmarks(recent_benchmarks),
                "performance_trends": self._calculate_performance_trends(recent_metrics),
                "alerts_and_issues": self._identify_performance_issues(recent_metrics, recent_benchmarks),
                "recommendations": self._generate_performance_recommendations(recent_benchmarks)
            }
            
            return report
            
        except Exception as e:
            self.logger.error(f"Failed to generate performance report: {e}")
            return {"error": str(e)}
            
    def _calculate_performance_summary(self, metrics: List[PerformanceMetric], 
                                     benchmarks: List[BenchmarkResult]) -> Dict[str, Any]:
        """Calculate overall performance summary."""
        try:
            summary = {
                "overall_performance_level": PerformanceLevel.ACCEPTABLE.value,
                "successful_benchmarks": len([b for b in benchmarks if b.success]),
                "failed_benchmarks": len([b for b in benchmarks if not b.success]),
                "average_processing_times": {},
                "memory_usage": {},
                "throughput": {}
            }
            
            # Calculate average processing times by type
            processing_times = {}
            for metric in metrics:
                if "time_seconds" in metric.metric_name:
                    if metric.metric_name not in processing_times:
                        processing_times[metric.metric_name] = []
                    processing_times[metric.metric_name].append(metric.value)
                    
            for metric_name, values in processing_times.items():
                if values:
                    summary["average_processing_times"][metric_name] = {
                        "average": statistics.mean(values),
                        "median": statistics.median(values),
                        "min": min(values),
                        "max": max(values),
                        "count": len(values)
                    }
                    
            # Calculate memory usage statistics
            memory_metrics = [m for m in metrics if "memory" in m.metric_name or "vram" in m.metric_name]
            for metric in memory_metrics:
                if metric.metric_name not in summary["memory_usage"]:
                    summary["memory_usage"][metric.metric_name] = []
                summary["memory_usage"][metric.metric_name].append(metric.value)
                
            # Calculate throughput (images per second)
            throughput_metrics = [m for m in metrics if "images_per_second" in m.metric_name]
            if throughput_metrics:
                throughput_values = [m.value for m in throughput_metrics]
                summary["throughput"] = {
                    "average_images_per_second": statistics.mean(throughput_values),
                    "peak_images_per_second": max(throughput_values),
                    "samples": len(throughput_values)
                }
                
            # Determine overall performance level
            performance_levels = [b.performance_level for b in benchmarks if b.success]
            if performance_levels:
                level_counts = {}
                for level in performance_levels:
                    level_counts[level] = level_counts.get(level, 0) + 1
                    
                # Use most common performance level
                most_common_level = max(level_counts.items(), key=lambda x: x[1])[0]
                summary["overall_performance_level"] = most_common_level.value
                
            return summary
            
        except Exception as e:
            self.logger.warning(f"Failed to calculate performance summary: {e}")
            return {}
            
    def _summarize_benchmarks(self, benchmarks: List[BenchmarkResult]) -> Dict[str, Any]:
        """Summarize benchmark results by type."""
        try:
            benchmark_summary = {}
            
            # Group benchmarks by name
            by_name = {}
            for benchmark in benchmarks:
                if benchmark.benchmark_name not in by_name:
                    by_name[benchmark.benchmark_name] = []
                by_name[benchmark.benchmark_name].append(benchmark)
                
            # Summarize each benchmark type
            for name, benchmark_list in by_name.items():
                successful = [b for b in benchmark_list if b.success]
                failed = [b for b in benchmark_list if not b.success]
                
                if successful:
                    durations = [b.duration_seconds for b in successful]
                    performance_levels = [b.performance_level.value for b in successful]
                    
                    benchmark_summary[name] = {
                        "total_runs": len(benchmark_list),
                        "successful_runs": len(successful),
                        "failed_runs": len(failed),
                        "average_duration_seconds": statistics.mean(durations),
                        "median_duration_seconds": statistics.median(durations),
                        "min_duration_seconds": min(durations),
                        "max_duration_seconds": max(durations),
                        "performance_levels": performance_levels,
                        "success_rate_percent": (len(successful) / len(benchmark_list)) * 100
                    }
                else:
                    benchmark_summary[name] = {
                        "total_runs": len(benchmark_list),
                        "successful_runs": 0,
                        "failed_runs": len(failed),
                        "success_rate_percent": 0.0,
                        "error_messages": [b.error_message for b in failed if b.error_message]
                    }
                    
            return benchmark_summary
            
        except Exception as e:
            self.logger.warning(f"Failed to summarize benchmarks: {e}")
            return {}
            
    def _calculate_performance_trends(self, metrics: List[PerformanceMetric]) -> Dict[str, Any]:
        """Calculate performance trends over time."""
        try:
            trends = {}
            
            # Group metrics by name and calculate trends
            by_name = {}
            for metric in metrics:
                if metric.metric_name not in by_name:
                    by_name[metric.metric_name] = []
                by_name[metric.metric_name].append(metric)
                
            for metric_name, metric_list in by_name.items():
                if len(metric_list) < 2:
                    continue
                    
                # Sort by timestamp
                metric_list.sort(key=lambda x: x.timestamp)
                
                # Calculate trend (simple linear regression slope)
                values = [m.value for m in metric_list]
                times = [(m.timestamp - metric_list[0].timestamp).total_seconds() for m in metric_list]
                
                if len(values) >= 2:
                    # Simple trend calculation
                    recent_avg = statistics.mean(values[-5:]) if len(values) >= 5 else statistics.mean(values)
                    early_avg = statistics.mean(values[:5]) if len(values) >= 5 else statistics.mean(values)
                    
                    trend_direction = "stable"
                    if recent_avg > early_avg * 1.1:
                        trend_direction = "increasing"
                    elif recent_avg < early_avg * 0.9:
                        trend_direction = "decreasing"
                        
                    trends[metric_name] = {
                        "trend_direction": trend_direction,
                        "recent_average": recent_avg,
                        "early_average": early_avg,
                        "change_percent": ((recent_avg - early_avg) / early_avg * 100) if early_avg > 0 else 0,
                        "sample_count": len(values)
                    }
                    
            return trends
            
        except Exception as e:
            self.logger.warning(f"Failed to calculate performance trends: {e}")
            return {}
            
    def _identify_performance_issues(self, metrics: List[PerformanceMetric], 
                                   benchmarks: List[BenchmarkResult]) -> List[Dict[str, Any]]:
        """Identify performance issues and alerts."""
        try:
            issues = []
            
            # Check for failed benchmarks
            failed_benchmarks = [b for b in benchmarks if not b.success]
            if failed_benchmarks:
                issues.append({
                    "type": "failed_benchmarks",
                    "severity": "high",
                    "count": len(failed_benchmarks),
                    "description": f"{len(failed_benchmarks)} benchmarks failed",
                    "details": [b.error_message for b in failed_benchmarks if b.error_message]
                })
                
            # Check for poor performance levels
            poor_benchmarks = [b for b in benchmarks if b.performance_level in [PerformanceLevel.POOR, PerformanceLevel.UNACCEPTABLE]]
            if poor_benchmarks:
                issues.append({
                    "type": "poor_performance",
                    "severity": "medium",
                    "count": len(poor_benchmarks),
                    "description": f"{len(poor_benchmarks)} benchmarks showed poor performance",
                    "details": [f"{b.benchmark_name}: {b.performance_level.value}" for b in poor_benchmarks]
                })
                
            # Check for high memory usage
            memory_metrics = [m for m in metrics if "memory" in m.metric_name and m.value > 6144]  # > 6GB
            if memory_metrics:
                issues.append({
                    "type": "high_memory_usage",
                    "severity": "medium",
                    "count": len(memory_metrics),
                    "description": f"High memory usage detected in {len(memory_metrics)} measurements",
                    "details": [f"{m.metric_name}: {m.value:.0f}MB" for m in memory_metrics[-5:]]
                })
                
            return issues
            
        except Exception as e:
            self.logger.warning(f"Failed to identify performance issues: {e}")
            return []
            
    def _generate_performance_recommendations(self, benchmarks: List[BenchmarkResult]) -> List[str]:
        """Generate performance improvement recommendations."""
        try:
            recommendations = []
            
            # Analyze benchmark results for recommendations
            poor_benchmarks = [b for b in benchmarks if b.performance_level in [PerformanceLevel.POOR, PerformanceLevel.UNACCEPTABLE]]
            
            if poor_benchmarks:
                # Check if it's a model quantization issue
                model_info_counts = {}
                for benchmark in poor_benchmarks:
                    model_info_counts[benchmark.model_info] = model_info_counts.get(benchmark.model_info, 0) + 1
                    
                if any("Q8" in model for model in model_info_counts.keys()):
                    recommendations.append("Consider using Q4_K_M quantization instead of Q8_0 for better performance")
                    
                # Check if it's a hardware issue
                if self.current_hardware_config in ["rtx_3050", "cpu_only"]:
                    recommendations.append("Consider upgrading GPU for better AI processing performance")
                    
                # Check for memory issues
                memory_metrics = [m for m in self.metrics if "memory" in m.metric_name]
                if memory_metrics and max(m.value for m in memory_metrics) > 6144:
                    recommendations.append("High memory usage detected - consider reducing batch sizes or using smaller models")
                    
            # General recommendations
            successful_benchmarks = [b for b in benchmarks if b.success and b.performance_level in [PerformanceLevel.EXCELLENT, PerformanceLevel.GOOD]]
            if len(successful_benchmarks) / len(benchmarks) > 0.8:
                recommendations.append("Performance is generally good - current configuration is well-optimized")
            elif not recommendations:
                recommendations.append("Monitor performance trends and consider model optimization if issues persist")
                
            return recommendations
            
        except Exception as e:
            self.logger.warning(f"Failed to generate recommendations: {e}")
            return ["Unable to generate recommendations due to analysis error"]
            
    def export_performance_data(self, filepath: str) -> bool:
        """Export performance data to JSON file."""
        try:
            data = {
                "export_timestamp": datetime.utcnow().isoformat(),
                "hardware_config": self.current_hardware_config,
                "session_start": self.session_start.isoformat(),
                "metrics": [
                    {
                        "metric_name": m.metric_name,
                        "value": m.value,
                        "unit": m.unit,
                        "timestamp": m.timestamp.isoformat(),
                        "hardware_config": m.hardware_config,
                        "model_info": m.model_info,
                        "context": m.context
                    }
                    for m in self.metrics
                ],
                "benchmarks": [
                    {
                        "benchmark_name": b.benchmark_name,
                        "hardware_config": b.hardware_config,
                        "model_info": b.model_info,
                        "start_time": b.start_time.isoformat(),
                        "end_time": b.end_time.isoformat(),
                        "duration_seconds": b.duration_seconds,
                        "success": b.success,
                        "error_message": b.error_message,
                        "performance_level": b.performance_level.value
                    }
                    for b in self.benchmark_results
                ]
            }
            
            with open(filepath, 'w') as f:
                json.dump(data, f, indent=2)
                
            self.logger.info(f"Performance data exported to {filepath}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to export performance data: {e}")
            return False
            
    def cleanup_old_data(self, days_old: int = 7) -> int:
        """Clean up old performance data."""
        try:
            cutoff_time = datetime.utcnow() - timedelta(days=days_old)
            
            # Remove old metrics
            old_metrics = [m for m in self.metrics if m.timestamp < cutoff_time]
            self.metrics = [m for m in self.metrics if m.timestamp >= cutoff_time]
            
            # Remove old benchmarks
            old_benchmarks = [b for b in self.benchmark_results if b.start_time < cutoff_time]
            self.benchmark_results = [b for b in self.benchmark_results if b.start_time >= cutoff_time]
            
            total_removed = len(old_metrics) + len(old_benchmarks)
            
            if total_removed > 0:
                self.logger.info(f"Cleaned up {total_removed} old performance records")
                
            return total_removed
            
        except Exception as e:
            self.logger.error(f"Failed to cleanup old performance data: {e}")
            return 0