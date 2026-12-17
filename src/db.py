import sqlite3
import os
import json

DEFAULT_DB_NAME = "temples.db"

def get_db_path():
    """Gets the path to temples.db in the database folder of the project root."""
    current_dir = os.path.dirname(os.path.abspath(__file__))
    # since db.py is in src/, project_root is the parent directory of src/
    project_root = os.path.dirname(current_dir)
    db_dir = os.path.join(project_root, "database")
    os.makedirs(db_dir, exist_ok=True)
    return os.path.join(db_dir, DEFAULT_DB_NAME)

def get_connection(db_path=None):
    """Establishes a connection to the SQLite database and enables foreign keys."""
    if db_path is None:
        db_path = get_db_path()
    
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.row_factory = sqlite3.Row
    return conn

def init_db(db_path=None):
    """Initializes the database schema if tables do not exist."""
    if db_path is None:
        db_path = get_db_path()
        
    print(f"Initializing database at: {db_path}")
    conn = get_connection(db_path)
    cursor = conn.cursor()
    
    # 1. Categories Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS categories (
        category_id INTEGER PRIMARY KEY AUTOINCREMENT,
        category_name TEXT NOT NULL UNIQUE,
        color_code TEXT,
        description TEXT,
        believed_by TEXT,
        temple_count INTEGER,
        wiki_link TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)
    
    # 2. Temples Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS temples (
        temple_id INTEGER PRIMARY KEY AUTOINCREMENT,
        temple_name TEXT NOT NULL,
        temple_name_in_local_lang TEXT,
        god_name TEXT NOT NULL,
        primary_deity TEXT NOT NULL,
        category_id INTEGER,
        description TEXT,
        intresting_facts TEXT, -- JSON array of strings
        
        -- Address Details
        district TEXT,
        state TEXT NOT NULL,
        pincode TEXT,
        
        -- Map & Spatial Data
        latitude REAL NOT NULL,
        longitude REAL NOT NULL,
        importance_rating INTEGER CHECK (importance_rating BETWEEN 1 AND 10),

        -- Media & External Links
        wiki_link TEXT,
        
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(temple_name, state, district),
        FOREIGN KEY (category_id) REFERENCES categories(category_id) ON DELETE SET NULL
    );
    """)
    
    conn.commit()
    conn.close()
    print("Database initialization complete.")

def upsert_category(conn, name, color_code, description, believed_by, temple_count, wiki_link):
    """
    Inserts a category or updates it if name already exists.
    Returns the category_id.
    """
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO categories (category_name, color_code, description, believed_by, temple_count, wiki_link)
    VALUES (?, ?, ?, ?, ?, ?)
    ON CONFLICT(category_name) DO UPDATE SET
        color_code=excluded.color_code,
        description=excluded.description,
        believed_by=excluded.believed_by,
        temple_count=excluded.temple_count,
        wiki_link=excluded.wiki_link
    RETURNING category_id;
    """, (name, color_code, description, believed_by, temple_count, wiki_link))
    
    row = cursor.fetchone()
    if row:
        category_id = row['category_id']
    else:
        cursor.execute("SELECT category_id FROM categories WHERE category_name = ?;", (name,))
        category_id = cursor.fetchone()['category_id']
        
    conn.commit()
    return category_id

def upsert_temple(conn, data):
    """
    Inserts a temple or updates its fields on conflict of name, state, and district.
    Returns the temple_id.
    """
    cursor = conn.cursor()
    facts_json = json.dumps(data.get("intresting_facts", []))
    
    cursor.execute("""
    INSERT INTO temples (
        temple_name, temple_name_in_local_lang, god_name, primary_deity, category_id, description, 
        intresting_facts, district, state, pincode, latitude, longitude, 
        importance_rating, wiki_link
    )
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(temple_name, state, district) DO UPDATE SET
        temple_name_in_local_lang=excluded.temple_name_in_local_lang,
        god_name=excluded.god_name,
        primary_deity=excluded.primary_deity,
        category_id=excluded.category_id,
        description=excluded.description,
        intresting_facts=excluded.intresting_facts,
        pincode=excluded.pincode,
        latitude=excluded.latitude,
        longitude=excluded.longitude,
        importance_rating=excluded.importance_rating,
        wiki_link=excluded.wiki_link
    RETURNING temple_id;
    """, (
        data['temple_name'],
        data.get('temple_name_in_local_lang'),
        data['god_name'],
        data['primary_deity'],
        data.get('category_id'),
        data.get('description'),
        facts_json,
        data.get('district'),
        data['state'],
        data.get('pincode'),
        data['latitude'],
        data['longitude'],
        data.get('importance_rating'),
        data.get('wiki_link')
    ))
    
    row = cursor.fetchone()
    if row:
        temple_id = row['temple_id']
    else:
        cursor.execute("""
        SELECT temple_id FROM temples 
        WHERE temple_name = ? AND state = ? AND (district = ? OR (district IS NULL AND ? IS NULL));
        """, (data['temple_name'], data['state'], data.get('district'), data.get('district')))
        temple_id = cursor.fetchone()['temple_id']
        
    conn.commit()
    return temple_id
