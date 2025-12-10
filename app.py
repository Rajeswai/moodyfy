import os
os.environ['SDL_AUDIODRIVER'] = 'directsound'  # Fix for Windows audio playback

from flask import Flask, render_template, request, jsonify, redirect
import cv2
import numpy as np
from deepface import DeepFace
import base64
import random
import speech_recognition as sr  #  Voice feature import
import webbrowser  # To open YouTube
from urllib.parse import quote_plus
from urllib.request import Request, urlopen
import re

# Initialize Flask app
app = Flask(__name__)

# 🎶 Folder mapping for each emotion
EMOTION_MUSIC = {
    'happy': 'static/music/happy/',
    'sad': 'static/music/sad/',
    'angry': 'static/music/angry/',
    'neutral': 'static/music/neutral/',
    'fear': 'static/music/neutral/',
    'surprise': 'static/music/happy/'
}

#  HOME PAGE
@app.route('/')
def index():
    return render_template('index.html')

#  PLAYER PAGE
@app.route('/player')
def player():
    return render_template('player.html')

#  OPTIONAL NAVBAR ROUTES
@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/product')
def product():
    return render_template('product.html')

@app.route('/contact')
def contact():
    return render_template('contact.html')

@app.route('/subscribe')
def subscribe():
    return render_template('subscribe.html')


# MOOD DETECTION API
@app.route('/detect_mood', methods=['POST'])
def detect_mood():
    try:
        # Get base64 image data from frontend
        image_data = request.json['image'].split(',')[1]
        nparr = np.frombuffer(base64.b64decode(image_data), np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        # Default emotion
        emotion = 'neutral'

        try:
            # Analyze emotion using DeepFace
            result = DeepFace.analyze(img, actions=['emotion'], enforce_detection=False)
            if isinstance(result, list):
                emotion = result[0]['dominant_emotion'].lower()
            else:
                emotion = result['dominant_emotion'].lower()
        except Exception as deepface_error:
            print(f"DeepFace failed: {deepface_error}")
            emotion = 'neutral'

        print(f" Detected Emotion → {emotion}")

        # Select appropriate music
        song_path = select_emotion_song(emotion)

        return jsonify({
            'status': 'success',
            'mood': emotion,
            'song': song_path
        })

    except Exception as e:
        print(f" Error detecting mood: {e}")
        return jsonify({'status': 'error', 'error': str(e)})


# 🎵 SELECT SONG BASED ON EMOTION
def select_emotion_song(emotion):
    try:
        folder = EMOTION_MUSIC.get(emotion, EMOTION_MUSIC['neutral'])
        abs_folder = os.path.join(app.root_path, folder)

        if not os.path.exists(abs_folder):
            print(f"Folder not found: {abs_folder}, falling back to neutral.")
            folder = EMOTION_MUSIC['neutral']
            abs_folder = os.path.join(app.root_path, folder)

        # Allowed formats
        allowed_exts = {'.mp3', '.wav', '.ogg', '.m4a', '.aac', '.flac'}
        files = []

        # Scan music directory recursively
        for root, _, filenames in os.walk(abs_folder):
            for name in filenames:
                if os.path.splitext(name)[1].lower() in allowed_exts:
                    files.append(os.path.join(root, name))

        # Debug
        print(f" Found files in {emotion}: {[os.path.basename(f) for f in files]}")

        if not files:
            print(f" No songs found in {emotion}, switching to neutral.")
            neutral_folder = EMOTION_MUSIC['neutral']
            neutral_abs_folder = os.path.join(app.root_path, neutral_folder)
            for root, _, filenames in os.walk(neutral_abs_folder):
                for name in filenames:
                    if os.path.splitext(name)[1].lower() in allowed_exts:
                        files.append(os.path.join(root, name))
            if not files:
                print(" No songs available in any folder!")
                return None

        # Pick a random song
        selected = random.choice(files)
        rel_path = os.path.relpath(selected, app.root_path).replace('\\', '/')
        song_url = '/' + rel_path
        print(f"🎶 Selected song for {emotion}: {song_url}")
        return song_url

    except Exception as e:
        print(f"🎧 Error selecting song: {e}")
        return None


def fetch_youtube_watch_url(query):
    """Return the first YouTube watch URL for the given search query."""
    try:
        search_query = quote_plus(query)
        search_url = f"https://www.youtube.com/results?search_query={search_query}"
        request = Request(
            search_url,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/127.0.0.0 Safari/537.36"
                )
            },
        )
        with urlopen(request, timeout=8) as response:
            html = response.read().decode("utf-8", errors="ignore")

        matches = re.findall(r"watch\?v=([-\w]{11})", html)
        seen = set()
        for video_id in matches:
            if video_id not in seen:
                seen.add(video_id)
                url = f"https://www.youtube.com/watch?v={video_id}&autoplay=1"
                print(f"📺 Matched YouTube video → {url}")
                return url
        print("🔍 No suitable YouTube video IDs found in the response.")
    except Exception as e:
        print(f" Failed to fetch YouTube URL: {e}")
    return None


