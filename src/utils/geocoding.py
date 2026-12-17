import requests
from typing import Optional
from src.config import GOOGLE_MAPS_API_KEY

def geocode_temple(temple_name: str, state: str) -> Optional[dict]:
    """Queries Google Geocoding API to retrieve coordinates and location components.
    
    Returns:
        dict: A dictionary containing latitude, longitude, district, state, pincode, 
              and formatted_address.
        str: "API_ERROR" if request fails or has API key issues.
        str: "ZERO_RESULTS" if address isn't found.
        None: If GOOGLE_MAPS_API_KEY is not set.
    """
    if not GOOGLE_MAPS_API_KEY:
        return None
        
    url = "https://maps.googleapis.com/maps/api/geocode/json"
    query = f"{temple_name}, {state}, India"
    params = {
        "address": query,
        "key": GOOGLE_MAPS_API_KEY
    }
    
    try:
        response = requests.get(url, params=params)
        if response.status_code != 200:
            print(f"Geocoding request failed with status: {response.status_code}")
            return "API_ERROR"
            
        data = response.json()
        status = data.get("status")
        if status != "OK":
            print(f"Geocoding API status error for query '{query}': {status}")
            if status == "ZERO_RESULTS":
                return "ZERO_RESULTS"
            return "API_ERROR"
            
        result = data["results"][0]
        lat = result["geometry"]["location"]["lat"]
        lng = result["geometry"]["location"]["lng"]
        
        district = None
        sub_district = None
        locality = None
        state_from_api = state
        pincode = None
        
        for comp in result.get("address_components", []):
            types_list = comp.get("types", [])
            if "administrative_area_level_2" in types_list:
                district = comp["long_name"]
            elif "administrative_area_level_3" in types_list:
                sub_district = comp["long_name"]
            elif "locality" in types_list:
                locality = comp["long_name"]
            elif "administrative_area_level_1" in types_list:
                state_from_api = comp["long_name"]
            elif "postal_code" in types_list:
                pincode = comp["long_name"]
                
        resolved_district = district or sub_district or locality
        
        return {
            "latitude": lat,
            "longitude": lng,
            "district": resolved_district,
            "state": state_from_api,
            "pincode": pincode,
            "formatted_address": result.get("formatted_address")
        }
    except Exception as e:
        print(f"Error querying Geocoding API: {e}")
        return "API_ERROR"
