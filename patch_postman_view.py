import json
import os

FILE_PATH = "postman/RoadHero_API_v2.postman_collection.json"

def create_item(name, method, url_path, token_env="driver_token"):
    return {
        "name": name,
        "request": {
            "method": method,
            "header": [
                {
                    "key": "Authorization",
                    "value": f"Bearer {{{{{token_env}}}}}",
                    "type": "text"
                }
            ],
            "url": {
                "raw": f"{{{{base_url}}}}/api/v1/{url_path}",
                "host": [
                    "{{base_url}}"
                ],
                "path": [
                    "api",
                    "v1"
                ] + url_path.split("/")
            }
        },
        "response": []
    }

def patch_collection():
    with open(FILE_PATH, 'r', encoding='utf-8') as f:
        data = json.load(f)
        
    driver_folder = next((item for item in data.get("item", []) if item.get("name") == "Driver App"), None)
    if not driver_folder:
        return
        
    requests_folder = next((item for item in driver_folder.get("item", []) if item.get("name") == "Service Requests"), None)
    if not requests_folder:
        requests_folder = driver_folder
        
    new_hp = create_item(
        name="View Quote Detail",
        method="GET",
        url_path="provider/quotes/{{quote_id}}",
        token_env="driver_token"
    )
    
    # Check if they exist to avoid duplication
    existing_names = [req.get("name") for req in requests_folder.get("item", [])]
    if new_hp["name"] not in existing_names:
        # insert at the top of the folder instead of append
        requests_folder["item"].insert(0, new_hp)
        
    with open(FILE_PATH, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=4)
        
    print("Successfully added View Quote Detail.")

if __name__ == "__main__":
    patch_collection()
