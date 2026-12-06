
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
MAX_SIZE = 1000 * 1024 * 1024

st.title("🎬 ABZOL CLIP AI")
st.caption("AI Video Highlight Finder & Shorts Creator")

def save_uploaded_file(uploaded):
    if uploaded.size > MAX_SIZE:
        raise ValueError("File exceeds 1000 MB limit.")

    suffix = os.path.splitext(uploaded.name)[1] or ".mp4"
    temp = tempfile.NamedTemporaryFile(
        delete=False, suffix=suffix
    )
    temp.write(uploaded.getbuffer())
    temp.close()
    return temp.name


def download_media(url):
    parsed = urlparse(url)

    if parsed.scheme not in ("http", "https"):
        raise ValueError("Enter a valid HTTP or HTTPS URL.")

    response = requests.get(
        url,
        stream=True,
        timeout=60,
        headers={"User-Agent": "Mozilla/5.0"}
    )
    response.raise_for_status()

    content_type = response.headers.get(
        "Content-Type", ""
    ).lower()

    if not (
        content_type.startswith("video/")
        or content_type.startswith("audio/")
        or "octet-stream" in content_type
    ):
        raise ValueError(
            "This is not a direct media URL. "
            "Upload an authorized video or audio file instead."
        )

    suffix = os.path.splitext(parsed.path)[1].lower()

    if suffix not in (
        ".mp4", ".mov", ".avi", ".mkv",
        ".mp3", ".wav", ".m4a", ".webm"
    ):
        suffix = ".mp4"

    temp = tempfile.NamedTemporaryFile(
        delete=False, suffix=suffix
    )

    total = 0

    try:
        for chunk in response.iter_content(
            chunk_size=1024 * 1024
        ):
            if not chunk:
                continue

            total += len(chunk)

            if total > MAX_SIZE:
                raise ValueError(
                    "Media exceeds 1000 MB limit."
                )

            temp.write(chunk)

        temp.close()
        return temp.name

    except Exception:
        temp.close()
        if os.path.exists(temp.name):
            os.remove(temp.name)
        raise


def translate_text(text, target):
    chunks = [
        text[i:i + 4000]
        for i in range(0, len(text), 4000)
    ]

    translated = []

    for chunk in chunks:
        result = GoogleTranslator(
            source="auto",
            target=target
        ).translate(chunk)

        translated.append(result)

    return "\n".join(translated)


def make_shorts(video_path, duration, count, mute):
    cap = cv2.VideoCapture(video_path)

    if not cap.isOpened():
        raise ValueError("Could not open this video.")

    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)

    if fps <= 0 or total_frames <= 0:
        cap.release()
        raise ValueError("Invalid video file.")

    total_duration = total_frames / fps

    if total_duration <= 0:
        cap.release()
        raise ValueError("Invalid video duration.")

    sample_step = max(1, int(fps * 2))
    previous = None
    scenes = [0.0]
    frame_number = 0

    while True:
        ret, frame = cap.read()

        if not ret:
            break

        if frame_number % sample_step == 0:
            small = cv2.resize(frame, (160, 90))
            gray = cv2.cvtColor(
                small, cv2.COLOR_BGR2GRAY
            )

            if previous is not None:
                difference = cv2.absdiff(
                    gray, previous
                )
                score = difference.mean()

                if score > 22:
                    scenes.append(frame_number / fps)

            previous = gray

        frame_number += 1

    cap.release()
    scenes.append(total_duration)

    starts = sorted(set(scenes[:-1]))
    segments = []

    for start in starts:
        end = min(start + duration, total_duration)

        if end - start >= 3:
            segments.append((start, end))

        if len(segments) >= count:
            break

    if not segments:
        segments = [
            (0, min(duration, total_duration))
        ]

    output_dir = tempfile.mkdtemp(
        prefix="abzol_shorts_"
    )

    output_files = []

    for index, (start, end) in enumerate(
        segments, start=1
    ):
        output_path = os.path.join(
            output_dir,
            f"ABZOL_SHORT_{index}.mp4"
        )

        command = [
            FFMPEG_PATH,
            "-y",
            "-ss", str(start),
            "-i", video_path,
            "-t", str(end - start),
            "-vf",
            "scale=720:1280:force_original_aspect_ratio=decrease,"
            "pad=720:1280:(ow-iw)/2:(oh-ih)/2",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-crf", "23"
        ]

        if mute:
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

        if result.returncode != 0:
            raise RuntimeError(
                result.stderr[-1500:]
            )

        if os.path.exists(output_path):
            output_files.append(output_path)

    return output_files


@st.cache_resource
def load_whisper():
    return WhisperModel(
        "tiny",
        device="cpu",
        compute_type="int8"
    )


menu = st.radio(
    "Choose Tool",
    [
        "🎬 Video to Shorts",
        "🎙️ Voice to Text & Translation"
    ],
    horizontal=True
)


