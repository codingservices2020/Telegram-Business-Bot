from datetime import datetime, timedelta, timezone
import os
import json
import firebase_admin
from firebase_admin import credentials, firestore
from dotenv import load_dotenv


# Load environment variables
load_dotenv()

# DB_FILE_NAME = "testing_database"  # Define the firebase database file
DB_FILE_NAME = "Reports_Data"  # Define the firebase database file

# Build the Firebase credentials dictionary dynamically
firebase_config = {
    "type": os.getenv("FIREBASE_TYPE"),
    "project_id": os.getenv("FIREBASE_PROJECT_ID"),
    "private_key_id": os.getenv("FIREBASE_PRIVATE_KEY_ID"),
    "private_key": os.getenv("FIREBASE_PRIVATE_KEY","").replace("\\n", "\n"),
    "client_email": os.getenv("FIREBASE_CLIENT_EMAIL"),
    "client_id": os.getenv("FIREBASE_CLIENT_ID"),
    "auth_uri": os.getenv("FIREBASE_AUTH_URI"),
    "token_uri": os.getenv("FIREBASE_TOKEN_URI"),
    "auth_provider_x509_cert_url": os.getenv("FIREBASE_AUTH_PROVIDER_CERT_URL"),
    "client_x509_cert_url": os.getenv("FIREBASE_CLIENT_CERT_URL"),
    "universe_domain": os.getenv("FIREBASE_UNIVERSE_DOMAIN"),
}

# Initialize Firebase app with loaded credentials
cred = credentials.Certificate(firebase_config)
firebase_admin.initialize_app(cred)

# Firestore database instance
db = firestore.client()


def save_report_links(user_id, amount, links, region="indian", paypal_order_id=None, paypal_approve_url=None, business_connection_id=None, files=None):
    """Save user subscription to Firestore (supports PayPal order ID for non-Indian users)"""
    doc_ref = db.collection(DB_FILE_NAME).document(str(user_id))

    data = {
        "amount": amount,
        "links": links,
        "files": files or [],
        "storage_provider": "telegram" if files else "legacy",
        "region": region,
    }

    if business_connection_id:
        data["business_connection_id"] = business_connection_id

    # 🔥 Store PayPal order ID only for non-Indian users
    if paypal_order_id:
        data["paypal_order_id"] = paypal_order_id

    if paypal_approve_url:
        data["paypal_approve_url"] = paypal_approve_url

    doc_ref.set(data, merge=True)


def load_report_links():
    """Load all subscriptions from Firestore, safely handling errors"""
    try:
        users_ref = db.collection(DB_FILE_NAME).stream()
        return {
            user.id: {
                "amount": user.to_dict().get("amount", "Unknown"),
                "links": user.to_dict().get("links", []),
                "files": user.to_dict().get("files", []),
                "region": user.to_dict().get("region", "Unknown"),
                "paypal_order_id": user.to_dict().get("paypal_order_id"),  # 🔥 NEW
                "paypal_approve_url": user.to_dict().get("paypal_approve_url"),
                "business_connection_id": user.to_dict().get("business_connection_id"),
            }
            for user in users_ref
        }
    except Exception as e:
        print(f"Firestore Error: {e}")
        return {}  # Return empty dict instead of crashing


def remove_report_links(user_id):
    """Remove expired subscriptions from Firestore"""
    users_ref = db.collection(DB_FILE_NAME).stream()
    for user in users_ref:
        if str(user_id) == user.id:
            db.collection(DB_FILE_NAME).document(user.id).delete()

###################################################################################

def save_user_data(user_id, name, username, business_chat_id=None, business_connection_id=None):
    doc_ref = db.collection("users").document(str(user_id))
    data = {
        "name": name,
        "username": username,
        "business_chat_id": business_chat_id,
        "business_connection_id": business_connection_id,
        "timestamp": datetime.now(timezone.utc)  # 🔥 Add timestamp
    }
    doc_ref.set(data, merge=True)



def load_user_data():
    """Load all user info from Firestore"""
    try:
        users_ref = db.collection("users").stream()
        return {
            user.id: {
                "name": user.to_dict().get("name", "Unknown"),
                "username": user.to_dict().get("username", "Unknown"),
                "business_chat_id": user.to_dict().get("business_chat_id"),
                "business_connection_id": user.to_dict().get("business_connection_id"),
                "timestamp": user.to_dict().get("timestamp")
            }
            for user in users_ref
        }
    except Exception as e:
        print(f"Firestore Error: {e}")
        return {}

def remove_user_data(user_id):
    """Remove expired subscriptions from Firestore"""
    users_ref = db.collection("users").stream()
    for user in users_ref:
        if str(user_id) == user.id:
            db.collection("users").document(user.id).delete()

def get_latest_users(limit=4):
    """Fetch the latest users sorted by timestamp"""
    try:
        users_ref = db.collection("users").order_by("timestamp", direction=firestore.Query.DESCENDING).limit(
            limit).stream()
        return [(user.id, user.to_dict().get("name", "Unknown")) for user in users_ref]
    except Exception as e:
        print(f"Firestore Error: {e}")
        return []


# Persistent topic mapping, separate from pending reports and user suggestions.
def _topic_ref(group_id, user_id):
    return db.collection("telegram_report_topics").document(f"{group_id}_{user_id}")

def load_customer_topic(group_id, user_id):
    snapshot = _topic_ref(group_id, user_id).get()
    return int(snapshot.to_dict()["topic_id"]) if snapshot.exists else None

def save_customer_topic(group_id, user_id, topic_id, name):
    _topic_ref(group_id, user_id).set({
        "group_id": int(group_id), "user_id": str(user_id),
        "topic_id": int(topic_id), "name": str(name),
        "created_at": firestore.SERVER_TIMESTAMP,
    })
