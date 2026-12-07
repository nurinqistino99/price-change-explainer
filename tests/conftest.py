"""Tests run on the small sample_data/ and never call the AI service (no key, no cost).
The AI is replaced by a fake function inside each test that needs it."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# set before config.py loads .env, so .env cannot point the tests at other data
os.environ["SAP_EXPORTS"] = os.path.join(ROOT, "sample_data", "exports")
os.environ["SAP_COMPANY"] = os.path.join(ROOT, "sample_data", "company_files")
os.environ["LLM_MODEL"] = "fake-model"
os.environ["LLM_API_KEY"] = "test-key-not-real-1234"
sys.path.insert(0, os.path.join(ROOT, "src"))