
import streamlit as st
import cv2
import os
import tempfile
import subprocess

st.set_page_config(
    page_title="ABZOL CLIP AI",
    page_icon="🎬",
    layout="wide"
)

st.title("🎬 ABZOL CLIP AI")
st.caption("Long Video to Multiple Shorts")

st.divider()

video = st.file_uploader(
    "Upload your video",
    type=["mp4", "mov", "avi", "mkv"]
)

if video:
    st.success("Video uploaded!")
    st.video(video)

    if st.button("🔍 Find Best Moments & Create Shorts"):

        with tempfile.TemporaryDirectory() as folder:
            input_path = os.path.join(folder, "input.mp4")

            with open(input_path, "wb") as f:
                f.write(video.getbuffer())

            cap = cv2.VideoCapture(input_path)
            fps = cap.get(cv2.CAP_PROP_FPS) or 25
            total_frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
            duration = total_frames / fps if fps else 0

            st.write(f"Video duration: {duration:.1f} seconds")

            moments = []
            previous = None
            frame_no = 0

            progress = st.progress(0)
            status = st.empty()

            while True:
                ret, frame = cap.read()
                if not ret:
                    break

                if frame_no % 30 == 0:
                    small = cv2.resize(frame, (64, 64))
                    gray = cv2.cvtColor(
                        small, cv2.COLOR_BGR2GRAY
                    )

                    if previous is not None:
                        difference = cv2.absdiff(
                            gray, previous
                        ).mean()

                        if difference > 25:
                            timestamp = frame_no / fps
                            moments.append(timestamp)

                    previous = gray

                frame_no += 1

                if total_frames:
                    progress.progress(
                        min(frame_no / total_frames, 1.0)
                    )

            cap.release()
            status.success("Video analysis finished!")

            # Keep moments separated
            selected = []
            for moment in moments:
                if not selected or moment - selected[-1] > 15:
                    selected.append(moment)

            if not selected:
                selected = [0]

            st.subheader("🎯 Generated Shorts")

            count = 0

            for start in selected[:10]:
                clip_length = min(30, duration - start)

                if clip_length < 1:
                    continue

                output_path = os.path.join(
                    folder, f"short_{count+1}.mp4"
                )

                result = subprocess.run(
                    [
                        
                         FFMPEG_PATH, "-y",
                        "-ss", str(start),
                        "-i", input_path,
                        "-t", str(clip_length),
                        "-vf",
                        "scale=720:1280:force_original_aspect_ratio=decrease,"
                        "pad=720:1280:(ow-iw)/2:(oh-ih)/2",
                        "-c:v", "libx264",
                        "-preset", "ultrafast",
                        "-c:a", "aac",
                        "-movflags", "+faststart",
                        output_path
                    ],
                    capture_output=True
                )

                if result.returncode == 0 and os.path.exists(output_path):
                    count += 1
                    st.write(f"Clip {count} — {start:.1f}s")
                    st.video(output_path)

                    with open(output_path, "rb") as f:
                        st.download_button(
                            f"⬇️ Download Clip {count}",
                            f.read(),
                            file_name=f"ABZOL_Short_{count}.mp4",
                            mime="video/mp4"
                        )

            if count == 0:
                st.warning("No clips could be created.")

            st.caption(
                "This version detects visual scene changes. "
                "It does not yet understand dialogue or rank true viral moments."
            )

else:
    st.info("Upload a video to get started.")

st.divider()
st.caption("ABZOL CLIP AI | Version 0.2")
                
