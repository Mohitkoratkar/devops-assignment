
import os
from flask import Flask, jsonify

app = Flask(__name__)

# Application configuration
APP_NAME = os.getenv("APP_NAME", "DevOps Assignment App")
PORT = int(os.getenv("PORT", "5000"))


# Home endpoint
@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "message": "Welcome to the DevOps Assignment!",
        "application": APP_NAME,
        "status": "running"
    })


# Health check endpoint
@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "status": "healthy"
    }), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT)
