// Korean TTS Interface JavaScript

class TTSInterface {
    constructor() {
        this.audioBlob = null;
        this.init();
    }

    init() {
        this.bindEvents();
        this.checkAPIStatus();
        this.loadVoicesAndEmotions();
        this.setupRangeControls();
    }

    bindEvents() {
        // Form submission
        document.getElementById('tts-form').addEventListener('submit', (e) => {
            e.preventDefault();
            this.generateSpeech();
        });

        // Character counter
        document.getElementById('text').addEventListener('input', this.updateCharCounter);

        // Emotion change updates speed/temperature
        document.getElementById('emotion').addEventListener('change', this.updateEmotionPresets.bind(this));
    }

    setupRangeControls() {
        // Speed control
        const speedRange = document.getElementById('speed');
        const speedValue = document.getElementById('speed-value');
        speedRange.addEventListener('input', () => {
            speedValue.textContent = speedRange.value;
        });

        // Temperature control
        const tempRange = document.getElementById('temperature');
        const tempValue = document.getElementById('temperature-value');
        tempRange.addEventListener('input', () => {
            tempValue.textContent = tempRange.value;
        });
    }

    updateCharCounter() {
        const text = document.getElementById('text').value;
        const counter = document.getElementById('char-count');
        counter.textContent = text.length;
        
        // Color coding
        if (text.length > 1800) {
            counter.className = 'text-warning';
        } else if (text.length > 1950) {
            counter.className = 'text-danger';
        } else {
            counter.className = '';
        }
    }

    async checkAPIStatus() {
        const indicator = document.getElementById('status-indicator');
        
        try {
            const response = await fetch('/api/health');
            const data = await response.json();
            
            if (response.ok && data.status === 'healthy') {
                indicator.innerHTML = `
                    <span class="badge status-healthy">
                        <i class="fas fa-check-circle me-1"></i>
                        API Ready (${data.tts_available ? 'TTS Available' : 'TTS Unavailable'})
                    </span>
                `;
            } else {
                throw new Error('API unhealthy');
            }
        } catch (error) {
            indicator.innerHTML = `
                <span class="badge status-unhealthy">
                    <i class="fas fa-exclamation-triangle me-1"></i>
                    API Unavailable
                </span>
            `;
            this.showError('TTS API is not available. Please check the server status.');
        }
    }

    async loadVoicesAndEmotions() {
        try {
            const response = await fetch('/api/voices');
            const data = await response.json();
            
            if (response.ok) {
                this.populateVoices(data.voices);
                this.populateEmotions(data.emotions);
            } else {
                throw new Error('Failed to load voices');
            }
        } catch (error) {
            console.error('Error loading voices:', error);
            this.showError('Failed to load voice options. Using defaults.');
            this.populateDefaultOptions();
        }
    }

    populateVoices(voices) {
        const select = document.getElementById('voice_id');
        select.innerHTML = '';
        
        voices.forEach(voice => {
            const option = document.createElement('option');
            option.value = voice.id;
            option.textContent = voice.desc;
            select.appendChild(option);
        });
        
        // Select first option as default
        if (voices.length > 0) {
            select.value = voices[0].id;
        }
    }

    populateEmotions(emotions) {
        const select = document.getElementById('emotion');
        select.innerHTML = '';
        
        Object.entries(emotions).forEach(([key, emotion]) => {
            const option = document.createElement('option');
            option.value = key;
            option.textContent = `${key.charAt(0).toUpperCase() + key.slice(1)} - ${emotion.description}`;
            option.dataset.speed = emotion.speed;
            option.dataset.temperature = emotion.temperature;
            select.appendChild(option);
        });
        
        // Select neutral as default
        select.value = 'neutral';
        this.updateEmotionPresets();
    }

    populateDefaultOptions() {
        // Default voices
        const voiceSelect = document.getElementById('voice_id');
        voiceSelect.innerHTML = `
            <option value="ko_female_base">Korean Female (Base)</option>
            <option value="ko_male_base">Korean Male (Base)</option>
        `;
        
        // Default emotions
        const emotionSelect = document.getElementById('emotion');
        emotionSelect.innerHTML = `
            <option value="neutral">Neutral - Natural, balanced tone</option>
            <option value="happy">Happy - Cheerful and upbeat</option>
            <option value="sad">Sad - Slow and melancholic</option>
            <option value="angry">Angry - Fast and intense</option>
        `;
    }

