
import os
import time
import psutil
import logging

logger = logging.getLogger("analyst.monitoring")

process = psutil.Process(os.getpid())


def get_system_metrics():

    return {
        "cpu_percent": psutil.cpu_percent(interval=0.1),
        "memory_percent": psutil.virtual_memory().percent,
        "process_memory_mb": round(
            process.memory_info().rss / (1024 * 1024), 2
        ),
        "process_cpu_percent": process.cpu_percent()
    }


def measure_execution_time(start_time):

    return round(time.perf_counter() - start_time, 3)