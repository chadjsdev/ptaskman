import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# Never connected to: tests replace the database dependency
os.environ["DATABASE_URL"] = "postgresql://test:test@localhost:1/test"
os.environ["BETTER_AUTH_URL"] = "http://auth.test"
