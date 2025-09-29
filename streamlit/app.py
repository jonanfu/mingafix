import streamlit as st
import requests
import pandas as pd
import folium
from streamlit_folium import st_folium
import streamlit.components.v1 as components

API_URL = "http://localhost:8000"  # Ajusta si backend está en otro host/puerto

st.set_page_config(page_title="GeoPhoto App", layout="wide")
st.image("../assets/mingafix.jpg")

# -------------------
# Función para obtener geolocalización automáticamente
# -------------------
def auto_get_location():
    """Intenta obtener la ubicación del usuario automáticamente"""
    html_code = """
    <script>
    function autoGetLocation() {
        if (navigator.geolocation) {
            navigator.geolocation.getCurrentPosition(
                function(position) {
                    // Guardar en localStorage para que Streamlit pueda acceder
                    localStorage.setItem('user_lat', position.coords.latitude);
                    localStorage.setItem('user_lon', position.coords.longitude);
                    localStorage.setItem('location_obtained', 'true');
                },
                function(error) {
                    localStorage.setItem('location_error', 'true');
                    localStorage.setItem('location_obtained', 'false');
                },
                {
                    enableHighAccuracy: true,
                    timeout: 5000,
                    maximumAge: 300000
                }
            );
        }
    }
    
    // Ejecutar automáticamente
    autoGetLocation();
    </script>
    """
    
    components.html(html_code, height=0)

# -------------------
# Menú lateral
# -------------------
menu = st.sidebar.radio("Navegación", ["📤 Subir foto", "🗺️ Ver mapa"])

# -------------------
# Página 1: Subir foto
# -------------------
if menu == "📤 Subir foto":
    st.title("Subir nueva foto geolocalizada")

    # Inicializar coordenadas en session_state
    if "lat" not in st.session_state:
        st.session_state.lat = None
    if "lon" not in st.session_state:
        st.session_state.lon = None
    if "auto_location_attempted" not in st.session_state:
        st.session_state.auto_location_attempted = False

    # Intentar obtener ubicación automáticamente solo una vez
    if not st.session_state.auto_location_attempted:
        auto_get_location()
        st.session_state.auto_location_attempted = True

    # Botón para encontrar ubicación manualmente
    col1, col2 = st.columns([1, 3])
    
    with col1:
        if st.button("📍 Encontrar mi ubicación"):
            auto_get_location()
            st.rerun()

    with col2:
        if st.button("🧹 Limpiar ubicación"):
            st.session_state.lat = None
            st.session_state.lon = None
            st.rerun()

    st.subheader("Selecciona tu ubicación en el mapa")

    # Coordenadas por defecto (centro de Ecuador como ejemplo)
    default_lat, default_lon = 0.0, -78.0
    
    # Usar coordenadas actuales o por defecto
    current_lat = st.session_state.lat if st.session_state.lat is not None else default_lat
    current_lon = st.session_state.lon if st.session_state.lon is not None else default_lon
    
    # Crear mapa inicial con coordenadas actuales
    m = folium.Map(
        location=[current_lat, current_lon], 
        zoom_start=15 if st.session_state.lat is not None else 6
    )

    # Siempre agregar el marcador - se actualiza con cada interacción
    folium.Marker(
        [current_lat, current_lon],
        popup="Ubicación seleccionada" if st.session_state.lat is not None else "Ubicación por defecto",
        tooltip="Ubicación seleccionada" if st.session_state.lat is not None else "Haz clic para seleccionar",
        icon=folium.Icon(
            color="red" if st.session_state.lat is not None else "gray", 
            icon="map-marker"
        )
    ).add_to(m)

    # Renderizar mapa y capturar clics
    map_data = st_folium(
        m, 
        width=700, 
        height=400,
        returned_objects=["last_clicked"],
        key="upload_map"
    )

    # Actualizar coordenadas cuando el usuario hace clic en el mapa
    if map_data and map_data.get("last_clicked"):
        clicked_lat = map_data["last_clicked"]["lat"]
        clicked_lon = map_data["last_clicked"]["lng"]
        
        # Solo actualizar si las coordenadas son diferentes
        if (st.session_state.lat != clicked_lat or st.session_state.lon != clicked_lon):
            st.session_state.lat = clicked_lat
            st.session_state.lon = clicked_lon
            st.rerun()

    # Mostrar coordenadas actuales
    if st.session_state.lat is not None and st.session_state.lon is not None:
        st.success(f"📍 Ubicación seleccionada: {st.session_state.lat:.6f}, {st.session_state.lon:.6f}")
    else:
        st.warning("⚠️ Haz clic en el mapa para seleccionar una ubicación")

    # Formulario de subida
    st.subheader("📤 Subir imagen")
    with st.form("upload_form", clear_on_submit=True):
        user = st.text_input("Usuario", value="anon", help="Ingresa tu nombre de usuario")
        description = st.text_area("Categoria", help="Categoria de la  imagen")
        file = st.camera_input("📷 Tomar foto o seleccionar imagen", disabled=True)
        submitted = st.form_submit_button("🚀 Enviar reporte")

        if file:
            st.image(file)

        if submitted:
            if file is None:
                st.error("❌ Por favor selecciona una imagen")
            elif st.session_state.lat is None or st.session_state.lon is None:
                st.error("❌ Debes seleccionar una ubicación en el mapa")
            else:
                with st.spinner("Subiendo imagen..."):
                    files = {"file": (file.name, file.getvalue(), file.type)}
                    data = {
                        "user": user,
                        "description": description,
                        "lat": st.session_state.lat,
                        "lon": st.session_state.lon
                    }
                    
                    try:
                        resp = requests.post(f"{API_URL}/upload", files=files, data=data)
                        if resp.status_code == 200:
                            st.success("✅ Foto subida correctamente")
                            # Limpiar coordenadas después de subir exitosamente
                            st.session_state.lat = None
                            st.session_state.lon = None
                            st.balloons()
                            st.rerun()
                        else:
                            st.error(f"❌ Error al subir: {resp.text}")
                    except requests.exceptions.RequestException as e:
                        st.error(f"❌ Error de conexión: {e}")

