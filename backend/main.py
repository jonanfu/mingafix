# backend/main.py (añadido endpoint GET /points)
import os, io, json
from datetime import datetime
from typing import Optional, List

from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware

import firebase_admin
from firebase_admin import credentials, storage, firestore

import asyncio
from aiokafka import AIOKafkaProducer
from dotenv import load_dotenv


# -----------------------
# Config
# -----------------------

load_dotenv()

FIREBASE_CRED_PATH = os.environ.get("FIREBASE_CREDENTIALS", "/app/firebase-service-account.json")
FIREBASE_STORAGE_BUCKET = os.environ.get("FIREBASE_STORAGE_BUCKET")
KAFKA_BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", "localhost:9092")
KAFKA_TOPIC = os.environ.get("KAFKA_TOPIC", "geo-photos")

if not FIREBASE_STORAGE_BUCKET:
    raise RuntimeError("Set FIREBASE_STORAGE_BUCKET env var")

# -----------------------
# Firebase
# -----------------------
if not firebase_admin._apps:
    cred = credentials.Certificate(FIREBASE_CRED_PATH)
    firebase_admin.initialize_app(cred, {
        "storageBucket": FIREBASE_STORAGE_BUCKET
    })

db = firestore.client()
bucket = storage.bucket()

# -----------------------
# FastAPI app
# -----------------------
app = FastAPI(title="GeoPhoto API")

# habilitar CORS para que Streamlit pueda llamar API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # en prod cambia por dominio específico
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

producer: Optional[AIOKafkaProducer] = None

class UploadResponse(BaseModel):
    doc_id: str
    storage_path: str
    public_url: Optional[str]
    timestamp: str

class Point(BaseModel):
    id: str
    lat: float
    lon: float
    user: Optional[str]
    description: Optional[str]
    public_url: Optional[str]
    timestamp: Optional[str]
    status: Optional[str]

@app.on_event("startup")
async def startup_event():
    global producer
    producer = AIOKafkaProducer(bootstrap_servers=KAFKA_BOOTSTRAP)
    await producer.start()
    print("Kafka producer started")

@app.on_event("shutdown")
async def shutdown_event():
    global producer
    if producer:
        await producer.stop()
        print("Kafka producer stopped")

@app.post("/upload", response_model=UploadResponse)
async def upload_point(
    lat: float = Form(...),
    lon: float = Form(...),
    user: Optional[str] = Form("anonymous"),
    description: Optional[str] = Form(""),
    file: UploadFile = File(...)
):
    if file.content_type.split("/")[0] != "image":
        raise HTTPException(status_code=400, detail="Se requiere un archivo de imagen")

    contents = await file.read()
    ts = datetime.utcnow().isoformat().replace(":", "-")
    filename = f"{user}_{ts}_{file.filename}"
    blob = bucket.blob(f"geo_photos/{filename}")

    blob.upload_from_string(contents, content_type=file.content_type)
    try:
        blob.make_public()
        public_url = blob.public_url
    except Exception:
        public_url = None

    doc_ref = db.collection("geo_photos").document()
    payload = {
        "lat": lat,
        "lon": lon,
        "user": user,
        "description": description,
        "storage_path": blob.name,
        "public_url": public_url,
        "timestamp": firestore.SERVER_TIMESTAMP,
        "status": "uploaded"
    }
    doc_ref.set(payload)

    event = {
        "doc_id": doc_ref.id,
        "lat": lat,
        "lon": lon,
        "user": user,
        "description": description,
        "storage_path": blob.name,
        "public_url": public_url,
        "timestamp": ts
    }
    if producer:
        await producer.send_and_wait(KAFKA_TOPIC, json.dumps(event).encode("utf-8"))

    return UploadResponse(
        doc_id=doc_ref.id,
        storage_path=blob.name,
        public_url=public_url,
        timestamp=ts
    )

@app.get("/points", response_model=List[Point])
async def list_points(limit: int = 100):
    docs = (
        db.collection("geo_photos")
        .order_by("timestamp", direction=firestore.Query.DESCENDING)
        .limit(limit)
        .stream()
    )
    points = []
    for d in docs:
        data = d.to_dict()
        ts = data.get("timestamp")
        if ts:
            try:
                ts_str = ts.strftime("%Y-%m-%d %H:%M:%S")
            except Exception:
                ts_str = str(ts)
        else:
            ts_str = None
        points.append(Point(
            id=d.id,
            lat=data.get("lat"),
            lon=data.get("lon"),
            user=data.get("user"),
            description=data.get("description"),
            public_url=data.get("public_url"),
            timestamp=ts_str,
            status=data.get("status")
        ))
    return points
