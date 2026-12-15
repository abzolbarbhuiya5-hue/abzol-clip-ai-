
import streamlit as st
import os
import re
import cv2
import tempfile
import subprocess
import zipfile
import imageio_ffmpeg

from faster_whisper import WhisperModel
from deep_translator import GoogleTranslator

st.set_page_config(
    page_title="CLIPMASTER AI",
    page_icon="🎬",
    layout="wide"
)

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

st.markdown("""
<style>
.stApp {
    background: #10111a;
    color: white;
}
.title {
    text-align: center;
    font-size: 42px;
    font-weight: 900;
    color: #967cff;
}
.subtitle {
    text-align: center;
    color: #aaaabb;
}
div.stButton > button {
    background: #7657ff;
    color: white;
    border-radius: 12px;
    font-weight: bold;
    width: 100%;
}
</style>
""", unsafe_allow_html=True)

st.markdown(
    '<div class="title">🎬 CLIPMASTER AI</div>',
    unsafe_allow_html=True
)
st.markdown(
    '<div class="subtitle">AI Long Video to Shorts Creator</div>',
    unsafe_allow_html=True
)

st.divider()

st.subheader("📁 Upload Your Video")

st.info(
    "Upload your own video or a video you have permission to edit. "
    "For YouTube videos, export your own original video through "
    "YouTube Studio first."
)

uploaded_file = st.file_uploader(
    "Choose video",
    type=["mp4", "mov", "avi", "mkv"]
)

if uploaded_file:
    size_mb = uploaded_file.size / (1024 * 1024)
    st.success(f"Video selected: {uploaded_file.name}")
    st.caption(f"File size: {size_mb:.2f} MB")

st.divider()

st.subheader("⚙️ Shorts Settings")

mode = st.radio(
    "Choose your mode",
    ["AUTO MODE", "MANUAL MODE"],
    horizontal=True
)

if mode == "AUTO MODE":
    st.success("AUTO MODE is ON")

    st.write(
        "AI will automatically choose the number and duration "
        "of Shorts based on your video."
    )

    max_shorts = 10
    clip_duration = 30

else:
    st.info("MANUAL MODE is ON")

    col1, col2 = st.columns(2)

    with col1:
        max_shorts = st.slider(
            "Number of Shorts",
            min_value=1,
            max_value=20,
            value=5
        )

    with col2:
        clip_duration = st.slider(
            "Maximum Short Duration (seconds)",
            min_value=10,
            max_value=178,
            value=30
        )

language = st.selectbox(
    "Caption Language",
    ["English", "Hindi", "Bengali"]
)

captions_on = st.checkbox(
    "Automatic Captions",
    value=True
)

st.divider()


@st.cache_resource
def load_model():
    return WhisperModel(
        "small",
        device="cpu",
        compute_type="int8"
    )


def get_duration(path):
    result = subprocess.run(
        [FFMPEG, "-i", path, "-f", "null", "-"],
        capture_output=True,
        text=True
    )

    match = re.search(
        r"Duration: (\d+):(\d+):(\d+)\.(\d+)",
        result.stderr
    )

    if not match:
        raise ValueError("Could not read video duration.")

    h, m, s, cs = map(int, match.groups())

    return h * 3600 + m * 60 + s + cs / 100


def time_srt(seconds):
    ms = int(seconds * 1000)

    h = ms // 3600000
    ms %= 3600000

    m = ms // 60000
    ms %= 60000

    s = ms // 1000
    ms %= 1000

    ms %= 1000

    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def translate(text, target):
    try:
        return GoogleTranslator(
            source="auto",
            target=target
        ).translate(text)
    except Exception:
        return text


