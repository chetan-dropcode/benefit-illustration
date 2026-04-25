"""
run.py — Start the server.

Use this instead of the uvicorn command if you get import errors:

    python run.py

Or use uvicorn directly:

    uvicorn app.main:app --reload
"""
import sys
import os
from pathlib import Path

# Make sure the project root is on the Python path
sys.path.insert(0, str(Path(__file__).parent))

# Load .env before anything else
def load_env():
    env_path = Path(".env")
    if not env_path.exists():
        print("ERROR: .env not found. Run:  python setup.py")
        sys.exit(1)
    try:
        text = env_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        text = env_path.read_text(encoding="cp1252")
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, val = line.partition("=")
            os.environ.setdefault(key.strip(), val.strip())

load_env()

import uvicorn

if __name__ == "__main__":
    print("Starting Benefit Illustration API...")
    print("Swagger UI: http://127.0.0.1:8000/docs")
    print("Press CTRL+C to stop.\n")
    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
    )