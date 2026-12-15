import os
from pymongo import MongoClient  # type: ignore
import gridfs

client = MongoClient(os.environ.get("MONGO_URI", "mongodb://localhost:27017"))
db = client[os.environ.get("MONGO_DB_NAME", "ASCII_app")]

users = db["users"]
images = db["images"]

fs = gridfs.GridFS(db)

users.create_index("username", unique=True)
