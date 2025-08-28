# Overview

This project is a Korean Text-to-Speech (TTS) API service with emotional expression capabilities. It provides a web-based interface for generating natural-sounding Korean speech using the Coqui XTTS-v2 model. The system supports voice cloning, emotional expression control, and various speech parameters like speed and temperature. The architecture consists of a FastAPI backend for TTS processing and a Flask frontend for the web interface, designed to run as separate services that communicate via HTTP.

# User Preferences

Preferred communication style: Simple, everyday language.

# System Architecture

## Multi-Service Architecture
The application uses a dual-server architecture where two separate Python applications run concurrently:
- **TTS API Server**: FastAPI application on port 8000 handling speech generation
- **Web Interface Server**: Flask application on port 5000 serving the user interface

This separation allows for independent scaling and development of the core TTS functionality versus the web interface.

## Frontend Architecture
The frontend is built with Flask serving HTML templates with Bootstrap for styling and vanilla JavaScript for interactivity. The web interface acts as a proxy between users and the TTS API, providing:
- Real-time API status monitoring
- Voice selection and emotion controls
- Audio playback capabilities
- Responsive design with dark theme

## Backend TTS Processing
The core TTS functionality uses the Coqui XTTS-v2 model with the following features:
- **Voice Cloning**: Supports generating speech with custom voice characteristics
- **Emotional Expression**: Configurable emotion parameters for natural speech
- **Multi-language Support**: Designed for Korean but supports multiple languages
- **GPU Acceleration**: Automatically detects and uses CUDA when available

## Caching Strategy
The system implements file-based caching using SHA256 hashes of input parameters to avoid regenerating identical audio requests, improving performance and reducing computational load.

## Error Handling and Graceful Degradation
The application includes comprehensive error handling:
- Graceful fallback when TTS libraries are unavailable
- API health checks and status monitoring
- Request timeout handling for external API calls
- Comprehensive logging for debugging

## Security Considerations
Basic API security is implemented through:
- API key authentication for TTS endpoints
- Request validation and character limits
- CORS middleware for cross-origin requests
- Proxy fix middleware for proper header handling

# External Dependencies

## Core TTS Dependencies
- **Coqui TTS**: Primary text-to-speech engine with XTTS-v2 model
- **PyTorch**: Deep learning framework for model execution
- **SoundFile**: Audio file processing and format handling

## Web Framework Dependencies
- **FastAPI**: High-performance API framework for TTS endpoints
- **Flask**: Web application framework for user interface
- **Uvicorn**: ASGI server for running the FastAPI application

## Frontend Dependencies
- **Bootstrap**: CSS framework for responsive design
- **Font Awesome**: Icon library for user interface elements
- **JavaScript**: Client-side scripting for interactive features

## System Libraries
- **Requests**: HTTP client for API communication between services
- **Werkzeug**: WSGI utilities and middleware for Flask
- **Threading**: Python standard library for concurrent service execution

## Development and Deployment
- **Environment Variables**: Configuration management for API keys and settings
- **File System**: Local storage for audio caching and voice samples
- **CORS Middleware**: Cross-origin resource sharing for API access