if menu == "🎬 Video to Shorts":

    st.header("🎬 Video to Shorts Creator")

    uploaded_video = st.file_uploader(
        "Upload Your Video",
        type=["mp4", "mov", "avi", "mkv"],
        key="shorts_upload"
    )

    video_url = st.text_input(
        "Or Paste Direct Video URL",
        key="shorts_url"
    )

    duration = st.slider(
        "Maximum Shorts Duration (seconds)",
        min_value=10,
        max_value=178,
        value=60
    )

    count = st.slider(
        "Maximum Shorts",
        min_value=1,
        max_value=20,
        value=5
    )

    mute = st.checkbox(
        "Mute Original Audio",
        value=False
    )

    if st.button("🚀 Create Shorts", type="primary"):

        video_path = None

        try:
            if uploaded_video is not None:
                video_path = save_uploaded_file(
                    uploaded_video
                )

            elif video_url.strip():
                with st.spinner("Downloading media..."):
                    video_path = download_media(
                        video_url.strip()
                    )

            else:
                st.warning(
                    "Please upload a video or enter a direct media URL."
                )

            if video_path:
                with st.spinner(
                    "Finding scenes and creating Shorts..."
                ):
                    clips = make_shorts(
                        video_path,
                        duration,
                        count,
                        mute
                    )

                st.success(
                    f"{len(clips)} Shorts created!"
                )

                for index, clip in enumerate(
                    clips, start=1
                ):
                    st.subheader(f"Short {index}")

                    st.video(clip)

                    with open(clip, "rb") as file:
                        st.download_button(
                            label=f"⬇️ Download Short {index}",
                            data=file.read(),
                            file_name=f"ABZOL_SHORT_{index}.mp4",
                            mime="video/mp4",
                            key=f"short_download_{index}"
                        )

        except Exception as error:
            st.error("Video processing failed.")
            st.caption(str(error))


elif menu == "🎙️ Voice to Text & Translation":

    st.header("🎙️ Voice to Text & Translation")

    uploaded_media = st.file_uploader(
        "Upload Video or Audio",
        type=[
            "mp4", "mov", "avi", "mkv",
            "mp3", "wav", "m4a", "webm"
        ],
        key="voice_upload"
    )

    media_url = st.text_input(
        "Or Paste Direct Video/Audio URL",
        key="voice_url"
    )

    language_options = {
        "Auto Detect": None,
        "Chinese": "zh",
        "Hindi": "hi",
        "English": "en",
        "Bengali": "bn"
    }

    selected_language = st.selectbox(
        "Speech Language",
        list(language_options.keys())
    )

    translation_options = {
        "Hindi": "hi",
        "Bengali": "bn",
        "English": "en"
    }

    target_language = st.selectbox(
        "Translate Into",
        list(translation_options.keys())
    )

    if st.button(
        "🎤 Convert Voice to Text",
        type="primary"
    ):

        media_path = None

        try:
            if uploaded_media is not None:
                media_path = save_uploaded_file(
                    uploaded_media
                )

            elif media_url.strip():
                with st.spinner("Downloading media..."):
                    media_path = download_media(
                        media_url.strip()
                    )

            else:
                st.warning(
                    "Please upload a file or enter a direct media URL."
                )

            if media_path:

                with st.spinner(
                    "Loading speech recognition model..."
                ):
                    model = load_whisper()

                with st.spinner(
                    "Processing voice..."
                ):
                    segments, info = model.transcribe(
                        media_path,
                        language=language_options[
                            selected_language
                        ],
                        vad_filter=True,
                        beam_size=1
                    )

                    transcript_parts = []

                    for segment in segments:
                        text_part = segment.text.strip()

                        if text_part:
                            transcript_parts.append(
                                text_part
                            )

                    transcript = "\n".join(
                        transcript_parts
                    )

                if not transcript:
                    st.warning(
                        "No clear speech was detected."
                    )

                else:
                    st.success(
                        "Voice transcription completed!"
                    )

                    st.subheader("Original Transcript")

                    st.text_area(
                        "Recognized Text",
                        transcript,
                        height=250
                    )

                    st.download_button(
                        "⬇️ Download Original Text",
                        data=transcript,
                        file_name="ABZOL_TRANSCRIPT.txt",
                        mime="text/plain"
                    )

                    with st.spinner("Translating text..."):
                        translated = translate_text(
                            transcript,
                            translation_options[
                                target_language
                            ]
                        )

                    st.subheader(
                        f"Translated Text ({target_language})"
                    )

                    st.text_area(
                        "Translation",
                        translated,
                        height=250
                    )

                    st.download_button(
                        "⬇️ Download Translation",
                        data=translated,
                        file_name="ABZOL_TRANSLATION.txt",
                        mime="text/plain"
                    )

        except Exception as error:
            st.error(
                "Voice processing failed. "
                "Try a smaller or clearer file."
            )
            st.caption(str(error))


st.divider()

st.caption(
    "ABZOL CLIP AI | Video Tools & Voice Translation"
        )
    
