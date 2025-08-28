"""
Web interface for Korean TTS API with integrated TTS functionality
"""
import os
import json
import hashlib
import tempfile
import logging
import numpy as np
import soundfile as sf
from flask import Flask, render_template, request, jsonify, send_file
from werkzeug.middleware.proxy_fix import ProxyFix

# Configure logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "tts-dev-secret-key")
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

# TTS Configuration
API_KEY = os.getenv("MY_TTS_API_KEY", "dev-key-12345")
CACHE_DIR = "./cache"
os.makedirs(CACHE_DIR, exist_ok=True)

# Try to import TTS library
try:
    from TTS.api import TTS
    import torch
    TTS_AVAILABLE = True
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tts_model = None
    try:
        MODEL_NAME = "tts_models/multilingual/multi-dataset/xtts_v2"
        logger.info(f"Loading TTS model: {MODEL_NAME} on device: {device}")
        tts_model = TTS(MODEL_NAME).to(device)
        logger.info("TTS model loaded successfully")
    except Exception as e:
        logger.error(f"Failed to load TTS model: {e}")
        tts_model = None
except ImportError as e:
    TTS_AVAILABLE = False
    tts_model = None
    logger.warning(f"TTS library not available, running in demo mode: {e}")

# Voice configurations
VOICES = [
    {"id": "ko_female_base", "desc": "Korean female (base)", "gender": "female"},
    {"id": "ko_male_base", "desc": "Korean male (base)", "gender": "male"},
    {"id": "ko_female_warm", "desc": "Korean female (warm)", "gender": "female"},
    {"id": "ko_male_deep", "desc": "Korean male (deep)", "gender": "male"},
]

# Emotion presets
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

def generate_demo_audio(text: str, voice_id: str, emotion: str, speed: float, temperature: float) -> str:
    """Generate demo audio when TTS is not available"""
    # Generate audio that sounds more like speech patterns
    duration = min(max(len(text) * 0.08, 2.0), 8.0)  # 2-8 seconds based on text length
    sample_rate = 22050
    
    # Base frequency based on voice (more realistic speech ranges)
    base_freq = 200 if "female" in voice_id else 120
    
    # Emotion adjustments
    if emotion == "happy":
        base_freq *= 1.15
    elif emotion == "sad":
        base_freq *= 0.85
    elif emotion == "angry":
        base_freq *= 1.1
    elif emotion == "excited":
        base_freq *= 1.25
    elif emotion == "calm":
        base_freq *= 0.95
    
    # Generate time array
    t = np.linspace(0, duration, int(sample_rate * duration))
    
    # Create speech-like pattern with multiple frequencies and amplitude modulation
    # Main tone
    wav = 0.4 * np.sin(2 * np.pi * base_freq * t)
    
    # Add harmonics for richer sound
    wav += 0.2 * np.sin(2 * np.pi * base_freq * 2 * t)
    wav += 0.1 * np.sin(2 * np.pi * base_freq * 3 * t)
    
    # Add speech-like modulation (amplitude and frequency variations)
    modulation_freq = 4 + speed  # Varies with speech speed
    amplitude_mod = 0.3 * np.sin(2 * np.pi * modulation_freq * t)
    wav = wav * (1 + amplitude_mod)
    
    # Add some frequency variation to simulate intonation
    freq_variation = base_freq * 0.1 * np.sin(2 * np.pi * 0.5 * t)
    wav += 0.15 * np.sin(2 * np.pi * (base_freq + freq_variation) * t)
    
    # Apply speed to the overall pattern
    if speed != 1.0:
        # Adjust the modulation frequency based on speed
        new_length = int(len(wav) / speed)
        if new_length > 0:
            wav = np.interp(np.linspace(0, len(wav)-1, new_length), np.arange(len(wav)), wav)
            t = np.linspace(0, duration/speed, new_length)
    
    # Apply envelope to avoid clicks
    envelope_len = int(0.1 * sample_rate)  # 0.1 second fade in/out
    envelope = np.ones_like(wav)
    envelope[:envelope_len] = np.linspace(0, 1, envelope_len)
    envelope[-envelope_len:] = np.linspace(1, 0, envelope_len)
    wav = wav * envelope
    
    # Normalize and ensure reasonable volume
    wav = wav / np.max(np.abs(wav)) * 0.7
    
    # Create temporary file
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
    sf.write(temp_file.name, wav, sample_rate, subtype="PCM_16")
    logger.info(f"Generated demo audio: {duration:.1f}s, max amplitude: {np.max(np.abs(wav)):.3f}")
    return temp_file.name