def extract_video_id(watch_url):
    if not watch_url:
        return None
    match = re.search(r"v=([-\w]{11})", watch_url)
    if match:
        return match.group(1)
    return None


# 🎤 VOICE COMMAND FEATURE (Play YouTube song)
@app.route('/voice', methods=['GET'])
def voice_command():
    recognizer = sr.Recognizer()
    try:
        with sr.Microphone() as source:
            print("🎙️ Listening for voice input...")
            recognizer.adjust_for_ambient_noise(source)
            audio = recognizer.listen(source)
            text = recognizer.recognize_google(audio)
            print(f" You said: {text}")
            
            if "play" in text.lower():
                song_name = text.lower().replace("play", "").strip()
                if song_name:
                    youtube_url = fetch_youtube_watch_url(f"{song_name} song")
                    if youtube_url:
                        print(f"🎵 Opening YouTube for: {song_name}")
                        webbrowser.open(youtube_url)
                        return jsonify({'status': 'success', 'text': f'Playing {song_name} on YouTube 🎶'})
                    print(f" Could not find a playable YouTube link for: {song_name}")
                    return jsonify({'status': 'error', 'text': 'Could not find that song on YouTube.'})
                else:
                    return jsonify({'status': 'error', 'text': 'Please say a song name after "play".'})
            else:
                return jsonify({'status': 'error', 'text': 'Please start with "play" and a song name.'})

    except sr.UnknownValueError:
        return jsonify({'status': 'error', 'text': 'Could not understand audio'})
    except sr.RequestError:
        return jsonify({'status': 'error', 'text': 'Speech service error'})
    except Exception as e:
        return jsonify({'status': 'error', 'text': str(e)})


@app.route('/youtube_link')
def youtube_link():
    """Return a direct YouTube link for the requested song name."""
    song_name = request.args.get('song', '').strip()
    if not song_name:
        return jsonify({'status': 'error', 'text': 'Please provide a song name.'})

    youtube_url = fetch_youtube_watch_url(f"{song_name} song")
    if youtube_url:
        return jsonify({'status': 'success', 'url': youtube_url})

    return jsonify({'status': 'error', 'text': 'Could not find that song on YouTube.'})


# DIRECT YOUTUBE REDIRECT WITH AUTOPLAY
@app.route('/youtube_redirect')
def youtube_redirect():
    song_name = request.args.get('song', '').strip()
    if not song_name:
        return redirect('/')

    youtube_url = fetch_youtube_watch_url(f"{song_name} song")
    if youtube_url:
        return redirect(youtube_url)

    return redirect('/')


#  STOP MUSIC (frontend handles playback)
@app.route('/stop_music')
def stop_music():
    return jsonify({'status': 'stopped'})


#  Run Flask app
if __name__ == '__main__':
    app.run(debug=True, port=5000)
