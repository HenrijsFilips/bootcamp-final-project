# app/mongo_client.py
import os
import sys
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError
import certifi
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Get MongoDB connection string from environment variable
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
DB_NAME = os.getenv("MONGO_DB_NAME", "covid19_analytics")

print(f"MongoDB URI: {MONGO_URI.replace('://', '://***:***@') if '@' in MONGO_URI else MONGO_URI}")
print(f"MongoDB Database: {DB_NAME}")

# Create MongoDB client
def get_mongo_client():
    try:
        client = MongoClient(
            MONGO_URI,
            serverSelectionTimeoutMS=5000,
            tls=True,
            tlsCAFile=certifi.where(),
        )
        # Validate connection
        client.admin.command('ismaster')
        print("MongoDB connection successful")
        return client
    except (ConnectionFailure, ServerSelectionTimeoutError) as e:
        print(f"MongoDB connection error: {e}", file=sys.stderr)
        # Don't raise exception here, let the application handle it
        return None
    except Exception as e:
        print(f"Unexpected MongoDB error: {e}", file=sys.stderr)
        return None

# Get database
def get_database():
    client = get_mongo_client()
    if client is not None:
        return client[DB_NAME]
    return None

# Fallback in-memory storage when MongoDB is not available
_memory_user_preferences = {}
_memory_comments = []
_memory_saved_queries = []

class InMemoryCollection:
    def __init__(self, name):
        self.name = name
        self.data = []
        if name == "user_preferences":
            self.data = _memory_user_preferences
        elif name == "comments":
            self.data = _memory_comments
        elif name == "saved_queries":
            self.data = _memory_saved_queries

    def update_one(self, filter_dict, update_dict, upsert=False):
        user_id = filter_dict.get("user_id")
        if not user_id:
            return None
            
        if user_id in self.data:
            # Update existing
            for key, value in update_dict.get("$set", {}).items():
                self.data[user_id][key] = value
        elif upsert:
            # Insert new
            self.data[user_id] = update_dict.get("$set", {})
        
        class Result:
            acknowledged = True
        return Result()
        
    def find_one(self, filter_dict):
        user_id = filter_dict.get("user_id")
        if user_id and user_id in self.data:
            result = self.data[user_id].copy()
            result["_id"] = f"memory_{user_id}"
            return result
        return None
        
    def insert_one(self, data):
        if isinstance(self.data, list):
            data["_id"] = f"memory_{len(self.data)}"
            self.data.append(data)
            
            class Result:
                @property
                def inserted_id(self):
                    return data["_id"]
            return Result()
        return None
        
    def find(self, query=None):
        class Cursor:
            def __init__(self, data):
                self.data = data
                
            def sort(self, field, direction):
                return self
                
            def limit(self, n):
                return self
                
            def __iter__(self):
                return iter(self.data)
                
        return Cursor(self.data)

# Example collections
def get_user_preferences_collection():
    db = get_database()
    if db is not None:
        return db.user_preferences
    print("Warning: Using in-memory storage for user_preferences")
    return InMemoryCollection("user_preferences")

def get_comments_collection():
    db = get_database()
    if db is not None:
        return db.comments
    print("Warning: Using in-memory storage for comments")
    return InMemoryCollection("comments")

def get_saved_queries_collection():
    db = get_database()
    if db is not None:
        return db.saved_queries
    print("Warning: Using in-memory storage for saved_queries")
    return InMemoryCollection("saved_queries")