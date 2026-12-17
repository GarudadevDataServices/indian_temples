import time
from google import genai
from google.genai import types

def generate_content_with_fallback(client: genai.Client, prompt: str, use_search: bool = True):
    """
    Attempts to generate content using a primary model and falls back to other models 
    if a 429 / RESOURCE_EXHAUSTED error is encountered (e.g. if the search grounding tool 
    quota is exhausted for a specific model).
    
    Fallback sequence with search grounding:
    1. gemini-3.5-flash-lite (primary)
    2. gemini-3.1-flash-lite
    3. gemini-3.5-flash
    4. gemini-3.6-flash
    5. gemini-2.5-flash
    
    If all search grounding calls fail, falls back to generating content WITHOUT grounding
    using 'gemini-3.5-flash-lite'.
    """
    models_to_try = [
        'gemini-3.5-flash-lite',
        'gemini-3.1-flash-lite',
        'gemini-3.5-flash',
        'gemini-3.6-flash',
        'gemini-2.5-flash'
    ]
    
    if use_search:
        for model in models_to_try:
            try:
                print(f"  -> Attempting generation with model '{model}' (Google Search Grounding)...")
                response = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        tools=[{"google_search": {}}],  # Enable Google Search grounding
                    ),
                )
                return response
            except Exception as e:
                err_str = str(e)
                if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                    print(f"  -> Warning: Search grounding quota/rate limit exhausted for model '{model}'.")
                    time.sleep(1)
                else:
                    print(f"  -> Warning: Error with model '{model}': {e}. Trying next fallback...")
                    time.sleep(1)
                    
    # If all search grounding attempts failed or were exhausted, raise an error to fail the script
    raise RuntimeError(
        "Search Grounding Failure: All models with Google Search Grounding enabled failed or were exhausted."
    )
