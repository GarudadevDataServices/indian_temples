# Indian Temples Data Ingestion Pipeline

An AI-driven ingestion pipeline designed to build a data-rich, structured SQLite database of Indian temples. The pipeline leverages the **Google Geocoding API** for precise location resolution and the **Gemini API (with Google Search Grounding)** to extract extensive historical details, primary deities, and unique architectural facts.

---

## 📂 Project Directory Structure

The project has been reorganized into a modular, clean structure separating source code, data assets, and execution scripts:

```text
indian_temples/
├── data/
│   ├── inputs/                    # Input JSON files (payload lists)
│   │   └── temples_input.json
│   └── outputs/                   # Generated GeoJSON and exports
│       └── temples.geojson
├── database/
│   └── temples.db                 # SQLite database (git-ignored)
├── docs/
│   ├── plan.txt                   # Original plan notes
│   └── final_plan.md              # Detailed implementation architecture
├── src/                           # Core source codebase
│   ├── __init__.py
│   ├── config.py                  # Environment settings and validations
│   ├── db.py                      # SQLite database operations and models
│   ├── pipelines/
│   │   ├── __init__.py
│   │   ├── categories.py          # Category pipeline (interacts with Gemini)
│   │   └── temples.py             # Temple pipeline (combines Geocoding & Gemini)
│   └── utils/
│       ├── __init__.py
│       └── geocoding.py           # Google Maps Geocoding integration helper
├── scripts/                       # Executable CLI entrypoints
│   ├── init_db.py                 # DB schema initialization helper
│   ├── run_pipeline.py            # Main runner for category/temple ingestion
│   └── generate_geojson.py        # Generates map-ready GeoJSON with filters
├── .env.example                   # Example environment file
├── .gitignore                     # Git ignore file (cache, virtual envs, DBs)
├── requirements.txt               # Project dependencies
└── README.md                      # Project documentation (this file)
```

---

## 🚀 Getting Started

### 1. Installation

1. Navigate to the project root:
   ```bash
   cd C:/Users/akula/Desktop/projects/indian_temples
   ```
2. Create and activate a Python virtual environment:
   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # Linux/macOS:
   source .venv/bin/activate
   ```
3. Install the dependencies:
   ```bash
   pip install -r requirements.txt
   ```

### 2. Configuration

Copy the example environment file to `.env`:
```bash
cp .env.example .env
```
Open `.env` and fill in your API credentials:
```ini
# Gemini API Key (For structured search-grounded models)
# Get a key from Google AI Studio: https://aistudio.google.com/
GEMINI_API_KEY="your_gemini_api_key_here"

# Google Maps API Key (For Geocoding API)
# Get a key from Google Cloud Console: https://console.cloud.google.com/
GOOGLE_MAPS_API_KEY="your_google_maps_api_key_here"
```

---

## ⚙️ How to Use

### 1. Initialize the Database
Before running ingestion, set up the SQLite schema:
```bash
python scripts/init_db.py
```
*This creates the `categories` and `temples` tables inside `database/temples.db` if they don't already exist.*

### 2. Run Category Ingestion
Ingest a category (e.g., "Jyotirlingas" or "Pancharama Kshetras") to populate category descriptions, historical significance, color themes, and reference links:
```bash
# Interactive mode (prompts for the name):
python scripts/run_pipeline.py category

# Direct argument mode:
python scripts/run_pipeline.py category --name "Jyotirlingas"
```
*Note: Before writing to the database, the CLI shows a preview of the Gemini-grounded results and prompts for user approval (`y/n`).*

### 3. Run Temple Ingestion
Process a JSON file containing a list of temples. The pipeline resolves coordinates via Google Geocoding, checks for duplicates, and researches each temple using Gemini:
```bash
# Default input (uses data/inputs/temples_input.json):
python scripts/run_pipeline.py temples

# Custom input file:
python scripts/run_pipeline.py temples --input data/inputs/custom_input.json
```
*Deduplication is built-in. If a temple already exists under the same name, state, and district, the script skips the Gemini API call and updates its category link directly.*

### 4. Export to GeoJSON
Generate a GeoJSON file containing the temples' geospatial points and metadata, which can be uploaded directly to GIS tools like Mapbox, Leaflet, or Kepler.gl:
```bash
# Export all temples:
python scripts/generate_geojson.py

# Export with pretty-formatted JSON structure:
python scripts/generate_geojson.py --pretty

# Filter by state, deity, category or minimum rating:
python scripts/generate_geojson.py --state "Tamil Nadu" --deity "Lord Shiva"
python scripts/generate_geojson.py --category "Jyotirlingas" --min-rating 8
```

---

## 🗄️ Database Schema Details

We enforce foreign keys in SQLite to maintain clean relations:

### `categories`
- `category_id` (INTEGER, Primary Key): Autoincrementing ID.
- `category_name` (TEXT, Unique): Unique name (e.g., "Jyotirlingas").
- `color_code` (TEXT): Hex color matching the category theme.
- `description` (TEXT): 3-4 paragraphs of historical and Puranic context.
- `believed_by` (TEXT): Cohort of devotees who hold it sacred.
- `temple_count` (INTEGER): Total count of temples expected in this category.
- `wiki_link` (TEXT): Wikipedia URL.

### `temples`
- `temple_id` (INTEGER, Primary Key): Autoincrementing ID.
- `temple_name` (TEXT): Temple name.
- `temple_name_in_local_lang` (TEXT): Local script name.
- `god_name` (TEXT): Specific manifestation name (e.g., "Somnath").
- `primary_deity` (TEXT): Standard deity grouping (e.g., "Lord Shiva").
- `category_id` (INTEGER, Foreign Key): Links to `categories.category_id`.
- `description` (TEXT): AI-researched history and architectural detail.
- `intresting_facts` (TEXT): JSON array of 3-5 unique facts.
- `district` / `state` / `pincode` (TEXT): Location details resolved via Geocoding.
- `latitude` / `longitude` (REAL): Coordinates (WGS 84).
- `importance_rating` (INTEGER): AI calculated rating between 1 and 10.
- `wiki_link` (TEXT): Wikipedia link.

---

## 🛠️ Technology Stack
- **Gemini 3.5 Flash Lite** (via the modern `google-genai` SDK)
- **Google Maps Geocoding API**
- **Pydantic v2** (for strict data typing and schema validation)
- **SQLite3**
- **Python 3.10+**
