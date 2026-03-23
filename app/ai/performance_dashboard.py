"""Performance dashboard and reporting system."""

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import asdict

from .performance_monitor import PerformanceMonitor, PerformanceLevel
from .benchmark_suite import BenchmarkSuite
from .model_manager import ModelManager

logger = logging.getLogger(__name__)


class PerformanceDashboard:
    """Dashboard for monitoring and reporting AI processing performance."""
    
    def __init__(self, model_manager: ModelManager, performance_monitor: PerformanceMonitor):
        self.model_manager = model_manager
        self.performance_monitor = performance_monitor
        self.benchmark_suite = BenchmarkSuite(model_manager, performance_monitor)
        self.logger = logging.getLogger(__name__)
        
    def get_dashboard_data(self) -> Dict[str, Any]:
        """Get comprehensive dashboard data."""
        try:
            return {
                "timestamp": datetime.utcnow().isoformat(),
                "system_status": self._get_system_status(),
                "performance_overview": self._get_performance_overview(),
                "recent_metrics": self._get_recent_metrics(),
                "benchmark_history": self._get_benchmark_history(),
                "performance_trends": self._get_performance_trends(),
                "alerts_and_issues": self._get_alerts_and_issues(),
                "recommendations": self._get_recommendations()
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get dashboard data: {e}")
            return {"error": str(e)}
            
    def _get_system_status(self) -> Dict[str, Any]:
        """Get current system status."""
        try:
            model_loaded = self.model_manager.is_model_loaded()
            model_status = self.model_manager.get_model_status().value
            
            status = {
                "model_loaded": model_loaded,
                "model_status": model_status,
                "hardware_config": self.performance_monitor.current_hardware_config,
                "uptime_hours": (
                    datetime.utcnow() - self.performance_monitor.session_start
                ).total_seconds() / 3600
            }
            
            if model_loaded:
                model_info = self.model_manager.get_current_model_info()
                if model_info:
                    status["model_info"] = {
                        "name": model_info.name,
                        "type": model_info.model_type.value,
                        "quantization": model_info.quantization,
                        "vision_enabled": model_info.vision_enabled
                    }
                    
                # Get memory usage
                memory_usage = self.model_manager.get_memory_usage()
                status["memory_usage"] = memory_usage
                
            return status
            
        except Exception as e:
            self.logger.error(f"Failed to get system status: {e}")
            return {"error": str(e)}
            
    def _get_performance_overview(self) -> Dict[str, Any]:
        """Get performance overview statistics."""
        try:
            # Get recent performance data (last 24 hours)
            cutoff_time = datetime.utcnow() - timedelta(hours=24)
            
            recent_metrics = [m for m in self.performance_monitor.metrics if m.timestamp >= cutoff_time]
            recent_benchmarks = [b for b in self.performance_monitor.benchmark_results if b.start_time >= cutoff_time]
            
            overview = {
                "total_metrics_24h": len(recent_metrics),
                "total_benchmarks_24h": len(recent_benchmarks),
                "successful_benchmarks_24h": len([b for b in recent_benchmarks if b.success]),
                "failed_benchmarks_24h": len([b for b in recent_benchmarks if not b.success]),
                "performance_levels": {},
                "average_processing_times": {}
            }
            
            # Calculate performance level distribution
            for benchmark in recent_benchmarks:
                if benchmark.success:
                    level = benchmark.performance_level.value
                    overview["performance_levels"][level] = overview["performance_levels"].get(level, 0) + 1
                    
            # Calculate average processing times
            processing_time_metrics = [m for m in recent_metrics if "time_seconds" in m.metric_name]
            
            time_groups = {}
            for metric in processing_time_metrics:
                metric_type = metric.metric_name
                if metric_type not in time_groups:
                    time_groups[metric_type] = []
                time_groups[metric_type].append(metric.value)
                
            for metric_type, values in time_groups.items():
                if values:
                    overview["average_processing_times"][metric_type] = {
                        "average_seconds": sum(values) / len(values),
                        "min_seconds": min(values),
                        "max_seconds": max(values),
                        "sample_count": len(values)
                    }
                    
            return overview
            
        except Exception as e:
            self.logger.error(f"Failed to get performance overview: {e}")
            return {"error": str(e)}
            
    def _get_recent_metrics(self, hours: int = 1) -> List[Dict[str, Any]]:
        """Get recent performance metrics."""
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=hours)
            recent_metrics = [m for m in self.performance_monitor.metrics if m.timestamp >= cutoff_time]
            
            # Convert to serializable format
            metrics_data = []
            for metric in recent_metrics[-50:]:  # Last 50 metrics
                metrics_data.append({
                    "metric_name": metric.metric_name,
                    "value": metric.value,
                    "unit": metric.unit,
                    "timestamp": metric.timestamp.isoformat(),
                    "hardware_config": metric.hardware_config,
                    "model_info": metric.model_info,
                    "context": metric.context
                })
                
            return metrics_data
            
        except Exception as e:
            self.logger.error(f"Failed to get recent metrics: {e}")
            return []
            
    def _get_benchmark_history(self, days: int = 7) -> List[Dict[str, Any]]:
        """Get benchmark history."""
        try:
            cutoff_time = datetime.utcnow() - timedelta(days=days)
            recent_benchmarks = [b for b in self.performance_monitor.benchmark_results if b.start_time >= cutoff_time]
            
            # Convert to serializable format
            benchmark_data = []
            for benchmark in recent_benchmarks:
                benchmark_data.append({
                    "benchmark_name": benchmark.benchmark_name,
                    "hardware_config": benchmark.hardware_config,
                    "model_info": benchmark.model_info,
                    "start_time": benchmark.start_time.isoformat(),
                    "duration_seconds": benchmark.duration_seconds,
                    "success": benchmark.success,
                    "performance_level": benchmark.performance_level.value,
                    "error_message": benchmark.error_message
                })
                
            return benchmark_data
            
        except Exception as e:
            self.logger.error(f"Failed to get benchmark history: {e}")
            return []
            
    def _get_performance_trends(self) -> Dict[str, Any]:
        """Get performance trends analysis."""
        try:
            # Get data from last 7 days
            cutoff_time = datetime.utcnow() - timedelta(days=7)
            recent_metrics = [m for m in self.performance_monitor.metrics if m.timestamp >= cutoff_time]
            
            trends = {}
            
            # Group metrics by type
            metric_groups = {}
            for metric in recent_metrics:
                if metric.metric_name not in metric_groups:
                    metric_groups[metric.metric_name] = []
                metric_groups[metric.metric_name].append(metric)
                
            # Calculate trends for each metric type
            for metric_name, metrics in metric_groups.items():
                if len(metrics) < 3:  # Need at least 3 data points
                    continue
                    
                # Sort by timestamp
                metrics.sort(key=lambda x: x.timestamp)
                
                # Calculate trend
                values = [m.value for m in metrics]
                
                # Simple trend analysis
                first_half = values[:len(values)//2]
                second_half = values[len(values)//2:]
                
                if first_half and second_half:
                    first_avg = sum(first_half) / len(first_half)
                    second_avg = sum(second_half) / len(second_half)
                    
                    change_percent = ((second_avg - first_avg) / first_avg * 100) if first_avg > 0 else 0
                    
                    trend_direction = "stable"
                    if change_percent > 10:
                        trend_direction = "increasing"
                    elif change_percent < -10:
                        trend_direction = "decreasing"
                        
                    trends[metric_name] = {
                        "trend_direction": trend_direction,
                        "change_percent": change_percent,
                        "first_period_average": first_avg,
                        "second_period_average": second_avg,
                        "data_points": len(values)
                    }
                    
            return trends
            
        except Exception as e:
            self.logger.error(f"Failed to get performance trends: {e}")
            return {}
            
    def _get_alerts_and_issues(self) -> List[Dict[str, Any]]:
        """Get current alerts and performance issues."""
        try:
            alerts = []
            
            # Check recent benchmark failures
            recent_time = datetime.utcnow() - timedelta(hours=1)
            recent_benchmarks = [b for b in self.performance_monitor.benchmark_results if b.start_time >= recent_time]
            
            failed_benchmarks = [b for b in recent_benchmarks if not b.success]
            if failed_benchmarks:
                alerts.append({
                    "type": "benchmark_failures",
                    "severity": "high",
                    "message": f"{len(failed_benchmarks)} benchmark(s) failed in the last hour",
                    "count": len(failed_benchmarks),
                    "details": [b.error_message for b in failed_benchmarks if b.error_message]
                })
                
            # Check for poor performance
            poor_benchmarks = [b for b in recent_benchmarks if b.performance_level in [PerformanceLevel.POOR, PerformanceLevel.UNACCEPTABLE]]
            if poor_benchmarks:
                alerts.append({
                    "type": "poor_performance",
                    "severity": "medium",
                    "message": f"{len(poor_benchmarks)} benchmark(s) showed poor performance",
                    "count": len(poor_benchmarks),
                    "details": [f"{b.benchmark_name}: {b.performance_level.value}" for b in poor_benchmarks]
                })
                
            # Check memory usage
            recent_metrics = [m for m in self.performance_monitor.metrics if m.timestamp >= recent_time]
            high_memory_metrics = [m for m in recent_metrics if "memory" in m.metric_name and m.value > 6144]  # > 6GB
            
            if high_memory_metrics:
                alerts.append({
                    "type": "high_memory_usage",
                    "severity": "medium",
                    "message": f"High memory usage detected ({len(high_memory_metrics)} instances)",
                    "count": len(high_memory_metrics),
                    "details": [f"{m.metric_name}: {m.value:.0f}MB" for m in high_memory_metrics[-3:]]
                })
                
            # Check model status
            if not self.model_manager.is_model_loaded():
                alerts.append({
                    "type": "model_not_loaded",
                    "severity": "high",
                    "message": "No AI model is currently loaded",
                    "count": 1,
                    "details": ["AI processing will not work without a loaded model"]
                })
                
            return alerts
            
        except Exception as e:
            self.logger.error(f"Failed to get alerts and issues: {e}")
            return []
            
    def _get_recommendations(self) -> List[Dict[str, Any]]:
        """Get performance improvement recommendations."""
        try:
            recommendations = []
            
            # Analyze recent performance
            recent_time = datetime.utcnow() - timedelta(hours=24)
            recent_benchmarks = [b for b in self.performance_monitor.benchmark_results if b.start_time >= recent_time]
            
            if not recent_benchmarks:
                recommendations.append({
                    "type": "monitoring",
                    "priority": "low",
                    "title": "Run Performance Benchmarks",
                    "description": "No recent benchmark data available. Run benchmarks to assess system performance.",
                    "action": "run_benchmarks"
                })
                return recommendations
                
            # Check for consistent poor performance
            poor_benchmarks = [b for b in recent_benchmarks if b.performance_level in [PerformanceLevel.POOR, PerformanceLevel.UNACCEPTABLE]]
            if len(poor_benchmarks) > len(recent_benchmarks) * 0.5:
                recommendations.append({
                    "type": "hardware",
                    "priority": "high",
                    "title": "Consider Hardware Upgrade",
                    "description": "More than 50% of recent benchmarks showed poor performance. Consider upgrading GPU or using smaller model quantization.",
                    "action": "hardware_upgrade"
                })
                
            # Check for memory issues
            recent_metrics = [m for m in self.performance_monitor.metrics if m.timestamp >= recent_time]
            high_memory_metrics = [m for m in recent_metrics if "memory" in m.metric_name and m.value > 6144]
            
            if len(high_memory_metrics) > 10:
                recommendations.append({
                    "type": "memory",
                    "priority": "medium",
                    "title": "Optimize Memory Usage",
                    "description": "High memory usage detected frequently. Consider using Q4_K_M quantization or reducing batch sizes.",
                    "action": "memory_optimization"
                })
                
            # Check for model optimization opportunities
            if self.model_manager.is_model_loaded():
                model_info = self.model_manager.get_current_model_info()
                if model_info and "Q8" in model_info.quantization:
                    slow_benchmarks = [b for b in recent_benchmarks if b.duration_seconds > 5.0]
                    if slow_benchmarks:
                        recommendations.append({
                            "type": "model",
                            "priority": "medium",
                            "title": "Consider Model Quantization",
                            "description": "Using Q8_0 quantization with slow performance. Try Q4_K_M for better speed.",
                            "action": "model_quantization"
                        })
                        
            # Check for successful performance
            excellent_benchmarks = [b for b in recent_benchmarks if b.performance_level == PerformanceLevel.EXCELLENT]
            if len(excellent_benchmarks) > len(recent_benchmarks) * 0.8:
                recommendations.append({
                    "type": "optimization",
                    "priority": "low",
                    "title": "Performance is Excellent",
                    "description": "System is performing very well. Current configuration is optimal.",
                    "action": "maintain_current"
                })
                
            # Default recommendation if no specific issues
            if not recommendations:
                recommendations.append({
                    "type": "monitoring",
                    "priority": "low",
                    "title": "Continue Monitoring",
                    "description": "Performance appears stable. Continue regular monitoring and benchmarking.",
                    "action": "continue_monitoring"
                })
                
            return recommendations
            
        except Exception as e:
            self.logger.error(f"Failed to get recommendations: {e}")
            return []
            
    def run_performance_benchmark(self) -> Dict[str, Any]:
        """Run a full performance benchmark suite."""
        try:
            self.logger.info("Starting performance benchmark from dashboard")
            return self.benchmark_suite.run_full_benchmark_suite()
            
        except Exception as e:
            self.logger.error(f"Failed to run performance benchmark: {e}")
            return {"error": str(e), "success": False}
            
    def run_quick_check(self) -> Dict[str, Any]:
        """Run a quick performance check."""
        try:
            self.logger.info("Running quick performance check from dashboard")
            return self.benchmark_suite.run_quick_performance_check()
            
        except Exception as e:
            self.logger.error(f"Failed to run quick check: {e}")
            return {"error": str(e), "success": False}
            
    def get_performance_report(self, hours: int = 24) -> Dict[str, Any]:
        """Get detailed performance report."""
        try:
            return self.performance_monitor.get_performance_report(hours)
            
        except Exception as e:
            self.logger.error(f"Failed to get performance report: {e}")
            return {"error": str(e)}
            
    def export_performance_data(self, filepath: str) -> bool:
        """Export performance data to file."""
        try:
            return self.performance_monitor.export_performance_data(filepath)
            
        except Exception as e:
            self.logger.error(f"Failed to export performance data: {e}")
            return False
            
    def cleanup_old_data(self, days_old: int = 7) -> int:
        """Clean up old performance data."""
        try:
            return self.performance_monitor.cleanup_old_data(days_old)
            
        except Exception as e:
            self.logger.error(f"Failed to cleanup old data: {e}")
            return 0
            
    def get_hardware_recommendations(self) -> Dict[str, Any]:
        """Get hardware-specific recommendations."""
        try:
            current_config = self.performance_monitor.current_hardware_config
            budget = self.performance_monitor.budget_manager.get_budget(current_config)
            
            recommendations = {
                "current_hardware": current_config,
                "performance_budget": asdict(budget) if budget else None,
                "upgrade_suggestions": [],
                "optimization_tips": []
            }
            
            # Hardware-specific recommendations
            if current_config == "cpu_only":
                recommendations["upgrade_suggestions"].extend([
                    "Add a dedicated GPU (RTX 3050 or better) for significant performance improvement",
                    "Ensure at least 16GB RAM for better CPU processing",
                    "Consider RTX 4060 or RTX 3060 for optimal price/performance"
                ])
                
            elif current_config == "rtx_3050":
                recommendations["optimization_tips"].extend([
                    "Use Q4_K_M quantization for best performance on 8GB VRAM",
                    "Limit batch sizes to 10-15 images to avoid memory issues",
                    "Consider upgrading to RTX 3060 or better for larger batches"
                ])
                
            elif current_config in ["rtx_3060", "rtx_3080"]:
                recommendations["optimization_tips"].extend([
                    "Current hardware is well-suited for AI processing",
                    "Can handle Q5_K_M quantization with good performance",
                    "Batch sizes up to 20-30 images should work well"
                ])
                
            elif current_config == "rtx_4090":
                recommendations["optimization_tips"].extend([
                    "Excellent hardware for AI processing",
                    "Can handle largest models and batch sizes",
                    "Consider Q8_0 quantization for maximum quality"
                ])
                
            return recommendations
            
        except Exception as e:
            self.logger.error(f"Failed to get hardware recommendations: {e}")
            return {"error": str(e)}