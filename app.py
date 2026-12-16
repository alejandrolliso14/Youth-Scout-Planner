from collections import Counter
from datetime import datetime
import streamlit as st
from pychpp import CHPP

APP_URL = "https://youth-scout-planner-yxn5hmoxsddaxuhv5fuqee.streamlit.app"

st.set_page_config(page_title="Youth Scout Planner", page_icon="⚽", layout="wide")
st.title("⚽ Youth Scout Planner")
st.caption("Planificador de ojeadores, academias juveniles y actividad regional vía CHPP.")

ck = st.secrets.get("CHPP_CONSUMER_KEY", "").strip()
cs = st.secrets.get("CHPP_CONSUMER_SECRET", "").strip()
if not ck or not cs:
    st.error("Faltan credenciales CHPP en Secrets.")
    st.stop()


def _val(elem, *tags):
    if elem is None:
        return ""
    for t in tags:
        txt = elem.findtext(f".//{t}")
        if txt and txt.strip():
            return txt.strip()
        node = elem.find(f".//{t}")
        if node is not None and node.attrib:
            for k in ("id", "ID", "name", "Name", "value", "Value"):
                if k in node.attrib and str(node.attrib[k]).strip():
                    return str(node.attrib[k]).strip()
    return ""


@st.cache_resource
def get_store():
    return {}


store = get_store()
qp = st.query_params
rt = qp.get("oauth_token")
rv = qp.get("oauth_verifier")

if rt and rv and "access_token" not in st.session_state:
    rs = store.pop(rt, None)
    if rs:
        try:
            c_oauth = CHPP(ck, cs)
            toks = c_oauth.get_access_token(request_token=rt, request_token_secret=rs, code=rv)
            st.session_state["access_token"] = toks.get("key") or toks.get("oauth_token") or toks.get("access_token")
            st.session_state["access_secret"] = toks.get("secret") or toks.get("oauth_token_secret") or toks.get("access_token_secret")
            st.query_params.clear()
            st.rerun()
        except Exception as e:
            st.query_params.clear()
            st.error(f"Error OAuth: {e}")
    else:
        st.query_params.clear()

with st.sidebar:
    st.header("Sesión Hattrick")
    if st.session_state.get("access_token"):
        st.success("Conectado vía OAuth 1.0a")
        if st.button("Cerrar sesión"):
            st.session_state.clear()
            st.rerun()
    else:
        st.info("No conectado")

    st.divider()
    st.header("Calculadora de Ojeadores")
    scouts = st.slider("Ojeadores activos", 1, 3, 3)
    st.selectbox("Prioridad", ["Cualquier jugador", "Portero", "Defensa", "Mediocampo", "Extremo", "Delantero"])
    st.caption(f"Con {scouts} ojeador(es), revisa llamadas tras la actualización semanal.")

if not st.session_state.get("access_token"):
    if st.button("🔐 Iniciar sesión con Hattrick", type="primary"):
        c_login = CHPP(ck, cs)
        auth = c_login.get_auth(callback_url=APP_URL)
        req_t = auth.get("request_token") or auth.get("oauth_token") or auth.get("key")
        req_s = auth.get("request_token_secret") or auth.get("oauth_token_secret") or auth.get("secret")
        if req_t and req_s:
            store[req_t] = req_s
        st.link_button("👉 Continuar a Hattrick", auth["url"], type="primary")
    st.stop()

try:
    chpp = CHPP(ck, cs, st.session_state["access_token"], st.session_state["access_secret"])
    team = chpp.team()
except Exception as e:
    st.error(f"Error de autenticación: {e}")
    st.session_state.clear()
    st.stop()

reg_obj = getattr(team, "region", None)
lg_obj = getattr(team, "league", None)
reg_name = getattr(reg_obj, "name", "N/D")
reg_id = getattr(reg_obj, "id", None)
lg_name = getattr(lg_obj, "name", "N/D")
lg_id = getattr(lg_obj, "id", None)
youth_id = getattr(team, "youth_team_id", None) or getattr(getattr(team, "youth_team", None), "id", None)

c1, c2, c3 = st.columns(3)
c1.metric("Equipo Senior", f"{team.name}", f"ID: {team.id}")
c2.metric("Región", f"{reg_name}", f"ID: {reg_id or 'N/D'}")
c3.metric("Liga", f"{lg_name}", f"ID: {lg_id or 'N/D'}")

tab1, tab2, tab3 = st.tabs(["🎓 Academia Juvenil", "🏆 Liga Juvenil", "🗺️ Análisis Regional"])

with tab1:
    if not youth_id:
        st.info("Sin academia juvenil activa.")
    else:
        try:
            yt = chpp.youth_team(youth_id)
            st.subheader(f"Academia: {yt.name} (ID: {yt.id})")
            pl_fn = getattr(yt, "players", None)
            players = pl_fn() if callable(pl_fn) else (pl_fn or [])
            if players:
                st.dataframe(
                    [
                        {
                            "ID": getattr(p, "id", ""),
                            "Nombre": f"{getattr(p, 'first_name', '') or ''} {getattr(p, 'last_name', '') or ''}".strip() or getattr(p, "name", "N/D"),
                            "Edad": getattr(p, "age", ""),
                            "Días": getattr(p, "age_days", ""),
                            "Especialidad": getattr(p, "specialty", "Ninguna"),
                        }
                        for p in players
                    ],
                    use_container_width=True,
                )
            else:
                st.info("No hay juveniles en la plantilla.")
        except Exception as e:
            st.warning(f"Error en academia: {e}")

with tab2:
    st.subheader("🏆 Liga Juvenil y franjas de actividad")
    yl_input = st.text_input("ID de Liga Juvenil", value="385782").strip()
