#!/usr/bin/env python3
import os
import sys
import argparse

# Ensure project root is in sys.path
script_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(script_dir)
if project_root not in sys.path:
    sys.path.append(project_root)

from src.config import validate_config

def main():
    parser = argparse.ArgumentParser(
        description="Unified runner for Indian Temples ingestion pipelines."
    )
    
    subparsers = parser.add_subparsers(dest="command", required=True, help="Sub-commands")
    
    # Category sub-parser
    parser_category = subparsers.add_parser("category", help="Run Category enrichment and ingestion pipeline")
    parser_category.add_argument(
        "-n", "--name", 
        help="Name of the category to ingest (e.g. 'Jyotirlingas'). If omitted, runs interactively."
    )
    
    # Temples sub-parser
    parser_temples = subparsers.add_parser("temples", help="Run Temples geocoding and enrichment pipeline")
    parser_temples.add_argument(
        "-i", "--input", 
        default=os.path.join(project_root, "data", "inputs", "temples_input.json"),
        help="Path to input JSON file containing temples to ingest"
    )
    
    args = parser.parse_args()
    
    # Validate environment configuration before running
    try:
        validate_config()
    except ValueError as e:
        print(f"Configuration Error: {e}")
        print("Please configure your .env file in the project root folder.")
        sys.exit(1)
        
    if args.command == "category":
        from src.pipelines.categories import run_pipeline as run_category_pipeline
        run_category_pipeline(args.name)
    elif args.command == "temples":
        from src.pipelines.temples import process_temple_pipeline
        process_temple_pipeline(args.input)

if __name__ == "__main__":
    main()
