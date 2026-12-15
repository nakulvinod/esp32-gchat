import os
import threading
import time
from flask import Flask, jsonify
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = [
    "https://www.googleapis.com/auth/chat.messages.readonly",
    "https://www.googleapis.com/auth/chat.spaces.readonly",
]
SPACE_NAME = "spaces/uKBbMiAAAAE"  # Replace with your actual Space ID

app = Flask(__name__)
latest_msg = {"sender": "System", "text": "Waiting for Chat msg..."}


def get_chat_service():
    creds = None
    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)
        with open("token.json", "w") as token:
            token.write(creds.to_json())
    return build("chat", "v1", credentials=creds)


def poll_google_chat(service):
    global latest_msg
    while True:
        try:
            res = (
                service.spaces()
                .messages()
                .list(parent=SPACE_NAME, pageSize=1, orderBy="createTime desc")
                .execute()
            )
            messages = res.get("messages", [])
            if messages:
                msg = messages[0]
                text = msg.get("text", "[Attachment]")
                sender = msg.get("sender", {}).get("displayName", "User")
                latest_msg = {"sender": sender, "text": text}
        except Exception as e:
            print("Error fetching message:", e)
        time.sleep(5)  # Check Google Chat every 5 seconds


@app.route("/latest-message", methods=["GET"])
def get_latest_message():
    return jsonify(latest_msg)


if __name__ == "__main__":
    service = get_chat_service()
    # Run the Google Chat poller in the background
    threading.Thread(target=poll_google_chat, args=(service,), daemon=True).start()
    # Serve the local endpoint for your ESP32
    app.run(host="0.0.0.0", port=5050)