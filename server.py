# server.py
from flask import Flask, jsonify, request
from flask_cors import CORS
import os
import json
import threading
import time

app = Flask(__name__)
CORS(app)

DATA_FILE = "messages.json"
lock = threading.Lock()
MAX_MESSAGES = 1000  # храним не больше этого числа сообщений

default_data = {"messages": []}

def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default_data.copy()
    return default_data.copy()

def save_data(data):
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, DATA_FILE)

data = load_data()
# ensure structure
if "messages" not in data:
    data = {"messages": []}

def push_message(text):
    # текст должен быть строкой
    text = str(text)[:2000]  # ограничение длины
    ts = int(time.time() * 1000)  # миллисекунды
    msg = {"id": ts, "text": text, "ts": ts}
    with lock:
        data["messages"].append(msg)
        # тримим исторю
        if len(data["messages"]) > MAX_MESSAGES:
            data["messages"] = data["messages"][-MAX_MESSAGES:]
        try:
            save_data(data)
        except Exception as e:
            print("save error:", e)
    return msg

@app.get("/messages")
def get_messages():
    """
    GET /messages
    optional query param: ?since=TIMESTAMP_MS
    if since provided — вернем только сообщения с ts > since
    if не указан — вернем последние 200 сообщений
    """
    since = request.args.get("since", type=int)
    with lock:
        msgs = data.get("messages", [])
        if since:
            filtered = [m for m in msgs if m["ts"] > since]
            return jsonify({"messages": filtered})
        else:
            # return last N (например 200)
            return jsonify({"messages": msgs[-200:]})

@app.post("/messages")
def post_message():
    """
    POST /messages
    JSON body: { "text": "..." }
    returns added message
    """
    json_body = request.get_json(force=True, silent=True)
    if not json_body or "text" not in json_body:
        return jsonify({"error": "JSON body with 'text' required"}), 400
    text = json_body["text"]
    if not isinstance(text, str) or text.strip() == "":
        return jsonify({"error": "text must be non-empty string"}), 400
    msg = push_message(text)
    return jsonify(msg), 201

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    # in production use gunicorn: gunicorn server:app
    app.run(host="0.0.0.0", port=port)
