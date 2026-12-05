import os

# Set before backend.app is imported: tests never touch a real database or make a live call,
# even when a local .env has values (load_dotenv does not override variables already set).
os.environ["MONGODB_URI"] = ""
os.environ["LIVE_MODE"] = "0"
