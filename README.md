# 📷 Megafix App

Aplicación para subir, procesar y visualizar fotos geolocalizadas en un mapa interactivo.  

🔗 **Portafolio:** [https://portafolio-two-taupe.vercel.app/](https://portafolio-two-taupe.vercel.app/)

---

## 🚀 Flujo de la aplicación

![Flujo de la aplicación](assets/flow-diagram.png)

[Ver video del prototipo](https://youtu.be/_G2Q-nuuW0Q)

---

## ✨ Características
- Subida de fotos con ubicación mediante **Streamlit**.
- Backend en **FastAPI** con integración a **Firebase Storage** y **Firestore**.
- Comunicación de eventos a través de **Kafka**.
- Consumer que procesa y actualiza documentos en Firestore.
- Visualización de fotos en un **mapa interactivo** con **Folium**.
