#!/usr/bin/env python3
"""
Standalone script to run the TTS API server
"""
import uvicorn
from tts_api import app

if __name__ == "__main__":
    print("Starting Korean TTS API server on port 8000...")
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")