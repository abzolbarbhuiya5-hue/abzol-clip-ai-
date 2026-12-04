
import streamlit as st
import cv2
import tempfile
import os

st.set_page_config(
    page_title="ABZOL Clip AI",
    page_icon="🎬",
    layout="wide"
)

st.title("🎬 ABZOL CLIP AI")
st.caption("AI Video Highlight Finder & Shorts Creator")

st.divider()

st.header("📁 Upload Your Video")

video = st.file_uploader(
    "Choose a video",
    type=["mp4", "mov", "avi", "mkv"]
)

st.header("🌍 Video Translation")

language = st.selectbox(
    "Select translation language",
    ["Hindi", "Bengali", "English"]
)

cc = st.checkbox("Enable CC Subtitles", value=True)

if video:
    st.success("Video uploaded successfully!")

    st.video(video)

    st.write("Selected language:", language)
    st.write("CC Subtitles:", "ON" if cc else "OFF")

    if st.button("🔍 Find Best Moments"):
        suffix = os.path.splitext(video.name)[1]

        with tempfile.NamedTemporaryFile(
            delete=False, suffix=suffix
        ) as temp:
            temp.write(video.getvalue())
            video_path = temp.name

        cap = cv2.VideoCapture(video_path)

        previous = None
        moments = []
        frame_number = 0
        fps = cap.get(cv2.CAP_PROP_FPS) or 25

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            if frame_number % 15 == 0:
                small = cv2.resize(frame, (64, 64))
                gray = cv2.cvtColor(
                    small, cv2.COLOR_BGR2GRAY
                )

                if previous is not None:
                    difference = cv2.absdiff(
                        gray, previous
                    ).mean()

                    if difference > 35:
                        timestamp = frame_number / fps
                        moments.append(timestamp)

                previous = gray

            frame_number += 1

        cap.release()
        os.remove(video_path)

        st.subheader("🎯 Detected Scene Changes")

        if moments:
            for i, moment in enumerate(moments[:20]):
                st.write(
                    f"Scene {i+1}: {int(moment//60):02d}:{int(moment%60):02d}"
                )
        else:
            st.info("No major scene changes detected.")

        st.caption(
            "Scene detection is a first version, not yet AI viral-moment ranking."
        )

else:
    st.info("Upload a video to get started.")

st.divider()
st.caption("ABZOL CLIP AI | Version 0.1")
          
