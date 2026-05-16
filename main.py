"""
Fast Food Deal Finder
---------------------
Usage:
  python main.py            - Run once immediately
  python main.py --schedule - Run now, then repeat every 4 days automatically
"""

import sys
import time
import schedule
from datetime import datetime
from deal_finder import run

CHECK_INTERVAL_DAYS = 4


def start_scheduler() -> None:
    print(f"Scheduler started. Deals will be checked every {CHECK_INTERVAL_DAYS} days.")
    print("Running initial check now...\n")

    run()  # Run immediately on start

    schedule.every(CHECK_INTERVAL_DAYS).days.do(run)

    while True:
        schedule.run_pending()
        next_run = schedule.next_run()
        if next_run:
            remaining = next_run - datetime.now()
            hours = int(remaining.total_seconds() // 3600)
            print(f"  Next check in ~{hours} hours. Sleeping... (Ctrl+C to stop)")
        # Sleep 1 hour between schedule checks to keep CPU usage minimal
        time.sleep(3600)


if __name__ == "__main__":
    if "--schedule" in sys.argv:
        try:
            start_scheduler()
        except KeyboardInterrupt:
            print("\nScheduler stopped.")
    else:
        run()
