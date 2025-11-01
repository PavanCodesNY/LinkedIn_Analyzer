"""
LinkedIn Hook Analysis Pipeline - Logging Utilities
Centralized logging system with structured output and performance monitoring.
"""

import sys
import time
import functools
from pathlib import Path
from typing import Optional, Dict, Any, Callable
from contextlib import contextmanager

from loguru import logger
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn
from rich.table import Table
from rich.panel import Panel

from config import CONFIG


class PipelineLogger:
    """Centralized logging system for the LinkedIn Hook Analysis Pipeline."""

    def __init__(self, log_file: Optional[str] = None):
        """
        Initialize the pipeline logger.

        Args:
            log_file: Optional log file path. Uses config default if None.
        """
        self.console = Console()
        self.log_file = log_file or CONFIG.logging.file
        self._setup_logger()

    def _setup_logger(self) -> None:
        """Set up loguru logger with file and console handlers."""
        # Remove default handler
        logger.remove()

        # Console handler with custom format
        logger.add(
            sys.stderr,
            format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
            level=CONFIG.logging.level,
            colorize=True
        )

        # File handler if log file is specified
        if self.log_file:
            log_path = Path(self.log_file)
            log_path.parent.mkdir(parents=True, exist_ok=True)

            logger.add(
                self.log_file,
                format=CONFIG.logging.format,
                level=CONFIG.logging.level,
                rotation=CONFIG.logging.rotation,
                retention=CONFIG.logging.retention,
                compression="zip"
            )

    def info(self, message: str, **kwargs) -> None:
        """Log info message."""
        logger.info(message, **kwargs)

    def warning(self, message: str, **kwargs) -> None:
        """Log warning message."""
        logger.warning(message, **kwargs)

    def error(self, message: str, **kwargs) -> None:
        """Log error message."""
        logger.error(message, **kwargs)

    def debug(self, message: str, **kwargs) -> None:
        """Log debug message."""
        logger.debug(message, **kwargs)

    def success(self, message: str, **kwargs) -> None:
        """Log success message."""
        logger.success(message, **kwargs)

    def critical(self, message: str, **kwargs) -> None:
        """Log critical message."""
        logger.critical(message, **kwargs)

    def print_banner(self, title: str, subtitle: Optional[str] = None) -> None:
        """Print a formatted banner to console."""
        content = f"[bold blue]{title}[/bold blue]"
        if subtitle:
            content += f"\n[dim]{subtitle}[/dim]"

        panel = Panel(
            content,
            style="blue",
            border_style="bright_blue",
            padding=(1, 2)
        )
        self.console.print(panel)

    def print_summary(self, title: str, data: Dict[str, Any]) -> None:
        """Print a formatted summary table."""
        table = Table(title=title, show_header=True, header_style="bold magenta")
        table.add_column("Metric", style="cyan", no_wrap=True)
        table.add_column("Value", style="green")

        for key, value in data.items():
            table.add_row(key, str(value))

        self.console.print(table)

    @contextmanager
    def progress_context(self, description: str, total: Optional[int] = None):
        """Context manager for progress tracking."""
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn() if total else "",
            "[progress.percentage]{task.percentage:>3.0f}%" if total else "",
            TimeElapsedColumn(),
            console=self.console
        ) as progress:
            task = progress.add_task(description, total=total)
            yield progress, task


class PerformanceMonitor:
    """Performance monitoring and timing utilities."""

    def __init__(self, logger: PipelineLogger):
        """
        Initialize performance monitor.

        Args:
            logger: Pipeline logger instance
        """
        self.logger = logger
        self._timers: Dict[str, float] = {}
        self._counters: Dict[str, int] = {}
        self._metrics: Dict[str, Any] = {}

    def start_timer(self, name: str) -> None:
        """Start a named timer."""
        self._timers[name] = time.time()
        self.logger.debug(f"Started timer: {name}")

    def stop_timer(self, name: str) -> float:
        """
        Stop a named timer and return elapsed time.

        Args:
            name: Timer name

        Returns:
            Elapsed time in seconds
        """
        if name not in self._timers:
            self.logger.warning(f"Timer {name} was not started")
            return 0.0

        elapsed = time.time() - self._timers[name]
        del self._timers[name]
        self.logger.debug(f"Stopped timer: {name} ({elapsed:.2f}s)")
        return elapsed

    def increment_counter(self, name: str, value: int = 1) -> None:
        """Increment a named counter."""
        self._counters[name] = self._counters.get(name, 0) + value

    def get_counter(self, name: str) -> int:
        """Get counter value."""
        return self._counters.get(name, 0)

    def set_metric(self, name: str, value: Any) -> None:
        """Set a named metric."""
        self._metrics[name] = value

    def get_metric(self, name: str) -> Any:
        """Get metric value."""
        return self._metrics.get(name)

    def get_all_metrics(self) -> Dict[str, Any]:
        """Get all metrics as a dictionary."""
        return {
            "counters": self._counters.copy(),
            "metrics": self._metrics.copy()
        }

    def reset(self) -> None:
        """Reset all timers, counters, and metrics."""
        self._timers.clear()
        self._counters.clear()
        self._metrics.clear()
        self.logger.debug("Performance monitor reset")

    @contextmanager
    def timer_context(self, name: str):
        """Context manager for timing operations."""
        self.start_timer(name)
        try:
            yield
        finally:
            elapsed = self.stop_timer(name)
            self.set_metric(f"{name}_duration", elapsed)

    def print_summary(self) -> None:
        """Print performance summary."""
        metrics = self.get_all_metrics()
        self.logger.print_summary("Performance Summary", {
            **metrics["counters"],
            **metrics["metrics"]
        })


def timing_decorator(monitor: PerformanceMonitor, name: Optional[str] = None):
    """
    Decorator for timing function execution.

    Args:
        monitor: Performance monitor instance
        name: Optional timer name. Uses function name if None.
    """
    def decorator(func: Callable) -> Callable:
        timer_name = name or f"{func.__module__}.{func.__name__}"

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            with monitor.timer_context(timer_name):
                return func(*args, **kwargs)
        return wrapper
    return decorator


def retry_with_logging(
    logger: PipelineLogger,
    max_retries: int = 3,
    delay: float = 1.0,
    backoff_factor: float = 2.0
):
    """
    Decorator for retrying functions with exponential backoff and logging.

    Args:
        logger: Pipeline logger instance
        max_retries: Maximum number of retry attempts
        delay: Initial delay between retries
        backoff_factor: Factor to multiply delay by after each retry
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            current_delay = delay
            last_exception = None

            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    if attempt < max_retries:
                        logger.warning(
                            f"Attempt {attempt + 1}/{max_retries + 1} failed for {func.__name__}: {str(e)}. "
                            f"Retrying in {current_delay:.1f}s..."
                        )
                        time.sleep(current_delay)
                        current_delay *= backoff_factor
                    else:
                        logger.error(f"All {max_retries + 1} attempts failed for {func.__name__}")

            raise last_exception

        return wrapper
    return decorator


# Global logger instance
pipeline_logger = PipelineLogger()
performance_monitor = PerformanceMonitor(pipeline_logger)