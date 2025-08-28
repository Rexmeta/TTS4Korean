"""
Korean TTS API with emotional expression using Coqui XTTS-v2
"""
from fastapi import FastAPI, HTTPException, Header
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import os
import io
import json
import hashlib
import soundfile as sf
import torch
from typing import Optional
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Try to import TTS, handle gracefully if not available
try:
    from TTS.api import TTS
    TTS_AVAILABLE = True
    logger.info("TTS library loaded successfully")
except ImportError as e:
    TTS_AVAILABLE = False
    TTS = None
    logger.warning(f"TTS library not available, running in demo mode: {e}")

# Configuration
API_KEY = os.getenv("MY_TTS_API_KEY", "dev-key-12345")
CACHE_DIR = "./cache"
VOICES_DIR = "./voices"

# Create directories
os.makedirs(CACHE_DIR, exist_ok=True)
os.makedirs(VOICES_DIR, exist_ok=True)

# Initialize TTS model if available
device = "cuda" if torch.cuda.is_available() else "cpu"
tts_model = None

if TTS_AVAILABLE and TTS:
    try:
        MODEL_NAME = "tts_models/multilingual/multi-dataset/xtts_v2"
        logger.info(f"Loading TTS model: {MODEL_NAME} on device: {device}")
        tts_model = TTS(MODEL_NAME).to(device)
        logger.info("TTS model loaded successfully")
    except Exception as e:
        logger.error(f"Failed to load TTS model: {e}")
        tts_model = None
else:
    logger.info("Running in demo mode - TTS model will generate mock audio")

# Voice configurations
VOICES = [
    {"id": "ko_female_base", "desc": "Korean female (base)", "gender": "female"},
    {"id": "ko_male_base", "desc": "Korean male (base)", "gender": "male"},
    {"id": "ko_female_warm", "desc": "Korean female (warm)", "gender": "female"},
    {"id": "ko_male_deep", "desc": "Korean male (deep)", "gender": "male"},
]

# Emotion presets with speed and temperature configurations
EMOTIONS = {
    "neutral": {"speed": 1.0, "temperature": 0.7, "desc": "Natural, balanced tone"},
    "happy": {"speed": 1.02, "temperature": 0.9, "desc": "Cheerful and upbeat"},
    "sad": {"speed": 0.95, "temperature": 0.6, "desc": "Slow and melancholic"},
    "angry": {"speed": 1.05, "temperature": 0.95, "desc": "Fast and intense"},
    "excited": {"speed": 1.08, "temperature": 1.0, "desc": "Very energetic"},
    "calm": {"speed": 0.92, "temperature": 0.5, "desc": "Peaceful and steady"},
}

def get_cache_path(payload: dict) -> str:
    """Generate cache file path based on payload hash"""
    key = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    return os.path.join(CACHE_DIR, f"{key}.wav")

def validate_api_key(authorization: Optional[str]) -> bool:
    """Validate API key from Authorization header"""
    if not authorization:
        return False
    if not authorization.startswith("Bearer "):
        return False
    token = authorization.split(" ", 1)[1].strip()
    return token == API_KEY

# Initialize FastAPI app
app = FastAPI(
    title="Korean TTS API",
    description="Text-to-speech API with emotional expression using Coqui XTTS-v2",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def root():
    """API root endpoint"""
    return {
        "message": "Korean TTS API with Emotional Expression",
        "version": "1.0.0",
        "model": "XTTS-v2",
        "status": "ready" if tts_model else "model_not_loaded"
    }

@app.get("/voices")
def get_voices():
    """Get available voices and emotions"""
    return {
        "voices": VOICES,
        "emotions": {k: {"speed": v["speed"], "temperature": v["temperature"], "description": v["desc"]} 
                    for k, v in EMOTIONS.items()},
        "model_status": "loaded" if tts_model else "not_loaded"
    }

@app.get("/health")
def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "tts_available": TTS_AVAILABLE,
        "model_loaded": tts_model is not None,
        "device": device,
        "cache_dir": CACHE_DIR
    }

