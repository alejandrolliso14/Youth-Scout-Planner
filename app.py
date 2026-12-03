import streamlit as st
from pychpp import CHPP

st.set_page_config(page_title="Youth Scout Planner", page_icon="⚽", layout="wide")
st.title("⚽ Youth Scout Planner")
st.caption("Herramienta web para analizar academias juveniles, ligas y distribución regional vía Hattrick CHPP.")

consumer_key = st.secrets.get("CHPP_CONSUMER_KEY", "")
consumer_secret = st.secrets.get("CHPP_CONSUMER_SECRET", "")

if not consumer_key or not consumer_secret:
    st.warning("Faltan las credenciales de desarrollador en los Secrets de la aplicación.")
    st.stop()

st.info(
    "Flujo de acceso: el usuario autoriza su cuenta de Hattrick mediante OAuth 1.0a "
    "sin necesidad de disponer de una licencia CHPP propia."
)

with st.expander("1. Autorizar cuenta de Hattrick (OAuth)"):
    if st.button("Generar enlace de autorización"):
        chpp = CHPP(consumer_key, consumer_secret)
        auth = chpp.get_auth(callback_url="oob")
        st.session_state["req_token"] = auth["request_token"]
        st.session_state["req_secret"] = auth["request_token_secret"]
        st.markdown(f"[Abrir página de autorización en Hattrick]({auth['url']})")

    verifier = st.text_input("Introduce el código de verificación de Hattrick")
    if st.button("Confirmar código y obtener tokens"):
        if "req_token" in st.session_state and verifier.strip():
            chpp = CHPP(consumer_key, consumer_secret)
            tokens = chpp.get_access_token(
                request_token=st.session_state["req_token"],
                request_token_secret=st.session_state["req_secret"],
                code=verifier.strip(),
            )
            st.session_state["access_token"] = tokens["key"]
            st.session_state["access_secret"] = tokens["secret"]
            st.success("Autorización completada para esta sesión.")
        else:
            st.error("Primero genera el enlace e introduce el código.")

with st.expander("2. Consultar datos bajo demanda"):
    if "access_token" in st.session_state and "access_secret" in st.session_state:
        if st.button("Consultar equipo y academia juvenil"):
            chpp = CHPP(
                consumer_key,
                consumer_secret,
                st.session_state["access_token"],
                st.session_state["access_secret"],
            )
            team = chpp.team()
            st.write(f"**Equipo:** {team.name} (ID: `{team.id}`)")
            st.write(f"**Región ID:** `{team.region_id}` | **Liga ID:** `{team.league_id}`")
            if team.youth_team_id:
                youth = chpp.youth_team(team.youth_team_id)
                st.write(f"**Academia juvenil:** {youth.name} (ID: `{youth.id}`)")
    else:
        st.write("Autoriza primero tu cuenta en el paso 1 para realizar consultas.")