# -------------------
# Página 2: Mapa con puntos
# -------------------
elif menu == "🗺️ Ver mapa":
    st.title("🗺️ Mapa de fotos")

    try:
        with st.spinner("Cargando fotos..."):
            resp = requests.get(f"{API_URL}/points?limit=200")
            
        if resp.status_code == 200:
            points = resp.json()
            
            if points:
                df = pd.DataFrame(points)
                
                # Mostrar estadísticas
                st.metric("📷 Total de fotos", len(df))

                # Crear mapa centrado en los puntos
                center_lat = df["lat"].mean()
                center_lon = df["lon"].mean()
                m = folium.Map(location=[center_lat, center_lon], zoom_start=6)

                # Usar MarkerCluster para mejor rendimiento
                from folium.plugins import MarkerCluster
                marker_cluster = MarkerCluster(
                    name="Fotos",
                    options={
                        "spiderfyOnMaxZoom": True,
                        "showCoverageOnHover": True,
                        "zoomToBoundsOnClick": True
                    }
                ).add_to(m)

                # Añadir marcadores con popup mejorado
                for _, row in df.iterrows():
                    # Crear HTML para el popup
                    popup_html = f"""
                    <div style="width: 200px;">
                        <h4 style="margin-bottom: 8px;">👤 {row['user']}</h4>
                        <p style="margin-bottom: 8px;"><strong>Descripción:</strong><br>{row.get('description', 'Sin descripción')}</p>
                        <p style="margin-bottom: 8px;"><small>📅 {row.get('timestamp', 'Sin fecha')}</small></p>
                        <p style="margin-bottom: 8px;"><small>📍 {row['lat']:.4f}, {row['lon']:.4f}</small></p>
                        {f'<img src="{row["public_url"]}" style="width: 100%; max-width: 180px; border-radius: 4px;">' if row.get('public_url') else '<p><em>Sin imagen</em></p>'}
                    </div>
                    """
                    
                    folium.Marker(
                        [row["lat"], row["lon"]],
                        popup=folium.Popup(popup_html, max_width=220),
                        tooltip=f"📷 {row['user']} - {row.get('description', 'Sin descripción')[:30]}...",
                        icon=folium.Icon(color="blue", icon="camera", prefix="fa")
                    ).add_to(marker_cluster)

                # Renderizar mapa
                st_folium(
                    m, 
                    width=900, 
                    height=600,
                    returned_objects=[],
                    key="view_map"
                )
                
                # Mostrar tabla de datos
                if st.checkbox("📊 Mostrar tabla de datos"):
                    st.subheader("Datos de las fotos")
                    display_df = df[['user', 'description', 'lat', 'lon', 'timestamp']].copy()
                    st.dataframe(display_df, use_container_width=True)
                    
            else:
                st.info("📭 No hay fotos cargadas todavía. ¡Sé el primero en subir una!")
                
        else:
            st.error(f"❌ Error al obtener datos del API: {resp.status_code}")
            
    except requests.exceptions.RequestException as e:
        st.error(f"❌ Error de conexión con el API: {e}")
        st.info("💡 Asegúrate de que el backend esté ejecutándose en http://localhost:8000")