    updateEmotionPresets() {
        const emotionSelect = document.getElementById('emotion');
        const selectedOption = emotionSelect.selectedOptions[0];
        
        if (selectedOption && selectedOption.dataset.speed) {
            const speedRange = document.getElementById('speed');
            const tempRange = document.getElementById('temperature');
            
            speedRange.value = selectedOption.dataset.speed;
            tempRange.value = selectedOption.dataset.temperature;
            
            document.getElementById('speed-value').textContent = selectedOption.dataset.speed;
            document.getElementById('temperature-value').textContent = selectedOption.dataset.temperature;
        }
    }

    async generateSpeech() {
        const generateBtn = document.getElementById('generate-btn');
        const originalText = generateBtn.innerHTML;
        
        // Show loading state
        generateBtn.disabled = true;
        generateBtn.innerHTML = `
            <span class="spinner-border spinner-border-sm me-2" role="status"></span>
            Generating...
        `;
        
        // Hide previous results/errors
        this.hideResults();
        this.hideError();
        
        try {
            // Collect form data
            const formData = {
                text: document.getElementById('text').value.trim(),
                voice_id: document.getElementById('voice_id').value,
                emotion: document.getElementById('emotion').value,
                speed: parseFloat(document.getElementById('speed').value),
                temperature: parseFloat(document.getElementById('temperature').value)
            };
            
            // Validate
            if (!formData.text) {
                throw new Error('Please enter some text to convert.');
            }
            
            // Make API request
            const response = await fetch('/api/tts', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(formData)
            });
            
            if (response.ok) {
                // Get audio blob
                this.audioBlob = await response.blob();
                this.showResults();
            } else {
                const errorData = await response.json();
                throw new Error(errorData.error || 'TTS generation failed');
            }
            
        } catch (error) {
            console.error('TTS Error:', error);
            this.showError(error.message);
        } finally {
            // Restore button
            generateBtn.disabled = false;
            generateBtn.innerHTML = originalText;
        }
    }

    showResults() {
        if (!this.audioBlob) return;
        
        const resultsSection = document.getElementById('results-section');
        const audioPlayer = document.getElementById('audio-player');
        const downloadBtn = document.getElementById('download-btn');
        
        // Create audio URL
        const audioUrl = URL.createObjectURL(this.audioBlob);
        
        // Create audio element
        audioPlayer.innerHTML = `
            <audio controls class="w-100">
                <source src="${audioUrl}" type="audio/wav">
                Your browser does not support the audio element.
            </audio>
        `;
        
        // Setup download
        downloadBtn.onclick = () => {
            const a = document.createElement('a');
            a.href = audioUrl;
            a.download = 'korean_tts_speech.wav';
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
        };
        
        // Show results
        resultsSection.style.display = 'block';
        resultsSection.scrollIntoView({ behavior: 'smooth' });
    }

    hideResults() {
        document.getElementById('results-section').style.display = 'none';
    }

    showError(message) {
        const errorSection = document.getElementById('error-section');
        const errorMessage = document.getElementById('error-message');
        
        errorMessage.textContent = message;
        errorSection.style.display = 'block';
        errorSection.scrollIntoView({ behavior: 'smooth' });
    }

    hideError() {
        document.getElementById('error-section').style.display = 'none';
    }
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    new TTSInterface();
});

// Add some sample texts for demonstration
document.addEventListener('DOMContentLoaded', () => {
    const textArea = document.getElementById('text');
    const sampleTexts = [
        "안녕하세요! 한국어 음성 합성 서비스에 오신 것을 환영합니다.",
        "오늘 날씨가 정말 좋네요. 산책하기에 완벽한 하루입니다.",
        "기술의 발전으로 이제 컴퓨터도 자연스럽게 말할 수 있게 되었습니다.",
        "감정이 담긴 목소리로 여러분께 메시지를 전달해드리겠습니다."
    ];
    
    // Add sample text buttons (optional)
    if (textArea && sampleTexts.length > 0) {
        textArea.placeholder = `예시: ${sampleTexts[0]}`;
    }
});
