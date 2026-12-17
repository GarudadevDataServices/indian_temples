# Indian Temples Data Ingestion Pipeline - Final Plan

This document outlines the final plan for building a data-rich database of Indian temples. It incorporates modifications for **SQLite**, structured **Google Geocoding API** integration, and **Gemini Google Search Grounding** with structured outputs.

---

## 📂 Project Directory Structure

We will rename the original `data entry (pipeline)` directory to `ingestion` for clarity and structure:

```text
indian_temples/
├── data/
│   ├── categories_input.json   # Input payload for the categories pipeline
│   └── temples_input.json      # Input payload for the temples pipeline
├── ingestion/
│   ├── __init__.py
│   ├── db.py                   # SQLite connection, schema definition, and helper functions
│   ├── pipeline_categories.py  # Category enrichment & ingestion script
│   └── pipeline_temples.py     # Temple Geocoding, LLM lookup, and ingestion script
├── requirements.txt            # Python dependencies (google-genai, requests, pydantic, etc.)
├── temples.db                  # SQLite database (auto-generated on first run)
├── plan.txt                    # Original plan text file
└── final_plan.md               # This final plan file
```

---

## 🗄️ Database Schema (SQLite)

To support a clean, direct relation (with each temple optionally belonging directly to a category), we use a **One-to-Many** relationship where a `category_id` foreign key resides directly in the `temples` table.

```sql
-- Enable foreign key constraints in SQLite
PRAGMA foreign_keys = ON;

-- Categories Table
CREATE TABLE IF NOT EXISTS categories (
    category_id INTEGER PRIMARY KEY AUTOINCREMENT,
    category_name TEXT NOT NULL UNIQUE,
    color_code TEXT, -- Hex code, e.g., "#FF5733"
    description TEXT,
    believed_by TEXT, -- Regional/cohort demographic (e.g. "Hindus of India", "Hindus of Andhra Pradesh")
    temple_count INTEGER,
    wiki_link TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);



-- Temples Table (Category relation direct foreign key)
CREATE TABLE IF NOT EXISTS temples (
    temple_id INTEGER PRIMARY KEY AUTOINCREMENT,
    temple_name TEXT NOT NULL,
    temple_name_in_local_lang TEXT,
    god_name TEXT NOT NULL, -- Specific deity name (e.g., "Venkateswara")
    primary_deity TEXT NOT NULL, -- Standardized group deity (e.g., "Lord Vishnu")
    category_id INTEGER, -- Optional foreign key reference
    description TEXT,
    intresting_facts TEXT, -- Stores JSON array of strings: '["Fact 1", "Fact 2"]'
    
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
    UNIQUE(temple_name, state, district), -- Prevents inserting duplicate temple records
    FOREIGN KEY(category_id) REFERENCES categories(category_id) ON DELETE SET NULL
);
```

---

## ⚙️ Ingestion Pipeline Flow

### Mermaid Representation
```mermaid
graph TD
    subgraph Pipeline 1: Categories Ingestion
        A[Input JSON: Category Name] --> B[Gemini Google Search Grounding]
        B --> C[Generate structured Category schema description, icon, color]
        C --> D[Present structured details to User in CLI]
        D -->|User rejects 'N'| E[Cancel & Exit]
        D -->|User accepts 'Y'| F[Insert category into SQLite and output category_id]
    end

    subgraph Pipeline 2: Temples Ingestion
        G[Input JSON: Temple Array & category_id] --> H[Iterate over temples list]
        H --> I[Query Google Geocoding API]
        I -->|Extracts| J[Lat, Lng, Pincode, District, State]
        J --> K[Check if temple already exists in DB by UNIQUE constraints]
        K -->|Exists| L[Fetch existing temple_id]
        K -->|Does Not Exist| M[Gemini Google Search Grounding with Geocoding contexts]
        M --> N[Generate structured Temple schema & Insert to get new temple_id]
        L --> O[Insert mapping into temple_categories junction table]
        N --> O
        O --> P[Log success/skips and continue to next temple]
    end
```

### ASCII Representation

#### 1. Categories Ingestion Pipeline
```text
  +-----------------------------------+
  |   Input JSON: Category Name       |
  +-----------------+-----------------+
                    |
                    v
  +-----------------+-----------------+
  |   Gemini Google Search Grounding  | -- (Fetch description, icon, color)
  +-----------------+-----------------+
                    |
                    v
  +-----------------+-----------------+
  |    Present Details to User        |
  +-----------------+-----------------+
                    |
             [User Approval]
             /             \
         (Yes: 'Y')     (No: 'N')
           /                 \
          v                   v
  +-------+-----------+  +----+--------------+
  |  Insert to SQLite |  | Cancel Ingestion  |
  |  Return category_id |  | and Exit          |
  +-------------------+  +-------------------+
```

#### 2. Temples Ingestion Pipeline (Handles Deduplication)
```text
  +-------------------------------------------------+
  | Input: Temple list array (json) + Category ID   |
  +------------------------+------------------------+
                           |
                           v
              +------------+------------+
              | Loop through each Temple | <-----------------+
              +------------+------------+                    |
                           |                                 |
                           v                                 |
              +------------+------------+                    |
              | Query Google Geocoding   |                    |
              | extract Address details  |                    |
              +------------+------------+                    |
                           |                                 |
                           v                                 |
              +------------+------------+                    |
              | Exist Check in SQLite db |                    |
              | (Name, State, District)  |                    |
              +------------+------------+                    |
                           |                                 |
                     [Exist Check]                           |
                     /           \                           |
                (Exists)       (New)                         |
                  /                 \                        |
                 v                   v                       |
        +--------+-------+  +--------+-------+               |
        | Fetch existing |  | Call Gemini    |               |
        | temple_id      |  | Grounding API  |               |
        +--------+-------+  +--------+-------+               |
                 |                   |                       |
                 |                   v                       |
                 |          +--------+-------+               |
                 |          | Save Temple to |               |
                 |          | SQLite & get ID|               |
                 |          +--------+-------+               |
                 \                   /                       |
                  \                 /                        |
                   v               v                         |
              +----+---------------+----+                    |
              | Link temple_id &        |                    |
              | category_id in Junction |                    |
              +------------+------------+                    |
                           |                                 |
                           +---------------------------------+
```