@app.route("/")
def index():
    """Main interface page"""
    return render_template("index.html")

@app.route("/api/voices")
def get_voices():
    """Get available voices and emotions"""
    return jsonify({
        "voices": VOICES,
        "emotions": {k: {"speed": v["speed"], "temperature": v["temperature"], "description": v["desc"]} 
                    for k, v in EMOTIONS.items()},
        "model_status": "loaded" if tts_model else "demo_mode"
    })

@app.route("/api/health")
def health_check():
    """Check TTS API health"""
    return jsonify({
        "status": "healthy",
        "tts_available": TTS_AVAILABLE,
        "model_loaded": tts_model is not None,
        "mode": "full" if tts_model else "demo",
        "cache_dir": CACHE_DIR
    })

@app.route("/api/tts", methods=["POST"])
def generate_speech():
    """Generate speech using integrated TTS"""
    try:
        # Get form data
        data = request.get_json()
        
        if not data or not data.get("text"):
            return jsonify({"error": "Text is required"}), 400
        
        # Validate and extract parameters
        text = data.get("text", "").strip()
        if len(text) > 2000:
            return jsonify({"error": "Text too long. Maximum 2000 characters allowed."}), 413
        
        voice_id = data.get("voice_id", "ko_female_base")
        emotion = data.get("emotion", "neutral")
        
        # Validate voice and emotion
        valid_voices = [v["id"] for v in VOICES]
        if voice_id not in valid_voices:
            return jsonify({"error": f"Invalid voice_id. Available voices: {valid_voices}"}), 400
        
        if emotion not in EMOTIONS:
            return jsonify({"error": f"Invalid emotion. Available emotions: {list(EMOTIONS.keys())}"}), 400
        
        # Get emotion preset or use custom values
        emotion_preset = EMOTIONS[emotion]
        speed = float(data.get("speed", emotion_preset["speed"]))
        temperature = float(data.get("temperature", emotion_preset["temperature"]))
        
        # Validate ranges
        if not (0.5 <= speed <= 2.0):
            return jsonify({"error": "Speed must be between 0.5 and 2.0"}), 400
        
        if not (0.1 <= temperature <= 1.5):
            return jsonify({"error": "Temperature must be between 0.1 and 1.5"}), 400
        
        # Create payload for caching
        payload = {
            "text": text,
            "voice_id": voice_id,
            "emotion": emotion,
            "speed": speed,
            "temperature": temperature
        }
        
        # Check cache
        cache_path = get_cache_path(payload)
        if os.path.exists(cache_path):
            logger.info(f"Serving cached audio for text: {text[:50]}...")
            return send_file(
                cache_path,
                mimetype="audio/wav",
                as_attachment=True,
                download_name="speech.wav"
            )
        
        if tts_model:
            # Generate speech using XTTS-v2
            logger.info(f"Generating speech for text: {text[:50]}... (voice: {voice_id}, emotion: {emotion})")
            
            # Prepare TTS parameters
            tts_kwargs = {
                "text": text,
                "language": "ko",  # Korean
                "speed": speed,
                "temperature": temperature,
                "speaker": voice_id
            }
            
            # Generate audio
            wav = tts_model.tts(**tts_kwargs)
            
            # Save to cache
            sf.write(cache_path, wav, 22050, subtype="PCM_16")
            logger.info(f"Audio generated and cached: {cache_path}")
            
            return send_file(
                cache_path,
                mimetype="audio/wav",
                as_attachment=True,
                download_name="speech.wav"
            )
        else:
            # Demo mode: Generate simple audio
            logger.info(f"Demo mode: Generating placeholder audio for text: {text[:50]}...")
            temp_file = generate_demo_audio(text, voice_id, emotion, speed, temperature)
            
            # Also save to cache
            import shutil
            shutil.copy2(temp_file, cache_path)
            
            return send_file(
                temp_file,
                mimetype="audio/wav",
                as_attachment=True,
                download_name="speech.wav"
            )
            
    except Exception as e:
        logger.error(f"TTS generation error: {e}")
        return jsonify({"error": f"TTS generation failed: {str(e)}"}), 500

@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Not found"}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({"error": "Internal server error"}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