def choose_highlights(segments, duration, clip_length, limit):
    candidates = []

    keywords = [
        "love", "sorry", "wow", "why", "but",
        "amazing", "happy", "sad", "really",
        "because", "important", "beautiful"
    ]

    for seg in segments:
        text = seg.text.strip()

        if not text:
            continue

        center = (seg.start + seg.end) / 2

        start = max(0, center - clip_length / 2)
        end = min(duration, start + clip_length)

        if end - start < 5:
            continue

        words = text.lower().split()

        score = (
            min(len(words), 35)
            + sum(3 for word in keywords if word in words)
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
        overlap = any(
            item["start"] < old["end"]
            and item["end"] > old["start"]
            for old in selected
        )

        if not overlap:
            selected.append(item)

        if len(selected) >= limit:
            break

    return sorted(
        selected,
        key=lambda x: x["start"]
    )


def make_srt(segments, start, end, target, path):
    count = 1

    with open(path, "w", encoding="utf-8") as f:

        for seg in segments:

            if seg.end <= start or seg.start >= end:
                continue

            local_start = max(0, seg.start - start)
            local_end = min(end - start, seg.end - start)

            text = seg.text.strip()

            if target != "en":
                text = translate(text, target)

            f.write(
                f"{count}\n"
                f"{time_srt(local_start)} --> "
                f"{time_srt(local_end)}\n"
                f"{text}\n\n"
            )

            count += 1


def create_clip(
    video,
    output,
    start,
    end,
    segments,
    number,
    target,
    add_captions,
    folder
):
    duration = end - start

    filters = (
        "scale=1080:1920:"
        "force_original_aspect_ratio=increase,"
        "crop=1080:1920"
    )

    if add_captions:
        srt = os.path.join(
            folder,
            f"caption_{number}.srt"
        )

        make_srt(
            segments,
            start,
            end,
            target,
            srt
        )

        escaped = (
            srt.replace("\\", "/")
            .replace(":", r"\:")
            .replace("'", r"\'")
        )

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

    if not uploaded_file:
        st.error("Please upload a video first.")

    else:

        folder = tempfile.mkdtemp()

        video_path = os.path.join(
            folder,
            "input_video.mp4"
        )

        try:
            status = st.empty()
            upload_progress = st.progress(0)

            status.write("Saving uploaded video...")

            data = uploaded_file.getbuffer()
            total = len(data)
            chunk_size = 1024 * 1024

            written = 0

            with open(video_path, "wb") as f:
                for position in range(0, total, chunk_size):
                    chunk = data[
                        position:position + chunk_size
                    ]

                    f.write(chunk)
                    written += len(chunk)

                    upload_progress.progress(
                        min(written / total, 1.0)
                    )

            status.success("Video ready for processing!")

            progress = st.progress(0)

            status.write("Reading video duration...")

            duration = get_duration(video_path)

            if mode == "AUTO MODE":
                clip_duration = (
                    45 if duration > 1800 else 30
                )

                max_shorts = min(
                    10,
                    max(1, int(duration / 120))
                )

                st.write(
                    f"AI settings: {max_shorts} Shorts, "
                    f"up to {clip_duration} seconds each."
                )

            progress.progress(5)

            status.write("Loading AI speech recognition...")

            model = load_model()

            progress.progress(10)

            status.write("Transcribing video...")

            segments, info = model.transcribe(
                video_path,
                beam_size=3,
                vad_filter=True
            )

            segments = list(segments)

            if not segments:
                st.error(
                    "No clear speech detected. "
                    "Try a video with spoken audio."
                )
                st.stop()

            progress.progress(45)

            status.write("Finding highlight moments...")

            highlights = choose_highlights(
                segments,
                duration,
                clip_duration,
                max_shorts
            )

            if not highlights:
                st.error("No suitable clips found.")
                st.stop()

            output_folder = os.path.join(
                folder,
                "shorts"
            )

            os.makedirs(
                output_folder,
                exist_ok=True
            )

            target = {
                "English": "en",
                "Hindi": "hi",
                "Bengali": "bn"
            }[language]

            clips = []

            for i, item in enumerate(highlights):

                status.write(
                    f"Creating Short {i + 1} "
                    f"of {len(highlights)}..."
                )

                output = os.path.join(
                    output_folder,
                    f"CLIPMASTER_SHORT_{i + 1}.mp4"
                )

                create_clip(
                    video_path,
                    output,
                    item["start"],
                    item["end"],
                    segments,
                    i + 1,
                    target,
                    captions_on,
                    folder
                )

                with open(output, "rb") as f:
                    clips.append({
                        "name": f"CLIPMASTER_SHORT_{i + 1}.mp4",
                        "data": f.read()
                    })

                progress.progress(
                    45 + int(
                        50 * (i + 1) / len(highlights)
                    )
                )

            zip_path = os.path.join(
                folder,
                "CLIPMASTER_ALL_SHORTS.zip"
            )

            with zipfile.ZipFile(
                zip_path,
                "w",
                zipfile.ZIP_DEFLATED
            ) as archive:

                for clip in clips:
                    archive.writestr(
                        clip["name"],
                        clip["data"]
                    )

            with open(zip_path, "rb") as f:
                zip_data = f.read()

            st.session_state["clips"] = clips
            st.session_state["zip_data"] = zip_data

            progress.progress(100)

            status.success(
                f"Completed! {len(clips)} Shorts created."
            )

        except Exception as e:
            st.error(f"Processing failed: {e}")


if "clips" in st.session_state:

    st.divider()

    st.subheader("🎉 Your Shorts Are Ready!")

    for clip in st.session_state["clips"]:

        st.write(clip["name"])

        st.video(clip["data"])

        st.download_button(
            "⬇️ Download Short",
            data=clip["data"],
            file_name=clip["name"],
            mime="video/mp4",
            key=clip["name"]
        )

    st.download_button(
        "📦 DOWNLOAD ALL SHORTS",
        data=st.session_state["zip_data"],
        file_name="CLIPMASTER_ALL_SHORTS.zip",
        mime="application/zip"
    )

st.divider()

st.caption(
    "CLIPMASTER AI | Version 2.0"
)
