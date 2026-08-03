import os
import yaml
from typing import Dict, Any, Optional
from fastapi import Header, HTTPException, Security
from fastapi.security import APIKeyHeader

# Look for x-api-key header in incoming requests
api_key_header = APIKeyHeader(name="x-api-key", auto_error=False)

def load_teams_config() -> Dict[str, Dict[str, Any]]:
    """Loads teams configuration from YAML file into a lookup map by API key."""
    config_path = os.path.join(os.path.dirname(__file__), "../../config/teams.yaml")
    
    if not os.path.exists(config_path):
        raise RuntimeError(f"Configuration file not found at {config_path}")

    with open(config_path, "r") as f:
        data = yaml.safe_load(f)

    # Convert list of teams into a dictionary keyed by api_key for O(1) lookup
    teams_by_key = {}
    for team in data.get("teams", []):
        teams_by_key[team["api_key"]] = team
        
    return teams_by_key

# Cache team definitions in memory
TEAMS_DB = load_teams_config()

async def authenticate_team(x_api_key: Optional[str] = Security(api_key_header)) -> Dict[str, Any]:
    """Validates incoming team API key and checks team permission rules."""
    if not x_api_key:
        raise HTTPException(
            status_code=401, 
            detail="Missing 'x-api-key' header. Please provide a valid team API key."
        )

    team = TEAMS_DB.get(x_api_key)
    if not team:
        raise HTTPException(
            status_code=403, 
            detail="Invalid team API key."
        )

    return team