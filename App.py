
import streamlit as st
import cv2
import os
import tempfile
import subprocess
import imageio_ffmpeg

st.set_page_config(
    page_title="ABZOL CLIP AI",
    page_icon="🎬",
    layout="wide"
)

FFMPEG_PATH = imageio_ffmpeg.get_ffmpeg_exe()

st.title("🎬 ABZOL CLIP AI")
st.caption("Automatic Long Video to Multiple Shorts")

st.divider()

st.header("📁 Upload Your Video")

video = st.file_uploader(
    "Choose your video",
    type=["mp4", "mov", "avi", "mkv"]
)

import re
import requests
from urllib.parse import urlparse

st.subheader("🔗 Paste Video URL")

video_url = st.text_input(
    "Enter Video Link",
    placeholder="Paste YouTube / Facebook / Douyin / RedNote URL"
)

if st.button("🔍 Check Video URL"):

    if not video_url.strip():
        st.warning("⚠️ Please paste a video URL.")

    else:
        try:
            parsed = urlparse(video_url.strip())
            host = (parsed.hostname or "").lower()

            allowed_domains = [
                "youtube.com",
                "www.youtube.com",
                "youtu.be",
                "m.youtube.com",
                "facebook.com",
                "www.facebook.com",
                "fb.watch",
                "douyin.com",
                "www.douyin.com",
                "xiaohongshu.com",
                "www.xiaohongshu.com",
                "xhslink.com"
            ]

            valid_domain = any(
                host == domain or host.endswith("." + domain)
                for domain in allowed_domains
            )

            if parsed.scheme not in ["http", "https"] or not valid_domain:
                st.error("❌ This Link Is Not Supported")

            elif host in [
                "youtube.com", "www.youtube.com",
                "m.youtube.com", "youtu.be"
            ]:
                video_id = None

                if host == "youtu.be":
                    video_id = parsed.path.strip("/")
                else:
                    video_id = parsed.query and dict(
                        item.split("=", 1)
                        for item in parsed.query.split("&")
                        if "=" in item
                    ).get("v")

                if video_id and re.fullmatch(
                    r"[A-Za-z0-9_-]{11}", video_id
                ):
                    st.success("✅ YouTube URL format is valid.")
                    st.info(
                        "⚠️ YouTube video access and downloading "
                        "have not yet been verified."
                    )
                else:
                    st.error("❌ Invalid YouTube video link.")

            else:
                st.warning(
                    "⚠️ Link format is supported, but actual video "
                    "access is not verified yet."
                )

        except Exception:
            st.error("❌ Could not check this URL.")
                
if video:

    st.progress(100, text="Upload completed: 100%")
    st.success("✅ Video uploaded successfully!")

    file_size = len(video.getvalue()) / (1024 * 1024)
    st.write(f"📦 Video Size: {file_size:.2f} MB")

    st.video(video)

    st.divider()
    st.header("⚙️ Shorts Settings")

    clip_mode = "Auto"
    count_mode = "Auto"
    custom_duration = 30
    custom_count = 5

    with st.expander("Advanced Settings (Optional)"):

        clip_mode = st.selectbox(
            "Maximum Clip Duration",
            ["Auto", "Custom"]
        )

        if clip_mode == "Custom":
            custom_duration = st.slider(
                "Select Clip Duration (seconds)",
                1, 178, 30
            )

        count_mode = st.selectbox(
            "Number of Shorts",
            ["Auto", "Custom"]
        )

        if count_mode == "Custom":
            custom_count = st.slider(
                "Maximum Shorts",
                1, 20, 5
            )

    st.subheader("🔊 Audio Settings")

    mute_audio = st.checkbox(
        "🔇 Remove all original audio",
        value=False
    )

    st.checkbox(
        "🎵 Remove background music only (Coming Soon)",
        value=False,
        disabled=True
    )

    st.caption(
        "Background music separation will be added in a future update."
    )

    if st.button("🚀 Find Best Moments & Create Shorts"):

        with tempfile.TemporaryDirectory() as folder:

            extension = os.path.splitext(video.name)[1] or ".mp4"
            input_path = os.path.join(folder, "input" + extension)

            with open(input_path, "wb") as f:
                f.write(video.getbuffer())

            st.info("🔍 Reading video information...")

            cap = cv2.VideoCapture(input_path)

            fps = cap.get(cv2.CAP_PROP_FPS) or 25
            total_frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
            duration = total_frames / fps if fps else 0

            cap.release()

            if duration < 1:
                st.error("Video could not be read.")
                st.stop()

            st.write(
                f"🎞️ Video Duration: {duration / 60:.2f} minutes"
            )

            st.info("🔍 Analyzing video scenes...")

            cap = cv2.VideoCapture(input_path)

            moments = []
            previous = None
            current_time = 0

            progress = st.progress(
                0,
                text="Video Analysis: 0%"
            )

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
                    small,
                    cv2.COLOR_BGR2GRAY
                )

                if previous is not None:

                    difference = cv2.absdiff(
                        gray,
                        previous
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
                    text=f"Video Analysis: {percent}%"
                )

            cap.release()

            st.success("✅ Video analysis completed!")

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

                else:
                    if index + 1 < len(selected):
                        gap = selected[index + 1] - start
                        length = max(20, min(178, gap))
                    else:
                        length = 30

                length = min(
                    length,
                    duration - start
                )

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

                    st.write(
                        f"Start: {start:.1f} seconds"
                    )

                    st.write(
                        f"Duration: {length:.1f} seconds"
                    )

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
                st.warning(
                    "No Shorts could be created."
                )

            st.caption(
                "This version detects visual scene changes. "
                "It does not yet understand dialogue or identify true viral moments."
            )

else:

    st.info("Upload a video to get started.")

st.divider()
st.caption("ABZOL CLIP AI | Version 0.5")
            
