import os
from dotenv import load_dotenv

# Load environment variables from the root folder
# Since this file is in src/config.py, the project root is the parent of src/
src_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(src_dir)
dotenv_path = os.path.join(project_root, ".env")

if os.path.exists(dotenv_path):
    load_dotenv(dotenv_path)
else:
    load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GOOGLE_MAPS_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY")

def validate_config(require_maps: bool = False):
    """Validates the configuration environment variables.
    
    Args:
        require_maps (bool): If True, raises an error if GOOGLE_MAPS_API_KEY is not set.
    """
    if not GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY is not set in the environment or .env file.")
    if require_maps and not GOOGLE_MAPS_API_KEY:
        raise ValueError("GOOGLE_MAPS_API_KEY is not set in the environment or .env file.")
