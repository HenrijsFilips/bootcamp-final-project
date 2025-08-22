# app/user_data.py
import sys
from fastapi import HTTPException
from datetime import datetime
from app.mongo_client import get_user_preferences_collection, get_comments_collection, get_saved_queries_collection

# User preferences (semi-structured data)
def save_user_preference(user_id: str, preferences: dict):
    try:
        collection = get_user_preferences_collection()
        if collection is None:
            print("Failed to get user_preferences collection", file=sys.stderr)
            return {"success": False, "error": "Database connection error"}
            
        preferences["user_id"] = user_id
        preferences["updated_at"] = datetime.utcnow()
        
        # Upsert - update if exists, insert if not
        result = collection.update_one(
            {"user_id": user_id}, 
            {"$set": preferences}, 
            upsert=True
        )
        
        if result is None or getattr(result, "acknowledged", True) is False:
            return {"success": False, "error": "Failed to save preferences"}
            
        print(f"Preferences saved for user {user_id}")
        return {"success": True, "acknowledged": getattr(result, "acknowledged", True)}
    except Exception as e:
        print(f"Error saving preferences: {e}", file=sys.stderr)
        return {"success": False, "error": str(e)}

def get_user_preference(user_id: str):
    try:
        collection = get_user_preferences_collection()
        if collection is None:
            print("Failed to get user_preferences collection", file=sys.stderr)
            return {}
            
        result = collection.find_one({"user_id": user_id})
        if result and "_id" in result:
            result["_id"] = str(result["_id"])  # Convert ObjectId to string
        return result or {}
    except Exception as e:
        print(f"Error getting user preference: {e}", file=sys.stderr)
        return {}

# Comments on data insights
def save_comment(data: dict):
    if not data.get("text"):
        raise HTTPException(status_code=400, detail="Comment text is required")
    # Normalize author field for global comments
    if "author" not in data:
        data["author"] = data.get("user_id", "Anonymous")
        data.pop("user_id", None)
    
    try:
        collection = get_comments_collection()
        if collection is None:
            print("Failed to get comments collection", file=sys.stderr)
            return {"success": False, "error": "Database connection error"}
            
        data["created_at"] = datetime.utcnow()
        
        result = collection.insert_one(data)
        if result is None or getattr(result, "inserted_id", None) is None:
            return {"success": False, "error": "Failed to save comment"}
            
        inserted_id = getattr(result, "inserted_id", "unknown_id")
        return {"success": True, "id": str(inserted_id)}
    except Exception as e:
        print(f"Error saving comment: {e}", file=sys.stderr)
        return {"success": False, "error": str(e)}

def get_comments(country: str = None, limit: int = 100):
    try:
        collection = get_comments_collection()
        if collection is None:
            print("Failed to get comments collection", file=sys.stderr)
            return []
            
        # Global comments; ignore country filter
        query = {}
        
        cursor = collection.find(query)
        if hasattr(cursor, "sort"):
            cursor = cursor.sort("created_at", -1)
        if hasattr(cursor, "limit"):
            cursor = cursor.limit(limit)
        
        results = list(cursor)
        
        # Convert ObjectId to string for JSON serialization
        for result in results:
            if "_id" in result:
                result["_id"] = str(result["_id"])
            # Format datetime for display
            if "created_at" in result and isinstance(result["created_at"], datetime):
                result["created_at"] = result["created_at"].strftime("%Y-%m-%d %H:%M:%S")
        
        return results
    except Exception as e:
        print(f"Error getting comments: {e}", file=sys.stderr)
        return []

# Saved queries for future use
def save_query(query_data: dict):
    try:
        collection = get_saved_queries_collection()
        if collection is None:
            print("Failed to get saved_queries collection", file=sys.stderr)
            return {"success": False, "error": "Database connection error"}
            
        query_data["created_at"] = datetime.utcnow()
        
        result = collection.insert_one(query_data)
        if result is None or getattr(result, "inserted_id", None) is None:
            return {"success": False, "error": "Failed to save query"}
            
        inserted_id = getattr(result, "inserted_id", "unknown_id")
        return {"success": True, "id": str(inserted_id)}
    except Exception as e:
        print(f"Error saving query: {e}", file=sys.stderr)
        return {"success": False, "error": str(e)}

def get_saved_queries(user_id: str = None):
    try:
        collection = get_saved_queries_collection()
        if collection is None:
            print("Failed to get saved_queries collection", file=sys.stderr)
            return []
            
        query = {}
        if user_id:
            query["user_id"] = user_id
        
        cursor = collection.find(query)
        if hasattr(cursor, "sort"):
            cursor = cursor.sort("created_at", -1)
        
        results = list(cursor)
        
        # Convert ObjectId to string for JSON serialization
        for result in results:
            if "_id" in result:
                result["_id"] = str(result["_id"])
        
        return results
    except Exception as e:
        print(f"Error getting saved queries: {e}", file=sys.stderr)
        return []