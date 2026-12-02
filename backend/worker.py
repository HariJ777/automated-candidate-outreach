"""Small polling-worker entry point; production deployments can replace the loop with Celery/RQ."""
import time
from .main import workflow

def run() -> None:
    while True:
        # The API owns idempotent transitions; this worker is the integration seam for inbound Gmail events.
        time.sleep(5)

if __name__ == "__main__":
    run()
