import streamlit as st
from pychpp import CHPP

st.set_page_config(page_title="Youth Scout Planner", page_icon="⚽", layout="wide")
st.title("⚽ Youth Scout Planner")
st.caption("Herramienta web para analizar academias juveniles, ligas y distribución regional vía Hattrick CHPP.")

consumer_key = st.secrets.get("CHPP_CONSUMER_KEY", "").strip()
consumer_secret = st.secrets.get("CHPP_CONSUMER_SECRET", "").strip()

if not consumer_key or not consumer_secret:
    st.warning("Faltan las credenciales de desarrollador en los Secrets de la aplicación.")
    st.stop()

st.info(
    "Flujo de acceso: el usuario autoriza su cuenta de Hattrick mediante OAuth 1.0a "
    "sin necesidad de disponer de una licencia CHPP propia."
)

with st.expander("1. Autorizar cuenta de Hattrick (OAuth)", expanded=True):
    if st.button("Generar enlace de autorización"):
        try:
            chpp = CHPP(consumer_key, consumer_secret)
            auth = chpp.get_auth(callback_url="oob")
            req_token = auth.get("request_token") or auth.get("oauth_token") or auth.get("key")
            req_secret = auth.get("request_token_secret") or auth.get("oauth_token_secret") or auth.get("secret")
            st.session_state["req_token"] = req_token
            st.session_state["req_secret"] = req_secret
            st.markdown(f"👉 **[Abrir página de autorización en Hattrick]({auth['url']})**")
        except Exception as e:
            st.error(f"Error al generar enlace: {e}")

    verifier = st.text_input("Introduce el código de verificación de Hattrick")
    if st.button("Confirmar código y obtener tokens"):
        if st.session_state.get("req_token") and verifier.strip():
            try:
                chpp = CHPP(consumer_key, consumer_secret)
                tokens = chpp.get_access_token(
                    request_token=st.session_state["req_token"],
                    request_token_secret=st.session_state["req_secret"],
                    code=verifier.strip(),
                )
                acc_token = tokens.get("key") or tokens.get("oauth_token") or tokens.get("access_token")
                acc_secret = tokens.get("secret") or tokens.get("oauth_token_secret") or tokens.get("access_token_secret")
                st.session_state["access_token"] = acc_token
                st.session_state["access_secret"] = acc_secret
                st.success("✅ Autorización completada para esta sesión.")
            except Exception as e:
                st.error(f"Error al verificar el código: {e}")
        else:
            st.error("Primero genera el enlace e introduce el código.")

with st.expander("2. Consultar datos bajo demanda", expanded=True):
    if st.session_state.get("access_token") and st.session_state.get("access_secret"):
        if st.button("Consultar equipo y academia juvenil"):
            try:
                chpp = CHPP(
                    consumer_key,
                    consumer_secret,
                    st.session_state["access_token"],
                    st.session_state["access_secret"],
                )
                team = chpp.team()
                st.write(f"**Equipo:** {team.name} (ID: `{team.id}`)")

                region_name = getattr(getattr(team, "region", None), "name", "N/D")
                region_id = getattr(getattr(team, "region", None), "id", "N/D")
                league_name = getattr(getattr(team, "league", None), "name", "N/D")
                league_id = getattr(getattr(team, "league", None), "id", "N/D")

                st.write(f"**Región:** {region_name} (ID: `{region_id}`) | **Liga:** {league_name} (ID: `{league_id}`)")

                youth_id = getattr(team, "youth_team_id", None) or getattr(getattr(team, "youth_team", None), "id", None)
                if youth_id:
                    youth = chpp.youth_team(youth_id)
                    st.write(f"**Academia juvenil:** {youth.name} (ID: `{youth.id}`)")
                else:
                    st.write("**Academia juvenil:** Sin academia activa.")
            except Exception as e:
                st.error(f"Error al consultar datos: {e}")
    else:
        st.write("Autoriza primero tu cuenta en el paso 1 para realizar consultas.")