---

## 🛠️ Step-by-Step Implementation Details

### 1. Requirements (`requirements.txt`)
We will use the modern, official Google GenAI SDK and Pydantic for structured outputs.
```text
google-genai>=0.1.0
pydantic>=2.0
requests>=2.31.0
```

### 2. Google Geocoding API Parser
Before calling the LLM, the python script will query the Geocoding API to retrieve:
- **`latitude`** & **`longitude`**
- **`state`**, **`district`**, and **`pincode`** parsed directly from the `address_components` array.
This ensures precise geospatial coordinates and location data.

### 3. Gemini Google Search Grounding & Structured Outputs
Using the new `google-genai` SDK, we define the strict validation schemas using Pydantic. We enable the Google Search tool for search grounding:

```python
from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from typing import List, Optional

# Category Schema
class GeminiCategorySchema(BaseModel):
    description: str = Field(
        description=(
            "Detailed, user-friendly description of the category. The target audience is Hindus who "
            "already possess basic context. Include interesting mythological or historical facts, "
            "details about the depth of devotion/belief (e.g., how widely/deeply revered it is), and history."
        )
    )
    believed_by: str = Field(
        description="The primary cultural/regional cohort that holds this category sacred, formatted as region/group based (e.g. 'Hindus of India', 'Hindus of Andhra Pradesh', 'Hindus of Tamil Nadu', 'Shaivites globally')."
    )
    color_code: str = Field(description="A harmonious HEX color code matching the category (e.g. '#FF5733'). Avoid default solid colors.")
    icon_url: Optional[str] = Field(description="A valid public URL of an icon or image representative of the category, discovered via web search.")
    temple_count: Optional[int] = Field(description="The total number of traditional temples associated with this category (e.g. 12 for Jyotirlingas, 5 for Pancharamas, 108 for Divya Desams).")
    wiki_link: Optional[str] = Field(description="A valid Wikipedia URL or public domain web page for this category of temples.")


# Temple Schema
class GeminiTempleSchema(BaseModel):
    temple_name_in_local_lang: Optional[str] = Field(description="Name of the temple in the local language of the region/state")
    god_name: str = Field(description="Specific name of the deity worshipped in the temple (e.g., Lord Venkateswara, Lord Somnath, Lord Mallikarjuna)")
    primary_deity: str = Field(description="Standardized group or category of the deity (e.g., Lord Vishnu, Lord Shiva, Goddess Durga, Lord Rama, Lord Ganesha) for sorting/filtering purposes.")
    description: str = Field(description="Detailed description of the temple's history and architectural importance without repeating category information.")
    intresting_facts: List[str] = Field(description="List of 3-5 interesting facts about the temple")
    importance_rating: int = Field(
        description=(
            "Rating from 1-10. This must explicitly evaluate two factors: "
            "1. Historical/Mythological/Scriptural Significance (weight: 50%) "
            "2. Devotee Footfall and Popularity/Fame (weight: 50%). "
            "A score of 10 indicates supreme global prominence (e.g., Tirupati, Kashi Vishwanath), "
            "while 1-3 indicates localized community importance."
        ),
        ge=1,
        le=10
    )
    wiki_link: Optional[str] = Field(description="Wikipedia URL of the temple")
    thumbnail_url: Optional[str] = Field(description="A valid Wikipedia or public image URL representing the temple thumbnail")

# Example generation call
client = genai.Client()
response = client.models.generate_content(
    model='gemini-3.5-flash-lite',
    contents="Retrieve info for category: Jyotirlingas",
    config=types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=GeminiCategorySchema,
        tools=[{"google_search": {}}],  # Enables Google Search Grounding
    ),
)
```

---

## 💡 Improvements & Safeguards Addressed

1. **Robust Deduplication via One-to-Many:**
   When a temple is ingested, the pipeline checks if it already exists by querying the `UNIQUE(temple_name, state, district)` constraint in the `temples` table.
   - If it exists: we reuse the existing `temple_id` and update its `category_id` directly in the `temples` record if needed. We do **not** run the LLM request again or duplicate details.
   - If it does not exist: we fetch geocoding data, call the LLM, and insert the new temple linked directly to `category_id`.
2. **Strict LLM Output Typing:**
   Using Pydantic schemas avoids brittle JSON parsing code. If the LLM output violates the schema, Pydantic throws a validation error which we handle gracefully.
3. **Database Integrity:**
   We enforce foreign keys in SQLite using `PRAGMA foreign_keys = ON;` in our python database wrapper.
4. **Geocoding Data Extraction:**
   Extracting `district`, `state`, and `pincode` directly from Google's response decreases dependencies on LLM hallucinations for administrative boundaries.

---

## 🚀 Next Steps

1. Create the `requirements.txt` file and initialize the directory structure.
2. Build the SQLite DB manager (`ingestion/db.py`).
3. Build the Category Pipeline (`ingestion/pipeline_categories.py`).
4. Build the Temple Pipeline (`ingestion/pipeline_temples.py`).
5. Populate input test files in `data/` and perform a test run.
