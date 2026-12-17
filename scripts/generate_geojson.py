#!/usr/bin/env python3
import os
import sys
import json
import sqlite3
import argparse
from collections import Counter

# Ensure project root is in sys.path
script_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(script_dir)
if project_root not in sys.path:
    sys.path.append(project_root)

from src.db import get_db_path as get_src_db_path

DEFAULT_OUTPUT_FILE = os.path.join(project_root, "data", "outputs", "temples.geojson")

def get_db_path():
    """Attempts to find the temples database path using src.db, falling back to database/temples.db."""
    try:
        return get_src_db_path()
    except Exception:
        return os.path.join(project_root, "database", "temples.db")

def main():
    parser = argparse.ArgumentParser(
        description="Generate a GeoJSON file of Indian Temples from the SQLite database with rich metadata filters.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scripts/generate_geojson.py
  python scripts/generate_geojson.py -o data/outputs/shiva_temples.geojson --deity "Lord Shiva"
  python scripts/generate_geojson.py --state "Tamil Nadu" -p
  python scripts/generate_geojson.py --category "Jyotirlingas" --min-rating 7
"""
    )
    
    parser.add_argument(
        "-o", "--output", 
        default=DEFAULT_OUTPUT_FILE,
        help=f"Path to output GeoJSON file (default: {DEFAULT_OUTPUT_FILE})"
    )
    parser.add_argument(
        "-d", "--db", 
        help="Path to SQLite temples database (default: automatically resolved)"
    )
    parser.add_argument(
        "-s", "--state", 
        help="Filter temples by state (case-insensitive)"
    )
    parser.add_argument(
        "-c", "--category", 
        help="Filter temples by category name (case-insensitive)"
    )
    parser.add_argument(
        "--deity", "--primary-deity", 
        dest="deity",
        help="Filter temples by primary deity (case-insensitive, e.g., 'Lord Shiva', 'Lord Vishnu')"
    )
    parser.add_argument(
        "-r", "--min-rating", 
        type=int, 
        choices=range(1, 11),
        metavar="[1-10]",
        help="Filter temples by minimum importance rating (1 to 10)"
    )
    parser.add_argument(
        "-p", "--pretty", 
        action="store_true",
        help="Pretty-print the GeoJSON output file with indentation"
    )
    parser.add_argument(
        "--no-category-details", 
        action="store_true",
        help="Do not include detailed category metadata (color, description, etc.) in properties"
    )
    
    args = parser.parse_args()
    
    # 1. Resolve DB Path
    db_path = args.db if args.db else get_db_path()
    if not os.path.exists(db_path):
        print(f"Error: Database file not found at '{db_path}'.")
        print("Please make sure you have run the ingestion pipeline to create the database.")
        sys.exit(1)
        
    print(f"Reading temple data from: {db_path}")
    
    # 2. Build Query & Filters
    query = """
        SELECT 
            t.temple_id, 
            t.temple_name, 
            t.temple_name_in_local_lang, 
            t.god_name, 
            t.primary_deity,
            t.description, 
            t.intresting_facts, 
            t.district, 
            t.state, 
            t.pincode, 
            t.latitude, 
            t.longitude,
            t.importance_rating, 
            t.wiki_link, 
            t.created_at,
            c.category_name, 
            c.color_code AS category_color, 
            c.description AS category_description,
            c.believed_by AS category_believed_by, 
            c.wiki_link AS category_wiki_link
        FROM temples t
        LEFT JOIN categories c ON t.category_id = c.category_id
        WHERE 1=1
    """
    
    params = []
    
    if args.state:
        query += " AND LOWER(t.state) = LOWER(?)"
        params.append(args.state)
        
    if args.category:
        query += " AND LOWER(c.category_name) = LOWER(?)"
        params.append(args.category)
        
    if args.deity:
        query += " AND LOWER(t.primary_deity) = LOWER(?)"
        params.append(args.deity)
        
    if args.min_rating:
        query += " AND t.importance_rating >= ?"
        params.append(args.min_rating)
        
    # 3. Execute Query
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
    except Exception as e:
        print(f"Database query error: {e}")
        sys.exit(1)
    finally:
        conn.close()
        
    if not rows:
        print("No temples found matching the specified filters.")
        sys.exit(0)
        
    # 4. Construct GeoJSON Features
    features = []
    states_exported = []
    categories_exported = []
    deities_exported = []
    
    for row in rows:
        # Coordinates must be [longitude, latitude] in GeoJSON
        try:
            longitude = float(row["longitude"])
            latitude = float(row["latitude"])
        except (ValueError, TypeError):
            # Skip invalid coordinates
            continue
            
        # Parse interesting facts JSON if possible
        interesting_facts = []
        if row["intresting_facts"]:
            try:
                interesting_facts = json.loads(row["intresting_facts"])
            except Exception:
                interesting_facts = [row["intresting_facts"]]
                
        # Build base properties
        properties = {
            "temple_id": row["temple_id"],
            "temple_name": row["temple_name"],
            "temple_name_in_local_lang": row["temple_name_in_local_lang"],
            "god_name": row["god_name"],
            "primary_deity": row["primary_deity"],
            "description": row["description"],
            "interesting_facts": interesting_facts,
            "district": row["district"],
            "state": row["state"],
            "pincode": row["pincode"],
            "importance_rating": row["importance_rating"],
            "wiki_link": row["wiki_link"],
            "created_at": row["created_at"]
        }
        
        # Add category details if applicable and not disabled
        if row["category_name"]:
            properties["category_name"] = row["category_name"]
            if not args.no_category_details:
                properties["category_color"] = row["category_color"]
                properties["category_description"] = row["category_description"]
                properties["category_believed_by"] = row["category_believed_by"]
                properties["category_wiki_link"] = row["category_wiki_link"]
        else:
            properties["category_name"] = None
            if not args.no_category_details:
                properties["category_color"] = None
                properties["category_description"] = None
                properties["category_believed_by"] = None
                properties["category_wiki_link"] = None
                
        feature = {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [longitude, latitude]
            },
            "properties": properties
        }
        
        features.append(feature)
        
        # Track statistics
        if row["state"]:
            states_exported.append(row["state"])
        if row["category_name"]:
            categories_exported.append(row["category_name"])
        else:
            categories_exported.append("Uncategorized")
        if row["primary_deity"]:
            deities_exported.append(row["primary_deity"])
            
    geojson = {
        "type": "FeatureCollection",
        "features": features
    }
    
    # 5. Write Output File
    output_path = args.output
    output_dir = os.path.dirname(output_path)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir, exist_ok=True)
        
    try:
        with open(output_path, "w", encoding="utf-8") as f:
            if args.pretty:
                json.dump(geojson, f, indent=2, ensure_ascii=False)
            else:
                json.dump(geojson, f, separators=(",", ":"), ensure_ascii=False)
    except Exception as e:
        print(f"Error writing GeoJSON to '{output_path}': {e}")
        sys.exit(1)
        
    # 6. Print Report Summary
    print("\n" + "="*50)
    print(f" SUCCESS: Exported {len(features)} Temples to GeoJSON")
    print(f" Output File: {os.path.abspath(output_path)}")
    print(f" File Size: {os.path.getsize(output_path) / 1024:.2f} KB")
    print("="*50)
    
    # Print breakdown stats
    print("\nState breakdown:")
    for state, count in Counter(states_exported).most_common():
        print(f"  - {state}: {count}")
        
    print("\nCategory breakdown:")
    for category, count in Counter(categories_exported).most_common():
        print(f"  - {category}: {count}")
        
    print("\nPrimary Deity breakdown:")
    for deity, count in Counter(deities_exported).most_common():
        print(f"  - {deity}: {count}")
    print("="*50 + "\n")

if __name__ == "__main__":
    main()
