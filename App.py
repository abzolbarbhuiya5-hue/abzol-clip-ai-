
import streamlit as st
import cv2
import os
import tempfile
import subprocess
import imageio_ffmpeg
import requests
from urllib.parse import urlparse

st.set_page_config(
    page_title="ABZOL CLIP AI",
    page_icon="🎬",
    layout="wide"
)

FFMPEG_PATH = imageio_ffmpeg.get_ffmpeg_exe()
MAX_SIZE = 500 * 1024 * 1024

st.title("🎬 ABZOL CLIP AI")
st.caption("Upload or Direct Video URL to Shorts")

st.divider()

st.header("📁 Upload Video")

video = st.file_uploader(
    "Choose your video",
    type=["mp4", "mov", "avi", "mkv"]
)

st.divider()
st.header("🔗 Paste Video URL")

video_url = st.text_input(
    "Enter Direct Video URL",
    placeholder="Paste direct MP4 video URL here"
)

st.caption(
    "Direct public video-file links are supported. "
    "Social media page links may not work."
)

st.divider()

st.header("⚙️ Shorts Settings")

with st.expander("Advanced Settings (Optional)"):

    clip_mode = st.selectbox(
        "Clip Duration",
        ["Auto", "Custom"]
    )

    custom_duration = 30

    if clip_mode == "Custom":
        custom_duration = st.slider(
            "Duration (seconds)",
            1, 178, 30
        )

    count_mode = st.selectbox(
        "Number of Shorts",
        ["Auto", "Custom"]
    )

    custom_count = 5

    if count_mode == "Custom":
        custom_count = st.slider(
            "Maximum Shorts",
            1, 20, 5
        )

mute_audio = st.checkbox("🔇 Remove all original audio")

st.divider()

if st.button("🔍 Check URL and Create Shorts"):

    if not video and not video_url.strip():
        st.error("Please upload a video or paste a URL.")
        st.stop()

    with tempfile.TemporaryDirectory() as folder:

        input_path = os.path.join(folder, "input.mp4")

        if video:

            with open(input_path, "wb") as f:
                f.write(video.getbuffer())

            st.success("✅ Uploaded video selected!")

        else:

            try:
                parsed = urlparse(video_url.strip())

                if parsed.scheme not in ["http", "https"] or not parsed.hostname:
                    st.error("❌ Invalid video URL.")
                    st.stop()

                with st.spinner("Checking video access..."):

                    response = requests.get(
                        video_url.strip(),
                        stream=True,
                        timeout=(10, 30),
                        headers={
                            "User-Agent": "Mozilla/5.0"
                        }
                    )

                    if response.status_code != 200:
                        st.error(
                            f"❌ Video access failed: HTTP {response.status_code}"
                        )
                        st.stop()

                    content_type = response.headers.get(
                        "Content-Type", ""
                    ).lower()

                    content_length = int(
                        response.headers.get("Content-Length", 0)
                    )

                    allowed_types = [
                        "video/mp4",
                        "video/quicktime",
                        "video/x-msvideo",
                        "video/x-matroska"
                    ]

                    path = parsed.path.lower()

                    allowed_extensions = (
                        ".mp4", ".mov", ".avi", ".mkv"
                    )

                    is_video = (
                        content_type.startswith("video/")
                        or content_type in allowed_types
                        or path.endswith(allowed_extensions)
                    )

                    if not is_video:
                        st.error(
                            "❌ This URL is not a direct video file. "
                            "Website page links are not supported."
                        )
                        st.stop()

                    if content_length > MAX_SIZE:
                        st.error("❌ Video is larger than 500 MB.")
                        st.stop()

                    progress = st.progress(0)
                    downloaded = 0

                    with open(input_path, "wb") as f:

                        for chunk in response.iter_content(
                            chunk_size=1024 * 1024
                        ):

                            if not chunk:
                                continue

                            downloaded += len(chunk)

                            if downloaded > MAX_SIZE:
                                st.error(
                                    "❌ Video exceeds 500 MB limit."
                                )
                                st.stop()

                            f.write(chunk)

                            if content_length > 0:
                                percent = min(
                                    100,
                                    int(downloaded / content_length * 100)
                                )

                                progress.progress(
                                    percent,
                                    text=f"Downloading Video: {percent}%"
                                )

                    response.close()

                if os.path.getsize(input_path) == 0:
                    st.error("❌ Empty video file.")
                    st.stop()

                st.success("✅ Video URL accessed and file received!")

            except requests.exceptions.Timeout:
                st.error("❌ Video URL request timed out.")
                st.stop()

            except requests.exceptions.RequestException as e:
                st.error(f"❌ Video access error: {e}")
                st.stop()

            except Exception as e:
                st.error(f"❌ Error: {e}")
                st.stop()

        st.subheader("🎥 Video Preview")
        st.video(input_path)

        cap = cv2.VideoCapture(input_path)

        fps = cap.get(cv2.CAP_PROP_FPS) or 25
        total_frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
        duration = total_frames / fps if fps else 0

        cap.release()

        if duration < 1:
            st.error("Video could not be read.")
            st.stop()

        st.write(
            f"Video Duration: {duration / 60:.2f} minutes"
        )

        st.info("🔍 Analyzing video scenes...")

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

            percent = min(
                100,
                int(current_time / duration * 100)
            )

            progress.progress(
                percent,
                text=f"Analysis: {percent}%"
            )

        cap.release()

        selected = []

        for moment in moments:
            if not selected or moment - selected[-1] >= 10:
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
                folder,
                f"ABZOL_Short_{index + 1}.mp4"
            )

            command = [
                FFMPEG_PATH,
                "-y",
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

                    st.download_button(
                        f"⬇️ Download Clip {generated}",
                        f.read(),
                        file_name=f"ABZOL_Short_{generated}.mp4",
                        mime="video/mp4",
                        key=f"download_{generated}"
                    )

            else:
                st.warning(
                    f"Clip {index + 1} could not be created."
                )

        if generated:
            st.success(
                f"✅ {generated} Shorts created!"
            )
        else:
            st.warning("No Shorts could be created.")

        st.caption(
            "Scene-change detection only. "
            "AI dialogue and viral-moment detection are not included yet."
        )

else:
    st.info("Upload a video or paste a direct video URL.")

st.divider()
st.caption("ABZOL CLIP AI | Version 0.6")
