import json
import logging
import os
import signal
import subprocess
import sys
import time
from datetime import datetime

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.interval import IntervalTrigger

# Configure logging
LOG_DIR = "logs"
if not os.path.exists(LOG_DIR):
    os.makedirs(LOG_DIR)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(os.path.join(LOG_DIR, "scheduler.log"), encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)

CONFIG_FILE = "scheduler_config.json"

def load_config():
    if not os.path.exists(CONFIG_FILE):
        logger.error(f"Config file {CONFIG_FILE} not found!")
        return {"tasks": []}
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Error loading config: {e}")
        return {"tasks": []}

def run_crawler_task(task):
    task_name = task.get("name", "Unnamed Task")
    logger.info(f"Starting task: {task_name}")
    
    platform = task.get("platform")
    crawler_type = task.get("crawler_type", "search")
    keywords = task.get("keywords", "")
    
    if not platform:
        logger.error(f"Task {task_name} missing platform!")
        return

    # Build command
    # Using uv run python main.py to ensure dependencies are loaded
    cmd = [
        "uv", "run", "python", "main.py",
        "--platform", platform,
        "--type", crawler_type
    ]
    
    if keywords:
        cmd.extend(["--keywords", keywords])
    
    # Optional arguments
    if task.get("headless", False):
        cmd.extend(["--headless", "true"])
        
    if task.get("save_data_option"):
        cmd.extend(["--save_data_option", task.get("save_data_option")])

    logger.info(f"Executing command: {' '.join(cmd)}")
    
    try:
        # Redirect output to a task-specific log file or capture it
        task_log_file = os.path.join(LOG_DIR, f"task_{platform}_{int(time.time())}.log")
        
        with open(task_log_file, "w", encoding="utf-8") as f:
            process = subprocess.Popen(
                cmd,
                stdout=f,
                stderr=subprocess.STDOUT,
                text=True,
                cwd=os.getcwd()
            )
            
            process.wait()
            
            if process.returncode == 0:
                logger.info(f"Task {task_name} completed successfully. Log: {task_log_file}")
            else:
                logger.error(f"Task {task_name} failed with exit code {process.returncode}. Check log: {task_log_file}")
                
    except Exception as e:
        logger.error(f"Error executing task {task_name}: {e}")

def start_scheduler():
    config = load_config()
    tasks = config.get("tasks", [])
    
    if not tasks:
        logger.warning("No tasks defined in config!")
        return

    scheduler = BlockingScheduler()
    
    scheduled_count = 0
    for task in tasks:
        if not task.get("enabled", True):
            continue
            
        interval_hours = task.get("interval_hours", 0)
        interval_minutes = task.get("interval_minutes", 0)
        
        if interval_hours == 0 and interval_minutes == 0:
            logger.warning(f"Task {task.get('name')} has no interval set, skipping.")
            continue
            
        trigger = IntervalTrigger(hours=interval_hours, minutes=interval_minutes)
        
        # Use a lambda or partial to pass the task dict
        scheduler.add_job(
            run_crawler_task,
            trigger,
            args=[task],
            next_run_time=datetime.now(), # Run immediately on start
            id=task.get("name")
        )
        logger.info(f"Scheduled task '{task.get('name')}' every {interval_hours}h {interval_minutes}m")
        scheduled_count += 1

    if scheduled_count == 0:
        logger.warning("No tasks enabled/scheduled.")
        return

    # Handle graceful shutdown
    def signal_handler(sig, frame):
        logger.info("Stopping scheduler...")
        scheduler.shutdown()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    logger.info(f"Scheduler started with {scheduled_count} tasks. Press Ctrl+C to stop.")
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        pass

if __name__ == "__main__":
    start_scheduler()
