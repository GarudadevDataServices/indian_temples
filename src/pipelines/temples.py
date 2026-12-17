import os
import sys
import json
import time
import re
from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from typing import Optional, List

from src import db
from src.config import GEMINI_API_KEY
from src.utils.geocoding import geocode_temple

# Define Temple Schema for Gemini
class GeminiTempleSchema(BaseModel):
    temple_name_in_local_lang: Optional[str] = Field(description="Name of the temple in the local language of the region/state")
    god_name: str = Field(description="Specific name of the deity worshipped in the temple (e.g., Lord Venkateswara, Lord Somnath, Lord Mallikarjuna)")
    primary_deity: str = Field(description="Standardized group or category of the deity (e.g., Lord Vishnu, Lord Shiva, Goddess Durga, Lord Rama, Lord Ganesha) for sorting/filtering purposes.")
    description: str = Field(
        description=(
            "Extensive, detailed, and user-friendly description of the temple's history, architecture, and associated mythology/stories "
            "(at least 3-4 paragraphs, minimum 350 words). It MUST include the specific origin legends or historical stories associated with the temple and its primary deities."
        )
    )
    intresting_facts: List[str] = Field(
        description=(
            "List of 3-5 unique, mind-blowing, or lesser-known interesting facts about the temple. "
            "Do NOT repeat basic information already covered in the description (such as 'this is a Jyotirlinga', "
            "the state/location, or the primary deity). Instead, focus on unique mysteries, architectural wonders "
            "(e.g., specific acoustic properties, shadowless structures, magnetic or astronomical alignments), "
            "extraordinary historical events or accounts (e.g. references by ancient travelers, surviving specific attacks), "
            "rare ritual practices (e.g. specific timings or ingredients like ashes/bhasma), or geographical anomalies "
            "(e.g. hot springs, unique local flora/fauna connected to the temple)."
        )
    )
    importance_rating: int = Field(
        description=(
            "A deterministic rating from 1 to 10 computed as the sum of 3 parts:\n"
            "1. Category Tier Score (1 to 4 points):\n"
            "   - 4 points: Supreme Pan-Indian Canonical Circuits (Jyotirlinga, Char Dham, Adi Shakti Peetha, Maha Shakti Peetha, Divya Desam).\n"
            "   - 3 points: Major Subcontinental / Multi-State Circuits (51 Shakti Peethas).\n"
            "   - 2 points: Prominent Regional Circuits (Pancharama Kshetram, Ashta Vinayak, Nava Graha).\n"
            "   - 1 point: Local or standalone historical temples.\n"
            "2. Annual Footfall / Active Pilgrimage Score (1 to 4 points):\n"
            "   - 4 points: Mega National Pilgrimage (>50 lakhs / 5M+ annual visitors).\n"
            "   - 3 points: High Multi-State Pilgrimage (10 lakhs to 50 lakhs annual visitors, or seasonal national yatras >10L open <6 months).\n"
            "   - 2 points: Regional Pilgrimage (1 lakh to 10 lakhs annual visitors, or capped seasonal/cross-border yatras).\n"
            "   - 1 point: Local, low-footfall, or restricted/inaccessible sites (<1 lakh annual visitors).\n"
            "3. Historical, Architectural & Multi-Canonical Heritage Bonus (0 to 2 points):\n"
            "   - 2 points: Multi-canonical overlap (e.g., Jyotirlinga + Shakti Peetha/Char Dham) or monumental ancient/UNESCO architectural significance.\n"
            "   - 1 point: Notable medieval/royal architecture, unique geological/natural wonder, or major regional cultural landmark.\n"
            "   - 0 points: Modest modern/local structure or no surviving physical temple.\n"
            "Rating = Category Tier + Footfall + Heritage Bonus (yields 2 to 10)."
        ),
        ge=1,
        le=10
    )
    wiki_link: Optional[str] = Field(description="Wikipedia URL of the temple")

