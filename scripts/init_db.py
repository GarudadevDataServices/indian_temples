#!/usr/bin/env python3
import os
import sys

# Ensure project root is in sys.path
script_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(script_dir)
if project_root not in sys.path:
    sys.path.append(project_root)

from src.db import init_db

def main():
    print("Initializing Database Schema...")
    init_db()

if __name__ == "__main__":
    main()
