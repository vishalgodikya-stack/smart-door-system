import os
import sys

import requests

API_URL = os.getenv("API_URL", "http://localhost:8000")


def simulate_alert(image_path: str):
    if not os.path.isfile(image_path):
        print(f"Image not found: {image_path}")
        return

    print(f"Simulating unauthorized person at the door using {image_path}...")
    try:
        filename = os.path.basename(image_path)
        mime_type = "image/png" if filename.lower().endswith(".png") else "image/jpeg"
        with open(image_path, "rb") as image_file:
            files = {"file": (filename, image_file, mime_type)}
            resp = requests.post(f"{API_URL}/alerts/from-camera", files=files, timeout=10)

        if resp.status_code == 200:
            print("Alert successfully sent to backend!")
            print("Check your Flutter app for the notification.")
        else:
            print(f"Failed to send alert. Status: {resp.status_code}")
    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python simulate_camera.py <path-to-image>")
        sys.exit(1)
    simulate_alert(sys.argv[1])