def fetch_temple_details_from_gemini(temple_name: str, district: str, state: str) -> Optional[GeminiTempleSchema]:
    """Uses Gemini API with search grounding to research a temple and fill in Pydantic schema details."""
    if not GEMINI_API_KEY:
        print("Error: GEMINI_API_KEY is not set.")
        return None
        
    client = genai.Client(api_key=GEMINI_API_KEY)
    prompt = (
        f"Research the Indian temple named '{temple_name}' located in District: '{district}', State: '{state}', India.\n"
        "Use Google Search to find high-quality, up-to-date information.\n\n"
        "Return your output as a raw JSON object with the following fields:\n"
        "{\n"
        "  \"temple_name_in_local_lang\": \"Name of the temple in the local language of the region/state (or null if unavailable).\",\n"
        "  \"god_name\": \"Specific name of the deity worshipped in the temple (e.g. Lord Venkateswara, Lord Somnath, Lord Mallikarjuna).\",\n"
        "  \"primary_deity\": \"Standardized group or category of the deity (e.g., Lord Vishnu, Lord Shiva, Goddess Durga, Lord Rama, Lord Ganesha) for sorting/filtering purposes.\",\n"
        "  \"description\": \"An extensive, detailed, and user-friendly description of the temple's history, architecture, and associated stories (at least 3-4 paragraphs, minimum 350 words). It MUST include the specific legends or origin stories of the temple and its key deities.\",\n"
        "  \"intresting_facts\": [\n"
        "    \"Obscure or lesser-known fact 1 (e.g., a specific architectural mystery, acoustic design, or astronomical alignment).\",\n"
        "    \"Obscure or lesser-known fact 2 (e.g., a rare ritual, unique history, or geographical anomaly connected to the temple).\",\n"
        "    \"Obscure or lesser-known fact 3 (e.g., an extraordinary historical survival story or ancient traveler reference).\"\n"
        "  ],\n"
        "  \"importance_rating\": 8,\n"
        "  \"wiki_link\": \"Wikipedia URL of the temple.\"\n"
        "}\n\n"
        "Ensure importance_rating is an integer between 1 and 10 computed as the sum of 3 parts:\n"
        "1. Category Tier (4 pts: Jyotirlinga/Char Dham/Adi or Maha Shakti Peetha/Divya Desam; 3 pts: 51 Shakti Peethas; 2 pts: Regional circuits; 1 pt: Local).\n"
        "2. Annual Footfall (4 pts: >50L; 3 pts: 10L-50L; 2 pts: 1L-10L; 1 pt: <1L or inaccessible).\n"
        "3. Heritage & Multi-Canonical Bonus (2 pts: Multi-canonical overlap or monumental ancient/UNESCO heritage; 1 pt: Notable royal/geological landmark; 0 pts: Modest/no standing structure).\n"
        "Sum these three scores (Category + Footfall + Heritage) to generate the final rating.\n\n"
        "Output ONLY the JSON object. Do not wrap it in markdown code blocks. Ensure it is valid JSON."
    )
    
    try:
        from src.utils.gemini import generate_content_with_fallback
        response = generate_content_with_fallback(client, prompt, use_search=True)
        if not response or response.text is None:
            print(f"  -> Error: Gemini returned an empty response (text is None).")
            return None
            
        clean_text = response.text.strip()
        match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", clean_text, re.DOTALL)
        if match:
            clean_text = match.group(1)
        else:
            match = re.search(r"(\{.*\})", clean_text, re.DOTALL)
            if match:
                clean_text = match.group(1)
                
        data = json.loads(clean_text)
        
        # Handle model spelling variations for fields
        if "interesting_facts" in data and "intresting_facts" not in data:
            data["intresting_facts"] = data["interesting_facts"]
            
        if "temple_name_in_local_language" in data and "temple_name_in_local_lang" not in data:
            data["temple_name_in_local_lang"] = data["temple_name_in_local_language"]
            
        return GeminiTempleSchema(**data)
    except Exception as e:
        print(f"Error fetching/parsing Gemini response for '{temple_name}': {e}")
        if "Search Grounding Failure" in str(e):
            print(f"\n[CRITICAL ERROR] Gemini search grounding is exhausted or broken. Ingestion stopped.")
            sys.exit(1)
        if 'response' in locals() and hasattr(response, 'text') and response.text:
            try:
                # Unicode-safe stdout printing on Windows
                safe_text = response.text.encode(sys.stdout.encoding or 'utf-8', errors='replace').decode(sys.stdout.encoding or 'utf-8', errors='replace')
                print("Raw response text:", safe_text)
            except Exception:
                pass
        return None

