
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import os
import uuid
import shutil

app = FastAPI(title="CLIPMASTER AI Upload Server")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["POST"],
    allow_headers=["*"],
)

UPLOAD_DIR = "uploaded_videos"
MAX_SIZE = 1024 * 1024 * 1024

os.makedirs(UPLOAD_DIR, exist_ok=True)

@app.get("/")
def home():
    return {
        "status": "online",
        "app": "CLIPMASTER AI"
    }

@app.post("/upload")
async def upload_video(file: UploadFile = File(...)):

    allowed = (".mp4", ".mov", ".avi", ".mkv")

    if not file.filename.lower().endswith(allowed):
        raise HTTPException(
            status_code=400,
            detail="Unsupported video format"
        )

    filename = (
        str(uuid.uuid4()) +
        os.path.splitext(file.filename)[1].lower()
    )

    path = os.path.join(UPLOAD_DIR, filename)
    total = 0

    try:
        with open(path, "wb") as output:
            while True:
                chunk = await file.read(1024 * 1024)

                if not chunk:
                    break

                total += len(chunk)

                if total > MAX_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail="Maximum size is 1024 MB"
                    )

                output.write(chunk)

        return {
            "success": True,
            "filename": filename,
            "size_mb": round(total / (1024 * 1024), 2),
            "message": "Video uploaded successfully"
        }

    except Exception:
        if os.path.exists(path):
            os.remove(path)
        raise

    finally:
        await file.close()
                  
