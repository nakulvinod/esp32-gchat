import os
import threading
import time
from datetime import datetime, timezone, timedelta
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
IST = timezone(timedelta(hours=5, minutes=30))

app = Flask(__name__)
recent_messages = [
    {"time": "--:--", "user": "System", "text": "Waiting for Chat msg..."}
]
state_lock = threading.Lock()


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


def format_msg_time(create_time_str: str) -> str:
    if not create_time_str:
        return datetime.now(IST).strftime("%H:%M")
    try:
        dt = datetime.fromisoformat(create_time_str.replace("Z", "+00:00"))
        return dt.astimezone(IST).strftime("%H:%M")
    except Exception:
        return datetime.now(IST).strftime("%H:%M")


def poll_google_chat(service):
    global recent_messages
    while True:
        try:
            res = (
                service.spaces()
                .messages()
                .list(parent=SPACE_NAME, pageSize=5, orderBy="createTime desc")
                .execute()
            )
            raw_messages = res.get("messages", [])
            if raw_messages:
                # Google Chat returns newest first when ordered by createTime desc;
                # reverse so they appear chronologically from oldest to newest.
                parsed = []
                for msg in reversed(raw_messages):
                    text = msg.get("text", "[Attachment]")
                    sender = msg.get("sender", {}).get("displayName", "User")
                    msg_time = format_msg_time(msg.get("createTime", ""))
                    parsed.append({
                        "time": msg_time,
                        "user": sender,
                        "text": text,
                    })
                with state_lock:
                    recent_messages = parsed[-5:]
        except Exception as e:
            print("Error fetching message:", e)
        time.sleep(5)


@app.route("/latest-message", methods=["GET"])
def get_latest_message():
    with state_lock:
        return jsonify({"messages": recent_messages})


if __name__ == "__main__":
    service = get_chat_service()
    threading.Thread(target=poll_google_chat, args=(service,), daemon=True).start()
    port = int(os.environ.get("PORT", 5050))
    app.run(host="0.0.0.0", port=port)