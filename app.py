import os
import re
import tempfile
from flask import Flask, render_template, request, jsonify
from youtube_transcript_api import YouTubeTranscriptApi, NoTranscriptFound, TranscriptsDisabled

app = Flask(__name__)


def extract_video_id(url: str) -> str | None:
    patterns = [
        r"(?:v=|\/)([0-9A-Za-z_-]{11}).*",
        r"(?:youtu\.be\/)([0-9A-Za-z_-]{11})",
        r"(?:embed\/)([0-9A-Za-z_-]{11})",
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


def get_transcript_from_subtitles(video_id: str) -> tuple[str, str]:
    transcript_list = YouTubeTranscriptApi.list_transcripts(video_id)

    # Prefer manual transcripts, fall back to auto-generated
    try:
        transcript = transcript_list.find_manually_created_transcript(
            ["es", "en", "en-US", "en-GB"]
        )
        source = "subtítulos manuales"
    except Exception:
        try:
            transcript = transcript_list.find_generated_transcript(
                ["es", "en", "en-US", "en-GB"]
            )
            source = "subtítulos automáticos"
        except Exception:
            # Take whatever is available and translate if needed
            transcript = transcript_list.find_generated_transcript(
                [t.language_code for t in transcript_list]
            )
            source = "subtítulos automáticos (traducidos)"

    entries = transcript.fetch()
    text = " ".join(entry.text for entry in entries)
    return text, source


def get_transcript_with_whisper(url: str) -> tuple[str, str]:
    import yt_dlp
    from faster_whisper import WhisperModel

    with tempfile.TemporaryDirectory() as tmpdir:
        audio_path = os.path.join(tmpdir, "audio")

        ydl_opts = {
            "format": "bestaudio/best",
            "outtmpl": audio_path,
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "128",
                }
            ],
            "quiet": True,
            "no_warnings": True,
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])

        mp3_path = audio_path + ".mp3"
        if not os.path.exists(mp3_path):
            raise FileNotFoundError("No se pudo descargar el audio del video.")

        model = WhisperModel("base", device="cpu", compute_type="int8")
        segments, _ = model.transcribe(mp3_path, beam_size=5)
        text = " ".join(segment.text.strip() for segment in segments)

    return text, "Whisper AI (transcripción de audio)"


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/transcribe", methods=["POST"])
def transcribe():
    data = request.get_json()
    url = (data or {}).get("url", "").strip()

    if not url:
        return jsonify({"error": "Por favor ingresa una URL de YouTube."}), 400

    video_id = extract_video_id(url)
    if not video_id:
        return jsonify({"error": "URL de YouTube no válida."}), 400

    # Try subtitles first (fast)
    try:
        text, source = get_transcript_from_subtitles(video_id)
        return jsonify({"transcript": text, "source": source, "video_id": video_id})
    except (NoTranscriptFound, TranscriptsDisabled):
        pass
    except Exception as e:
        # If it's a network/other error, report it
        if "youtube" not in str(e).lower() and "transcript" not in str(e).lower():
            return jsonify({"error": f"Error inesperado: {str(e)}"}), 500

    # Fall back to Whisper
    try:
        text, source = get_transcript_with_whisper(url)
        return jsonify({"transcript": text, "source": source, "video_id": video_id})
    except Exception as e:
        return jsonify({"error": f"Error al transcribir con Whisper: {str(e)}"}), 500


if __name__ == "__main__":
    app.run(debug=True, port=5000)
