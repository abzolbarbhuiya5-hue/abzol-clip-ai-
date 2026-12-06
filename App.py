
import streamlit as st
import cv2
import os
import tempfile
import subprocess
import imageio_ffmpeg
import requests
from urllib.parse import urlparse
from faster_whisper import WhisperModel
from deep_translator import GoogleTranslator

st.set_page_config(
    page_title="ABZOL CLIP AI",
    page_icon="🎬",
    layout="wide"
)

FFMPEG_PATH = imageio_ffmpeg.get_ffmpeg_exe()
MAX_SIZE = 2000 * 1024 * 1024
max_upload_size=2000
st.title("🎬 ABZOL CLIP AI")
st.caption("Video Shorts Creator | Voice to Text | Translator")
st.divider()


def download_media(url, folder, allowed_kinds):
    parsed = urlparse(url.strip())

    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Invalid URL.")

    with requests.get(
        url.strip(),
        stream=True,
        timeout=(10, 30),
        headers={"User-Agent": "Mozilla/5.0"}
    ) as response:

        response.raise_for_status()

        content_type = response.headers.get(
            "Content-Type", ""
        ).split(";")[0].lower()

        ext = os.path.splitext(parsed.path)[1].lower()

        video_ext = [".mp4", ".mov", ".avi", ".mkv"]
        audio_ext = [".mp3", ".wav", ".m4a"]

        is_video = content_type.startswith("video/") or ext in video_ext
        is_audio = content_type.startswith("audio/") or ext in audio_ext

        if "application/octet-stream" in content_type:
            is_video = ext in video_ext
            is_audio = ext in audio_ext

        if not (
            ("video" in allowed_kinds and is_video)
            or ("audio" in allowed_kinds and is_audio)
        ):
            raise ValueError(
                "This is not a supported direct media URL. "
                "Upload the authorized video or audio file instead."
            )

        if not ext:
            ext = ".mp4" if is_video else ".mp3"

        output_path = os.path.join(folder, "downloaded" + ext)

        content_length = int(
            response.headers.get("Content-Length", 0)
        )

        if content_length > MAX_SIZE:
            raise ValueError("File exceeds 500 MB limit.")

        downloaded = 0
        progress = st.progress(0)

        with open(output_path, "wb") as f:
            for chunk in response.iter_content(1024 * 1024):
                if not chunk:
                    continue

                downloaded += len(chunk)

                if downloaded > MAX_SIZE:
                    raise ValueError("File exceeds 500 MB limit.")

                f.write(chunk)

                if content_length:
                    progress.progress(
                        min(100, int(downloaded / content_length * 100))
                    )

        progress.empty()

        if os.path.getsize(output_path) == 0:
            raise ValueError("Empty media file.")

        return output_path


def translate_text(text, target):
    translator = GoogleTranslator(source="auto", target=target)
    chunks = []

    while text:
        if len(text) <= 4000:
            chunks.append(text)
            break

        split_at = text.rfind(" ", 0, 4000)
        if split_at <= 0:
            split_at = 4000

        chunks.append(text[:split_at])
        text = text[split_at:].strip()

    results = [translator.translate(part) for part in chunks]
    return "\n".join(results)


# MAIN MENU

app_mode = st.radio(
    "Choose Your Tool",
    [
        "🎬 Video to Shorts",
        "🎙️ Voice to Text & Translation"
    ],
    horizontal=True
)

st.divider()


# =========================================
# VIDEO TO SHORTS
# =========================================

