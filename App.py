
import streamlit as st
import os
import re
import cv2
import tempfile
import subprocess
import requests
import zipfile
import imageio_ffmpeg

from urllib.parse import urlparse
from faster_whisper import WhisperModel
from deep_translator import GoogleTranslator

st.set_page_config(
    page_title="CLIPMASTER AI",
    page_icon="🎬",
    layout="wide"
)

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
MAX_SIZE = 1024 * 1024 * 1024

st.markdown("""
<style>
.stApp {
    background: #10111a;
    color: white;
}
.main-title {
    text-align: center;
    font-size: 42px;
    font-weight: 900;
    color: #8b7cff;
}
.sub-title {
    text-align: center;
    color: #bbbbcc;
}
div.stButton > button {
    background: #7657ff;
    color: white;
    border-radius: 12px;
    border: none;
    font-weight: bold;
    width: 100%;
}
</style>
""", unsafe_allow_html=True)

st.markdown(
    '<div class="main-title">🎬 CLIPMASTER AI</div>',
    unsafe_allow_html=True
)
st.markdown(
    '<div class="sub-title">AI Long Video to Shorts Creator</div>',
    unsafe_allow_html=True
)

st.divider()

st.subheader("📹 Select Your Video")

input_type = st.radio(
    "Video source",
    ["Upload Video", "Authorized Direct Video URL", "YouTube URL"]
)

video_file = None
video_path = None
temp_dir = tempfile.mkdtemp()

if input_type == "Upload Video":
    video_file = st.file_uploader(
        "Upload your video",
        type=["mp4", "mov", "avi", "mkv"]
    )

    if video_file:
        if video_file.size > MAX_SIZE:
            st.error("Maximum upload size is 1024 MB.")
            st.stop()

        video_path = os.path.join(temp_dir, "input.mp4")

        with open(video_path, "wb") as f:
            f.write(video_file.getbuffer())

elif input_type == "Authorized Direct Video URL":
    media_url = st.text_input(
        "Paste authorized direct video URL",
        placeholder="https://example.com/video.mp4"
    )

    if st.button("Load Video"):
        try:
            with requests.get(
                media_url,
                stream=True,
                timeout=(15, 60)
            ) as response:

                response.raise_for_status()

                content_type = response.headers.get(
                    "Content-Type", ""
                ).lower()

                if not content_type.startswith("video/"):
                    st.error("This is not a direct video URL.")
                    st.stop()

                length = int(
                    response.headers.get("Content-Length", 0)
                )

                if length > MAX_SIZE:
                    st.error("Video exceeds 1024 MB.")
                    st.stop()

                video_path = os.path.join(
                    temp_dir, "input.mp4"
                )

                total = 0

                progress = st.progress(0)

                with open(video_path, "wb") as f:
                    for chunk in response.iter_content(1024 * 1024):
                        if chunk:
                            total += len(chunk)

                            if total > MAX_SIZE:
                                raise ValueError(
                                    "Video exceeds 1024 MB."
                                )

                            f.write(chunk)

                            if length:
                                progress.progress(
                                    min(total / length, 1.0)
                                )

                st.session_state["video_path"] = video_path
                st.success("Video loaded successfully!")

        except Exception as e:
            st.error(f"Download failed: {e}")

    video_path = st.session_state.get("video_path")

else:
    youtube_url = st.text_input(
        "Paste your YouTube video URL",
        placeholder="https://www.youtube.com/watch?v=..."
    )

    st.info(
        "For your own YouTube videos, export the original video "
        "through YouTube Studio and upload it using Upload Video. "
        "This app does not download YouTube watch pages."
    )

st.divider()

st.subheader("⚙️ Shorts Settings")

col1, col2 = st.columns(2)

with col1:
    max_shorts = st.slider(
        "Maximum Shorts",
        1, 20, 5
    )

with col2:
    clip_duration = st.slider(
        "Maximum Clip Duration (seconds)",
        10, 178, 30
    )

language = st.selectbox(
    "Caption Language",
    ["English", "Hindi", "Bengali"]
)

language_codes = {
    "English": "en",
    "Hindi": "hi",
    "Bengali": "bn"
}

captions_on = st.checkbox(
    "Enable Automatic Captions",
    value=True
)

st.divider()


@st.cache_resource
def load_whisper():
    return WhisperModel(
        "small",
        device="cpu",
        compute_type="int8"
    )


def get_video_duration(path):
    command = [
        FFMPEG,
        "-i", path,
        "-f", "null",
        "-"
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True
    )

    text = result.stderr

    match = re.search(
        r"Duration: (\d+):(\d+):(\d+)\.(\d+)",
        text
    )

    if not match:
        raise ValueError("Could not read video duration.")

    h, m, s, ms = map(int, match.groups())

    return h * 3600 + m * 60 + s + ms / 100


def timestamp(seconds):
    milliseconds = int(seconds * 1000)

    hours = milliseconds // 3600000
    milliseconds %= 3600000

    minutes = milliseconds // 60000
    milliseconds %= 60000

    secs = milliseconds // 1000
    milliseconds %= 1000

    return (
        f"{hours:02}:"
        f"{minutes:02}:"
        f"{secs:02},"
        f"{milliseconds:03}"
    )


