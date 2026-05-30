import json
import os

FILE_PATH = "postman/RoadHero_API_v2.postman_collection.json"

def create_item(name, method, url_path, token_env="driver_token", body=None):
    item = {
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
    
    if body:
        item["request"]["body"] = {
            "mode": "raw",
            "raw": json.dumps(body, indent=4),
            "options": {
                "raw": {
                    "language": "json"
                }
            }
        }
        item["request"]["header"].append({
            "key": "Content-Type",
            "value": "application/json",
            "type": "text"
        })
        
    return item

def patch_collection():
    with open(FILE_PATH, 'r', encoding='utf-8') as f:
        data = json.load(f)
        
    driver_folder = next((item for item in data.get("item", []) if item.get("name") == "Driver App"), None)
    if not driver_folder:
        print("Driver App folder not found.")
        return
        
    requests_folder = next((item for item in driver_folder.get("item", []) if item.get("name") == "Service Requests"), None)
    
    if not requests_folder:
        print("Service Requests folder not found inside Driver App. Adding to Driver App root.")
        requests_folder = driver_folder
        
    # The new endpoints to inject
    new_endpoints = [
        create_item(
            name="Approve Quote",
            method="POST",
            url_path="provider/quotes/{{quote_id}}/approve",
            token_env="driver_token"
        ),
        create_item(
            name="Reject Quote (with counter offer)",
            method="POST",
            url_path="provider/quotes/{{quote_id}}/reject",
            token_env="driver_token",
            body={
                "reason": "Too expensive",
                "counter_offer": 2000.00
            }
        ),
        create_item(
            name="Pay via Chapa",
            method="POST",
            url_path="driver/requests/{{request_id}}/pay/chapa",
            token_env="driver_token"
        ),
        create_item(
            name="Pay via Cash/Manual",
            method="POST",
            url_path="driver/requests/{{request_id}}/pay/manual",
            token_env="driver_token",
            body={
                "amount": 2850.00,
                "method": "CASH"
            }
        )
    ]
    
    # Check if they exist to avoid duplication
    existing_names = [req.get("name") for req in requests_folder.get("item", [])]
    added = 0
    for np in new_endpoints:
        if np["name"] not in existing_names:
            requests_folder["item"].append(np)
            added += 1

    with open(FILE_PATH, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=4)
        
    print(f"Successfully processed postman collection. Added {added} endpoints.")

if __name__ == "__main__":
    patch_collection()
