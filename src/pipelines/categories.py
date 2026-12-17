import os
import sys
import json
import re
from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from typing import Optional

from src import db
from src.config import GEMINI_API_KEY

# Define Category Schema for Gemini
class GeminiCategorySchema(BaseModel):
    description: str = Field(
        description=(
            "Detailed, user-friendly description of the category. The target audience is Hindus who "
            "already possess basic context. This description must be extensive and detailed (at least 3-4 paragraphs, "
            "minimum 350 words). It MUST include deep historical context, the primary mythological story or origin story "
            "about this category of temples, scriptural references (e.g. Purana names, verses/legends), and details "
            "about the depth of devotion and belief (e.g. how widely and deeply revered it is globally or regionally)."
        )
    )
    believed_by: str = Field(
        description="The primary cultural/regional cohort that holds this category sacred, formatted as region/group based (e.g. 'Hindus of India', 'Hindus of Andhra Pradesh', 'Hindus of Tamil Nadu', 'Shaivites globally')."
    )
    color_code: str = Field(description="A harmonious HEX color code matching the category theme (e.g. '#FF5733'). Do not use solid basic colors.")
    temple_count: Optional[int] = Field(description="The total number of traditional temples associated with this category (e.g. 12 for Jyotirlingas, 5 for Pancharamas, 108 for Divya Desams, 18 for Maha Shakti Peethas).")
    wiki_link: Optional[str] = Field(description="A valid Wikipedia URL or public domain web page for this category of temples.")

def fetch_category_info(category_name: str, believed_by: Optional[str] = None, temple_count: Optional[int] = None) -> GeminiCategorySchema:
    """Queries Gemini to retrieve structured category details, incorporating user hints."""
    if not GEMINI_API_KEY:
        print("Error: GEMINI_API_KEY is not set.")
        sys.exit(1)
        
    print(f"Querying Gemini to gather details for '{category_name}'...")
    if believed_by or temple_count is not None:
        print(f"  -> Using hints - Believed By: '{believed_by}', Temple Count: {temple_count}")
        
    client = genai.Client(api_key=GEMINI_API_KEY)
    prompt = (
        f"Enrich the following Hindu temple category for a database ingestion pipeline:\n"
        f"Category Name: '{category_name}'\n"
    )
    if believed_by:
        prompt += f"Believed By (User Hint): '{believed_by}'\n"
    if temple_count is not None:
        prompt += f"Number of Temples (User Hint): {temple_count}\n"
        
    prompt += (
        "\n"
        "Please research this category using Google Search (if available) and return your output as a raw JSON object with the following fields:\n"
        "{\n"
        "  \"description\": \"Extensive and detailed user-friendly description (minimum 350 words, 3-4 paragraphs) focusing on history, origin stories, mythology, Puranic scriptural references, and the depth of devotee belief.\",\n"
        "  \"believed_by\": \"Region/group based demographic (e.g., 'Hindus of India', 'Hindus of Andhra Pradesh'). Respect the user-provided hint if available.\",\n"
        "  \"color_code\": \"A warm, premium HEX color code matching the category.\",\n"
        "  \"temple_count\": 12,\n"  # Respect the user-provided hint if available.
        "  \"wiki_link\": \"Wikipedia or authoritative web link for the category.\"\n"
        "}\n\n"
        "Output ONLY the JSON object. Do not wrap it in markdown code blocks. Ensure it is valid JSON."
    )
    
    from src.utils.gemini import generate_content_with_fallback
    
    try:
        response = generate_content_with_fallback(client, prompt, use_search=True)
    except Exception as e:
        print(f"Error querying Gemini: {e}")
        sys.exit(1)
            
    if not response or response.text is None:
        print(f"Error: Gemini returned an empty response (text is None).")
        sys.exit(1)
        
    # Parse output to Pydantic object
    try:
        clean_text = response.text.strip()
        match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", clean_text, re.DOTALL)
        if match:
            clean_text = match.group(1)
        else:
            match = re.search(r"(\{.*\})", clean_text, re.DOTALL)
            if match:
                clean_text = match.group(1)
        data = json.loads(clean_text)
        
        # Override fields with user hints if model missed/ignored them
        if believed_by and data.get("believed_by") in (None, "", "Region/group based demographic"):
            data["believed_by"] = believed_by
        if temple_count is not None and data.get("temple_count") != temple_count:
            data["temple_count"] = temple_count
            
        return GeminiCategorySchema(**data)
    except Exception as e:
        print("Error parsing Gemini structured response:", e)
        if 'response' in locals() and hasattr(response, 'text') and response.text:
            try:
                # Unicode-safe stdout printing on Windows
                safe_text = response.text.encode(sys.stdout.encoding or 'utf-8', errors='replace').decode(sys.stdout.encoding or 'utf-8', errors='replace')
                print("Raw response text:", safe_text)
            except Exception:
                pass
        sys.exit(1)

def run_pipeline(category_name: Optional[str] = None):
    """Runs the category ingestion pipeline."""
    # Ensure database is initialized
    db.init_db()
    
    print("\n=== Category Ingestion Pipeline ===")
    
    if not category_name:
        category_name = input("Enter the Category Name (e.g., 'Jyotirlingas', 'Pancharama Kshetras'): ").strip()
        
    if not category_name:
        print("Category name cannot be empty. Exiting.")
        return
        
    believed_by_hint = None
    temple_count_hint = None
    
    # Check if category_name is a JSON file path or JSON string
    if os.path.exists(category_name):
        try:
            with open(category_name, 'r', encoding='utf-8') as f:
                hint_data = json.load(f)
            category_name = hint_data.get("Name") or hint_data.get("name") or category_name
            believed_by_hint = hint_data.get("belived by") or hint_data.get("believed_by") or hint_data.get("believed by")
            temple_count_hint = hint_data.get("no of temples") or hint_data.get("temple_count") or hint_data.get("no_of_temples")
        except Exception as e:
            print(f"Warning: Failed to read category info from file: {e}")
    elif category_name.strip().startswith('{') and category_name.strip().endswith('}'):
        try:
            hint_data = json.loads(category_name)
            category_name = hint_data.get("Name") or hint_data.get("name") or category_name
            believed_by_hint = hint_data.get("belived by") or hint_data.get("believed_by") or hint_data.get("believed by")
            temple_count_hint = hint_data.get("no of temples") or hint_data.get("temple_count") or hint_data.get("no_of_temples")
        except Exception as e:
            print(f"Warning: Failed to parse category name input as JSON: {e}")
        
    # Get enriched details from Gemini
    category_info = fetch_category_info(
        category_name=category_name,
        believed_by=believed_by_hint,
        temple_count=temple_count_hint
    )
    
    print("\n--- Gathered Category Details (Gemini Search Grounded) ---")
    print(json.dumps(category_info.model_dump(), indent=4))
    print("---------------------------------------------------------")
    
    # Prompt user for confirmation
    confirm = input("\nDo you want to save this category to the database? (y/n): ").strip().lower()
    if confirm in ('y', 'yes'):
        conn = db.get_connection()
        try:
            category_id = db.upsert_category(
                conn,
                name=category_name,
                color_code=category_info.color_code,
                description=category_info.description,
                believed_by=category_info.believed_by,
                temple_count=category_info.temple_count,
                wiki_link=category_info.wiki_link
            )
            print(f"\nSuccess! Saved to database with category_id: {category_id}")
        except Exception as e:
            print(f"Error saving category to database: {e}")
        finally:
            conn.close()
    else:
        print("\nIngestion canceled. Category was not saved.")

if __name__ == "__main__":
    # If run directly as a module, execute pipeline
    run_pipeline()