def make_highlights(segments, duration, clip_length, limit):
    candidates = []

    for segment in segments:
        start = max(
            0,
            segment.start - clip_length * 0.35
        )

        end = min(
            duration,
            start + clip_length
        )

        if end - start < 5:
            continue

        text = segment.text.strip()

        if not text:
            continue

        score = (
            min(len(text.split()), 40)
            + (end - start) * 0.2
        )

        candidates.append({
            "start": start,
            "end": end,
            "score": score
        })

    candidates.sort(
        key=lambda x: x["score"],
        reverse=True
    )

    selected = []

    for item in candidates:
        overlap = False

        for old in selected:
            if (
                item["start"] < old["end"]
                and item["end"] > old["start"]
            ):
                overlap = True
                break

        if not overlap:
            selected.append(item)

        if len(selected) >= limit:
            break

    return sorted(
        selected,
        key=lambda x: x["start"]
    )


def translate_text(text, target):
    try:
        return GoogleTranslator(
            source="auto",
            target=target
        ).translate(text)
    except Exception:
        return text


def create_clip(
    video,
    output,
    start,
    end,
    captions,
    clip_number
):
    duration = end - start

    srt_path = os.path.join(
        temp_dir,
        f"captions_{clip_number}.srt"
    )

    with open(
        srt_path,
        "w",
        encoding="utf-8"
    ) as f:

        counter = 1

        for seg in captions:
            if seg.end <= start or seg.start >= end:
                continue

            local_start = max(
                0,
                seg.start - start
            )

            local_end = min(
                duration,
                seg.end - start
            )

            text = seg.text.strip()

            if language != "English":
                text = translate_text(
                    text,
                    language_codes[language]
                )

            f.write(
                f"{counter}\n"
                f"{timestamp(local_start)} --> "
                f"{timestamp(local_end)}\n"
                f"{text}\n\n"
            )

            counter += 1

    filters = (
        "scale=1080:1920:force_original_aspect_ratio=increase,"
        "crop=1080:1920"
    )

    if captions_on:
        escaped = srt_path.replace("\\", "/").replace(":", r"\:")
        filters += (
            f",subtitles='{escaped}':"
            "force_style='FontSize=20,"
            "PrimaryColour=&H00FFFFFF,"
            "OutlineColour=&H00000000,"
            "Outline=2,Alignment=2'"
        )

    command = [
        FFMPEG,
        "-y",
        "-ss", str(start),
        "-i", video,
        "-t", str(duration),
        "-vf", filters,
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "23",
        "-c:a", "aac",
        "-b:a", "128k",
        "-movflags", "+faststart",
        output
    ]

    subprocess.run(
        command,
        check=True,
        capture_output=True
    )


if st.button(
    "🚀 GENERATE MY SHORTS",
    type="primary"
):

    if not video_path or not os.path.exists(video_path):
        st.error("Please upload a video first.")

    else:
        try:
            with st.spinner(
                "Loading AI transcription model..."
            ):
                model = load_whisper()

            progress = st.progress(0)

            status = st.empty()

            status.write("Analyzing video and audio...")

            duration = get_video_duration(video_path)

            progress.progress(10)

            status.write("AI is detecting spoken highlights...")

            segments, info = model.transcribe(
                video_path,
                beam_size=3,
                vad_filter=True
            )

            segments = list(segments)

            if not segments:
                st.error(
                    "No clear speech detected in this video."
                )
                st.stop()

            progress.progress(45)

            status.write("Selecting highlight moments...")

            highlights = make_highlights(
                segments,
                duration,
                clip_duration,
                max_shorts
            )

            if not highlights:
                st.error("No suitable highlights found.")
                st.stop()

            output_folder = os.path.join(
                temp_dir,
                "shorts"
            )

            os.makedirs(
                output_folder,
                exist_ok=True
            )

            completed = []

            for index, clip in enumerate(highlights):

                status.write(
                    f"Creating Short {index + 1} "
                    f"of {len(highlights)}..."
                )

                output = os.path.join(
                    output_folder,
                    f"ClipMaster_Short_{index + 1}.mp4"
                )

                create_clip(
                    video_path,
                    output,
                    clip["start"],
                    clip["end"],
                    segments,
                    index + 1
                )

                completed.append(output)

                progress.progress(
                    45 + int(
                        50 * (index + 1) / len(highlights)
                    )
                )

            zip_path = os.path.join(
                temp_dir,
                "CLIPMASTER_AI_SHORTS.zip"
            )

            with zipfile.ZipFile(
                zip_path,
                "w",
                zipfile.ZIP_DEFLATED
            ) as archive:

                for file in completed:
                    archive.write(
                        file,
                        os.path.basename(file)
                    )

            progress.progress(100)

            status.success(
                "Your Shorts are ready!"
            )

            st.session_state["completed"] = completed
            st.session_state["zip_path"] = zip_path

        except Exception as e:
            st.error(
                f"Processing failed: {e}"
            )


if "completed" in st.session_state:

    st.divider()

    st.subheader("🎉 Your Generated Shorts")

    for index, clip in enumerate(
        st.session_state["completed"]
    ):

        st.video(clip)

        with open(clip, "rb") as f:
            st.download_button(
                f"Download Short {index + 1}",
                data=f.read(),
                file_name=f"CLIPMASTER_SHORT_{index + 1}.mp4",
                mime="video/mp4",
                key=f"download_{index}"
            )

    with open(
        st.session_state["zip_path"],
        "rb"
    ) as f:

        st.download_button(
            "📦 DOWNLOAD ALL SHORTS (ZIP)",
            data=f.read(),
            file_name="CLIPMASTER_AI_SHORTS.zip",
            mime="application/zip"
        )

st.divider()

st.caption(
    "CLIPMASTER AI | Version 1.0 | "
    "AI Video Shorts Creator"
)
