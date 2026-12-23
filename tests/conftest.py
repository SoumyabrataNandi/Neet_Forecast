"""Tests run as a personal copy without accounts. test_accounts.py switches the database on for itself."""
import os
os.environ["DATABASE_URL"] = ""
