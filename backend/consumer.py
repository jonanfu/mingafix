# backend/consumer.py
import os
import json
import asyncio
from aiokafka import AIOKafkaConsumer
import firebase_admin
from firebase_admin import credentials, firestore, storage
import os
from dotenv import load_dotenv

load_dotenv()

FIREBASE_CRED_PATH = os.environ.get("FIREBASE_CREDENTIALS", "../firebase-service-account.json")
FIREBASE_STORAGE_BUCKET = os.environ.get("FIREBASE_STORAGE_BUCKET")
KAFKA_BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", "localhost:9092")
KAFKA_TOPIC = os.environ.get("KAFKA_TOPIC", "geo-photos")
CONSUMER_GROUP = os.environ.get("KAFKA_CONSUMER_GROUP", "geo-photos-group")

if not FIREBASE_STORAGE_BUCKET:
    raise RuntimeError("Set FIREBASE_STORAGE_BUCKET env var")

if not firebase_admin._apps:
    cred = credentials.Certificate(FIREBASE_CRED_PATH)
    firebase_admin.initialize_app(cred, {
        "storageBucket": FIREBASE_STORAGE_BUCKET
    })

db = firestore.client()

async def consume():
    consumer = AIOKafkaConsumer(
        KAFKA_TOPIC,
        bootstrap_servers=KAFKA_BOOTSTRAP,
        group_id=CONSUMER_GROUP,
        auto_offset_reset="earliest"
    )
    await consumer.start()
    print("Consumer started, esperando mensajes...")
    try:
        async for msg in consumer:
            raw = msg.value
            try:
                data = json.loads(raw.decode("utf-8"))
            except Exception as e:
                print("Error parseando mensaje:", e)
                continue
            print("Evento recibido:", data)

            # ejemplo de procesamiento: marcar doc como 'processed' y añadir campos
            doc_id = data.get("doc_id")
            if not doc_id:
                continue
            doc_ref = db.collection("geo_photos").document(doc_id)

            # ejemplo: agregar campo 'processed_at' y 'quality' (dummy)
            doc_ref.update({
                "status": "processed",
                "processed_at": firestore.SERVER_TIMESTAMP,
                "processing_notes": "Evento procesado por consumer - ejemplo",
                "quality_score": 0.95
            })
            print(f"Documento {doc_id} actualizado en Firestore")
    finally:
        await consumer.stop()

if __name__ == "__main__":
    asyncio.run(consume())
