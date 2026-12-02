import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")

from .base import *  # noqa: E402, F403, F405

DEBUG = os.getenv("DEBUG", "true").lower() == "true"