if app_mode == "🎬 Video to Shorts":

    st.header("🎬 Video to Shorts Creator")

    video = st.file_uploader(
        "Upload Your Video",
        type=["mp4", "mov", "avi", "mkv"],
        key="shorts_upload"
    )

    video_url = st.text_input(
        "Or Paste Direct Video URL",
        placeholder="Paste direct MP4 video URL",
        key="shorts_url"
    )

    st.caption(
        "Direct accessible video files are supported. "
        "Ordinary YouTube, Facebook and RedNote page links are not supported."
    )

    st.divider()
    st.subheader("⚙️ Shorts Settings")

    with st.expander("Advanced Settings"):

        clip_mode = st.selectbox(
            "Clip Duration",
            ["Auto", "Custom"]
        )

        custom_duration = 30

        if clip_mode == "Custom":
            custom_duration = st.slider(
                "Duration (seconds)", 1, 178, 30
            )

        count_mode = st.selectbox(
            "Number of Shorts",
            ["Auto", "Custom"]
        )

        custom_count = 5

        if count_mode == "Custom":
            custom_count = st.slider(
                "Maximum Shorts", 1, 20, 5
            )

    mute_audio = st.checkbox("🔇 Remove all original audio")

    if st.button("🚀 Create Shorts", type="primary"):

        if not video and not video_url.strip():
            st.error("Please upload a video or enter a URL.")
            st.stop()

        with tempfile.TemporaryDirectory() as folder:

            try:
                if video:
                    ext = os.path.splitext(video.name)[1] or ".mp4"
                    input_path = os.path.join(folder, "input" + ext)

                    with open(input_path, "wb") as f:
                        f.write(video.getbuffer())
                else:
                    input_path = download_media(
                        video_url, folder, ["video"]
                    )

                st.success("Video received!")
                st.subheader("🎥 Video Preview")
                st.video(input_path)

                cap = cv2.VideoCapture(input_path)
                fps = cap.get(cv2.CAP_PROP_FPS) or 25
                frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
                duration = frames / fps if fps else 0
                cap.release()

                if duration < 1:
                    st.error("Video could not be read.")
                    st.stop()

                st.write(
                    f"Video Duration: {duration / 60:.2f} minutes"
                )

                st.info("Analyzing video scenes...")

                cap = cv2.VideoCapture(input_path)
                moments = []
                previous = None
                current_time = 0
                progress = st.progress(0)

                while current_time < duration:

                    cap.set(
                        cv2.CAP_PROP_POS_MSEC,
                        current_time * 1000
                    )

                    ret, frame = cap.read()
                    if not ret:
                        break

                    small = cv2.resize(frame, (64, 64))
                    gray = cv2.cvtColor(
                        small, cv2.COLOR_BGR2GRAY
                    )

                    if previous is not None:
                        difference = cv2.absdiff(
                            gray, previous
                        ).mean()

                        if difference > 25:
                            moments.append(current_time)

                    previous = gray
                    current_time += 2

                    progress.progress(
                        min(100, int(current_time / duration * 100))
                    )

                cap.release()

                selected = []

                for moment in moments:
                    if (
                        not selected
                        or moment - selected[-1] >= 10
                    ):
                        selected.append(moment)

                if not selected:
                    selected = [0]

                if count_mode == "Custom":
                    selected = selected[:custom_count]
                else:
                    selected = selected[:10]

                st.subheader("🎯 Generated Shorts")
                generated = 0

                for index, start in enumerate(selected):

                    if clip_mode == "Custom":
                        length = custom_duration
                    elif index + 1 < len(selected):
                        gap = selected[index + 1] - start
                        length = max(20, min(178, gap))
                    else:
                        length = 30

                    length = min(length, duration - start)

                    if length < 1:
                        continue

                    output_path = os.path.join(
                        folder, f"ABZOL_Short_{index + 1}.mp4"
                    )

                    command = [
                        FFMPEG_PATH, "-y",
                        "-ss", str(start),
                        "-i", input_path,
                        "-t", str(length),
                        "-vf",
                        "scale=720:1280:force_original_aspect_ratio=decrease,"
                        "pad=720:1280:(ow-iw)/2:(oh-ih)/2",
                        "-c:v", "libx264",
                        "-preset", "ultrafast",
                        "-pix_fmt", "yuv420p"
                    ]

                    if mute_audio:
                        command += ["-an"]
                    else:
                        command += [
                            "-c:a", "aac",
                            "-b:a", "128k"
                        ]

                    command += [
                        "-movflags", "+faststart",
                        output_path
                    ]

                    result = subprocess.run(
                        command,
                        capture_output=True,
                        text=True
                    )

                    if (
                        result.returncode == 0
                        and os.path.exists(output_path)
                        and os.path.getsize(output_path) > 0
                    ):
                        generated += 1

                        st.divider()
                        st.subheader(f"🎬 Clip {generated}")
                        st.write(f"Start: {start:.1f} seconds")
                        st.write(f"Duration: {length:.1f} seconds")
                        st.video(output_path)

                        with open(output_path, "rb") as f:
                            clip_bytes = f.read()

                        st.download_button(
                            f"⬇️ Download Clip {generated}",
                            data=clip_bytes,
                            file_name=f"ABZOL_Short_{generated}.mp4",
                            mime="video/mp4",
                            key=f"short_{generated}"
                        )

                if generated:
                    st.success(f"✅ {generated} Shorts created!")
                else:
                    st.warning("No Shorts could be created.")

                st.caption(
                    "Scene-change detection only. "
                    "This version does not identify viral moments using semantic AI."
                )

            except Exception as e:
                st.error("Shorts processing failed.")
                st.caption(str(e))