@app.post("/tts")
def text_to_speech(
    body: dict,
    authorization: Optional[str] = Header(None)
):
    """
    Convert text to speech with emotional expression
    
    Body parameters:
    - text: Text to convert (required, max 2000 characters)
    - voice_id: Voice identifier (optional, default: ko_female_base)
    - emotion: Emotion preset (optional, default: neutral)
    - speed: Speech speed multiplier (optional, overrides emotion preset)
    - temperature: Voice variation (optional, overrides emotion preset)
    - reference_wav: Path to reference audio for voice cloning (optional)
    """
    
    # Validate API key
    if not validate_api_key(authorization):
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing API key. Use 'Bearer YOUR_API_KEY' in Authorization header."
        )
    
    # Validate and extract parameters
    text = (body.get("text") or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Text is required and cannot be empty")
    
    if len(text) > 2000:
        raise HTTPException(status_code=413, detail="Text too long. Maximum 2000 characters allowed.")
    
    # Check if TTS model is available
    if not tts_model:
        raise HTTPException(
            status_code=503,
            detail="TTS model not available. Please check server logs for initialization errors."
        )
    
    voice_id = body.get("voice_id", "ko_female_base")
    emotion = body.get("emotion", "neutral")
    
    # Validate voice and emotion
    valid_voices = [v["id"] for v in VOICES]
    if voice_id not in valid_voices:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid voice_id. Available voices: {valid_voices}"
        )
    
    if emotion not in EMOTIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid emotion. Available emotions: {list(EMOTIONS.keys())}"
        )
    
    # Get emotion preset or use custom values
    emotion_preset = EMOTIONS[emotion]
    speed = float(body.get("speed", emotion_preset["speed"]))
    temperature = float(body.get("temperature", emotion_preset["temperature"]))
    
    # Validate ranges
    if not (0.5 <= speed <= 2.0):
        raise HTTPException(status_code=400, detail="Speed must be between 0.5 and 2.0")
    
    if not (0.1 <= temperature <= 1.5):
        raise HTTPException(status_code=400, detail="Temperature must be between 0.1 and 1.5")
    
    reference_wav = body.get("reference_wav")
    
    # Create payload for caching
    payload = {
        "text": text,
        "voice_id": voice_id,
        "emotion": emotion,
        "speed": speed,
        "temperature": temperature,
        "has_reference": bool(reference_wav)
    }
    
    # Check cache
    cache_path = get_cache_path(payload)
    if os.path.exists(cache_path):
        logger.info(f"Serving cached audio for text: {text[:50]}...")
        return StreamingResponse(
            open(cache_path, "rb"),
            media_type="audio/wav",
            headers={"Content-Disposition": "attachment; filename=speech.wav"}
        )
    
    try:
        if tts_model:
            # Generate speech using XTTS-v2
            logger.info(f"Generating speech for text: {text[:50]}... (voice: {voice_id}, emotion: {emotion})")
            
            # Prepare TTS parameters
            tts_kwargs = {
                "text": text,
                "language": "ko",  # Korean
                "speed": speed,
                "temperature": temperature
            }
            
            # Use voice cloning if reference audio provided
            if reference_wav and os.path.exists(reference_wav):
                tts_kwargs["speaker_wav"] = reference_wav
                logger.info(f"Using voice cloning with reference: {reference_wav}")
            else:
                # Use default speaker (you may need to adjust this based on available speakers)
                tts_kwargs["speaker"] = voice_id
            
            # Generate audio
            wav = tts_model.tts(**tts_kwargs)
            
            # Save to cache
            sf.write(cache_path, wav, 22050, subtype="PCM_16")
            logger.info(f"Audio generated and cached: {cache_path}")
        else:
            # Demo mode: Generate a simple tone as placeholder
            logger.info(f"Demo mode: Generating placeholder audio for text: {text[:50]}...")
            import numpy as np
            
            # Generate a simple tone based on text length and emotion
            duration = min(len(text) * 0.1, 10.0)  # Max 10 seconds
            sample_rate = 22050
            
            # Base frequency based on voice
            base_freq = 220 if "female" in voice_id else 150
            
            # Emotion adjustments
            if emotion == "happy":
                base_freq *= 1.2
            elif emotion == "sad":
                base_freq *= 0.8
            elif emotion == "angry":
                base_freq *= 1.1
            elif emotion == "excited":
                base_freq *= 1.3
            
            # Generate sine wave with some variation
            t = np.linspace(0, duration, int(sample_rate * duration))
            wav = 0.3 * np.sin(2 * np.pi * base_freq * t) * np.exp(-t / duration)
            
            # Add some variation for more natural sound
            wav += 0.1 * np.sin(2 * np.pi * base_freq * 1.5 * t)
            wav *= speed  # Apply speed to amplitude
            
            # Save to cache
            sf.write(cache_path, wav, sample_rate, subtype="PCM_16")
            logger.info(f"Demo audio generated and cached: {cache_path}")
        
        # Return audio file
        return StreamingResponse(
            open(cache_path, "rb"),
            media_type="audio/wav",
            headers={"Content-Disposition": "attachment; filename=speech.wav"}
        )
        
    except Exception as e:
        logger.error(f"TTS generation failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"TTS generation failed: {str(e)}"
        )

@app.delete("/cache")
def clear_cache(authorization: Optional[str] = Header(None)):
    """Clear the audio cache"""
    if not validate_api_key(authorization):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")
    
    try:
        import glob
        cache_files = glob.glob(os.path.join(CACHE_DIR, "*.wav"))
        for file_path in cache_files:
            os.remove(file_path)
        
        return {"message": f"Cleared {len(cache_files)} cached files"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to clear cache: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