def process_temple_pipeline(input_file_path: str):
    """Loads input JSON file and executes the temple ingestion pipeline."""
    # Initialize DB
    db.init_db()
    
    if not os.path.exists(input_file_path):
        print(f"Input file not found at: {input_file_path}")
        return
        
    with open(input_file_path, "r", encoding="utf-8") as f:
        try:
            payload = json.load(f)
        except Exception as e:
            print(f"Error reading JSON input file: {e}")
            return
            
    global_category_id = payload.get("category_id")
    temple_list = payload.get("temples", [])
    
    if not temple_list:
        print("No temples found in the input list.")
        return
        
    print(f"\nProcessing {len(temple_list)} temples...")
    conn = db.get_connection()
    
    success_count = 0
    skip_count = 0
    error_count = 0
    
    for idx, item in enumerate(temple_list, start=1):
        temple_name = item.get("name")
        location_input = item.get("place", item.get("state"))
        
        # Determine category ID: item specific overrides global
        category_id = item.get("category_id", global_category_id)
        
        if not temple_name or not location_input:
            print(f"\n[{idx}/{len(temple_list)}] Skipped: missing 'name' or location ('state'/'place') values.")
            error_count += 1
            continue
            
        print(f"\n[{idx}/{len(temple_list)}] Processing: '{temple_name}', '{location_input}'")
        
        # Step 1: Geocoding
        geo_data = geocode_temple(temple_name, location_input)
        
        # Immediately terminate if Geocoding API broke/returned an error
        if geo_data == "API_ERROR":
            print(f"\n[CRITICAL ERROR] Google Maps Geocoding API is broken or returned an API error. Ingestion stopped.")
            conn.close()
            sys.exit(1)
            
        if geo_data == "ZERO_RESULTS" or not geo_data:
            # Check if direct coordinates are provided in the payload
            payload_lat = item.get("lat")
            payload_lng = item.get("lng")
            if payload_lat is not None and payload_lng is not None:
                print(f"  -> Geocoding returned no results, but direct coordinates are provided. Reusing them.")
                state_deduced = location_input.split(",")[-1].strip()
                geo_data = {
                    "latitude": float(payload_lat),
                    "longitude": float(payload_lng),
                    "district": "Unknown",
                    "state": state_deduced,
                    "pincode": None,
                    "formatted_address": location_input
                }
            else:
                print(f"  -> Geocoding failed and no direct coordinates in payload. Skipping temple.")
                error_count += 1
                continue
                
        # Prefer direct coordinates from payload
        payload_lat = item.get("lat")
        payload_lng = item.get("lng")
        if payload_lat is not None and payload_lng is not None:
            lat = float(payload_lat)
            lng = float(payload_lng)
        else:
            lat = geo_data["latitude"]
            lng = geo_data["longitude"]
            
        district = geo_data["district"] or "Unknown"
        state = geo_data["state"] or location_input.split(",")[-1].strip()
        pincode = geo_data["pincode"]
        
        print(f"  -> Resolved location: Lat={lat}, Lng={lng}, District={district}, State={state}")
        
        # Step 2: Database Check (Deduplication)
        cursor = conn.cursor()
        cursor.execute("""
        SELECT temple_id FROM temples 
        WHERE temple_name = ? AND state = ? AND district = ?;
        """, (temple_name, state, district))
        row = cursor.fetchone()
        
        temple_id = None
        if row:
            temple_id = row["temple_id"]
            print(f"  -> Temple already exists in SQLite (ID: {temple_id}). Skipping Gemini API call.")
            if category_id:
                cursor.execute(
                    "UPDATE temples SET category_id = ? WHERE temple_id = ?;",
                    (category_id, temple_id)
                )
                conn.commit()
                print(f"  -> Updated temple category_id to {category_id}")
            skip_count += 1
        else:
            # Step 3: Call Gemini Search Grounding
            print(f"  -> Querying Gemini Search Grounding for temple details...")
            gemini_details = fetch_temple_details_from_gemini(temple_name, district, state)
            
            if not gemini_details:
                print(f"  -> Gemini enrichment failed. Skipping temple.")
                error_count += 1
                continue
                
            # Combine Google Maps API components & LLM research
            temple_record = {
                "temple_name": temple_name,
                "temple_name_in_local_lang": gemini_details.temple_name_in_local_lang,
                "god_name": gemini_details.god_name,
                "primary_deity": gemini_details.primary_deity,
                "category_id": category_id,
                "description": gemini_details.description,
                "intresting_facts": gemini_details.intresting_facts,
                "district": district,
                "state": state,
                "pincode": pincode,
                "latitude": lat,
                "longitude": lng,
                "importance_rating": gemini_details.importance_rating,
                "wiki_link": gemini_details.wiki_link
            }
            
            # Step 4: Save Temple details
            try:
                temple_id = db.upsert_temple(conn, temple_record)
                print(f"  -> Successfully saved temple details (ID: {temple_id})")
                success_count += 1
            except Exception as e:
                print(f"  -> Database insertion error: {e}")
                error_count += 1
                continue
        
        time.sleep(4)
        
    conn.close()
    
    print("\n================ Ingestion Summary ================")
    print(f"Total processed: {len(temple_list)}")
    print(f"Newly added/updated: {success_count}")
    print(f"Skipped (already exists): {skip_count}")
    print(f"Failed/Errors: {error_count}")
    print("===================================================")

if __name__ == "__main__":
    current_dir = os.path.dirname(os.path.abspath(__file__))
    # relative path to inputs json
    project_root = os.path.dirname(os.path.dirname(current_dir))
    default_input = os.path.join(project_root, "data", "inputs", "temples_input.json")
    
    input_path = sys.argv[1] if len(sys.argv) > 1 else default_input
    process_temple_pipeline(input_path)