# =========================================
# VOICE TO TEXT AND TRANSLATION
# =========================================

elif app_mode == "🎙️ Voice to Text & Translation":

    st.header("🎙️ Voice to Text AI")

    input_method = st.radio(
        "Choose Input Method",
        ["Video / Audio Upload", "Paste Direct Media URL"],
        horizontal=True
    )

    uploaded_media = None
    media_url = ""

    if input_method == "Video / Audio Upload":

        uploaded_media = st.file_uploader(
            "Upload Video or Audio",
            type=[
                "mp4", "mov", "avi", "mkv",
                "mp3", "wav", "m4a"
            ],
            key="voice_upload"
        )

    else:

        media_url = st.text_input(
            "Paste Direct Video / Audio URL",
            placeholder="Paste accessible media-file URL"
        )

        st.info(
            "Ordinary YouTube, Facebook and RedNote page links "
            "cannot be directly transcribed in this version."
        )

    st.divider()

    source_language = st.selectbox(
        "Original Voice Language",
        [
            "Auto Detect",
            "Chinese",
            "Hindi",
            "English",
            "Bengali"
        ]
    )

    output_language = st.selectbox(
        "Translate Text Into",
        [
            "No Translation",
            "Hindi",
            "Bengali",
            "English"
        ]
    )

    language_codes = {
        "Chinese": "zh",
        "Hindi": "hi",
        "English": "en",
        "Bengali": "bn"
    }

    translation_codes = {
        "Hindi": "hi",
        "Bengali": "bn",
        "English": "en"
    }

    if st.button(
        "🚀 Convert Voice to Text",
        type="primary",
        key="convert_voice"
    ):

        if not uploaded_media and not media_url.strip():
            st.error("Please upload a file or enter a URL.")
            st.stop()

        with tempfile.TemporaryDirectory() as folder:

            try:
                if uploaded_media:

                    ext = os.path.splitext(
                        uploaded_media.name
                    )[1] or ".mp4"

                    input_path = os.path.join(
                        folder, "voice_input" + ext
                    )

                    with open(input_path, "wb") as f:
                        f.write(uploaded_media.getbuffer())

                else:
                    input_path = download_media(
                        media_url,
                        folder,
                        ["video", "audio"]
                    )

                st.info("Loading Whisper speech recognition model...")

                model = WhisperModel(
                    "tiny",
                    device="cpu",
                    compute_type="int8"
                )

                selected_language = language_codes.get(
                    source_language
                )

                with st.spinner(
                    "Listening and converting voice to text..."
                ):

                    segments, info = model.transcribe(
                        input_path,
                        language=selected_language,
                        vad_filter=True,
                        beam_size=1
                    )

                    transcript_parts = []

                    for segment in segments:
                        transcript_parts.append(
                            segment.text.strip()
                        )

                    transcript = "\n".join(transcript_parts)

                if not transcript.strip():
                    st.warning("No speech was detected.")
                    st.stop()

                st.success("Voice converted to text!")

                st.write(
                    "**Detected Language:**",
                    info.language
                )

                st.subheader("📝 Original Transcript")

                st.text_area(
                    "Recognized Voice",
                    transcript,
                    height=250
                )

                st.download_button(
                    "⬇️ Download Original Text",
                    data=transcript,
                    file_name="ABZOL_transcript.txt",
                    mime="text/plain"
                )

                if output_language != "No Translation":

                    st.subheader("🌍 Translation")

                    with st.spinner("Translating text..."):
                        translated = translate_text(
                            transcript,
                            translation_codes[output_language]
                        )

                    st.text_area(
                        "Translated Text",
                        translated,
                        height=250
                    )

                    st.download_button(
                        "⬇️ Download Translation",
                        data=translated,
                        file_name="ABZOL_translation.txt",
                        mime="text/plain"
                    )

            except Exception as e:
                st.error(
                    "Voice processing failed. Try a smaller or clearer file."
                )
                st.caption(str(e))


st.divider()
st.caption("ABZOL CLIP AI | Shorts Creator + Voice to Text")
                
