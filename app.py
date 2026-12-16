from collections import Counter
import streamlit as st
from pychpp import CHPP

APP_URL = "https://youth-scout-planner-yxn5hmoxsddaxuhv5fuqee.streamlit.app"

st.set_page_config(page_title="Youth Scout Planner", page_icon="⚽", layout="wide")
st.title("⚽ Youth Scout Planner")
st.caption("Planificador web de ojeadores, academias juveniles y actividad regional vía Hattrick CHPP.")

consumer_key = st.secrets.get("CHPP_CONSUMER_KEY", "").strip()
consumer_secret = st.secrets.get("CHPP_CONSUMER_SECRET", "").strip()

if not consumer_key or not consumer_secret:
    st.error("Faltan las credenciales CHPP en los Secrets del servidor.")
    st.stop()


def _call_or_attr(obj, attr_name, default=None):
    val = getattr(obj, attr_name, None)
    if callable(val):
        try:
            return val()
        except TypeError:
            return default
    return default if val is None else val


def _extract_dt(item):
    for attr in ("date", "match_date", "start_date", "arrival_date", "created_date"):
        dt = getattr(item, attr, None)
        if dt is not None:
            return dt
    return None


@st.cache_resource
def get_token_store():
    return {}


token_store = get_token_store()

# Capturar retorno automático desde Hattrick OAuth
query_params = st.query_params
returned_token = query_params.get("oauth_token")
returned_verifier = query_params.get("oauth_verifier")

if returned_token and returned_verifier and "access_token" not in st.session_state:
    req_secret = token_store.pop(returned_token, None)
    if req_secret:
        try:
            chpp = CHPP(consumer_key, consumer_secret)
            tokens = chpp.get_access_token(
                request_token=returned_token,
                request_token_secret=req_secret,
                code=returned_verifier,
            )
            st.session_state["access_token"] = (
                tokens.get("key") or tokens.get("oauth_token") or tokens.get("access_token")
            )
            st.session_state["access_secret"] = (
                tokens.get("secret")
                or tokens.get("oauth_token_secret")
                or tokens.get("access_token_secret")
            )
            st.query_params.clear()
            st.rerun()
        except Exception as e:
            st.query_params.clear()
            st.error(f"Error al completar la autorización OAuth: {e}")
    else:
        st.query_params.clear()
        st.warning("La sesión de autorización expiró. Por favor, inicia sesión de nuevo.")

# Barra lateral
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
    num_scouts = st.slider("Número de ojeadores activos", 1, 3, 3)
    target_pos = st.selectbox(
        "Búsqueda prioritaria",
        ["Cualquier jugador", "Portero", "Defensa", "Mediocampo", "Extremo", "Delantero"],
    )
    st.caption(
        f"Con {num_scouts} ojeador(es), realiza tus llamadas semanales justo tras la actualización semanal de juveniles."
    )

# Pantalla de login si no está autenticado
if not st.session_state.get("access_token"):
    st.markdown(
        """
        ### Bienvenido a Youth Scout Planner
        Esta herramienta permite a cualquier mánager de Hattrick analizar su **academia juvenil**,
        su **liga juvenil** y su **región** sin necesidad de configurar claves CHPP propias.
        """
    )
    if st.button("🔐 Iniciar sesión con Hattrick", type="primary"):
        try:
            chpp = CHPP(consumer_key, consumer_secret)
            auth = chpp.get_auth(callback_url=APP_URL)
            req_token = auth.get("request_token") or auth.get("oauth_token") or auth.get("key")
            req_secret = (
                auth.get("request_token_secret")
                or auth.get("oauth_token_secret")
                or auth.get("secret")
            )
            if req_token and req_secret:
                token_store[req_token] = req_secret
            st.link_button("👉 Continuar a Hattrick para autorizar", auth["url"], type="primary")
        except Exception as e:
            st.error(f"No se pudo iniciar la conexión con Hattrick: {e}")
    st.stop()

# Usuario autenticado: cargar datos
try:
    chpp = CHPP(
        consumer_key,
        consumer_secret,
        st.session_state["access_token"],
        st.session_state["access_secret"],
    )
    team = chpp.team()
except Exception as e:
    st.error(f"Error de autenticación con Hattrick: {e}")
    st.session_state.clear()
    st.stop()

region_obj = getattr(team, "region", None)
league_obj = getattr(team, "league", None)
region_name = getattr(region_obj, "name", "N/D")
region_id = getattr(region_obj, "id", None)
league_name = getattr(league_obj, "name", "N/D")
league_id = getattr(league_obj, "id", None)
youth_id = getattr(team, "youth_team_id", None) or getattr(
    getattr(team, "youth_team", None), "id", None
)

col1, col2, col3 = st.columns(3)
col1.metric("Equipo Senior", f"{team.name}", f"ID: {team.id}")
col2.metric("Región", f"{region_name}", f"ID: {region_id or 'N/D'}")
col3.metric("Liga", f"{league_name}", f"ID: {league_id or 'N/D'}")

tab1, tab2, tab3 = st.tabs(["🎓 Academia Juvenil", "🏆 Liga Juvenil", "🗺️ Análisis Regional"])

with tab1:
    if not youth_id:
        st.info("Este equipo no tiene actualmente una academia juvenil activa.")
    else:
        try:
            youth_team = chpp.youth_team(youth_id)
            st.subheader(f"Academia: {youth_team.name} (ID: {youth_team.id})")
            players = _call_or_attr(youth_team, "players", []) or []
            if players:
                rows = []
                for p in players:
                    first = getattr(p, "first_name", "") or ""
                    last = getattr(p, "last_name", "") or ""
                    full_name = f"{first} {last}".strip() or getattr(p, "name", "N/D")
                    rows.append(
                        {
                            "ID": getattr(p, "id", ""),
                            "Nombre": full_name,
                            "Edad (años)": getattr(p, "age", ""),
                            "Días": getattr(p, "age_days", ""),
                            "Especialidad": getattr(p, "specialty", "Ninguna"),
                        }
                    )
                st.dataframe(rows, use_container_width=True)
            else:
                st.info("No se encontraron jugadores juveniles en la plantilla actual.")
        except Exception as e:
            st.warning(f"No se pudieron cargar los detalles de la academia juvenil: {e}")

with tab2:
    st.subheader("🏆 Liga Juvenil y franjas de actividad")

    detected_yl_id = None
    if youth_id:
        try:
            youth_team = chpp.youth_team(youth_id)
            yl_obj = _call_or_attr(youth_team, "youth_league", None)
            if yl_obj is not None:
                detected_yl_id = getattr(yl_obj, "id", None) or _call_or_attr(yl_obj, "id", None)
            if not detected_yl_id:
                for attr in ("youth_league_id", "league_id", "youthleague_id"):
                    val = _call_or_attr(youth_team, attr, None)
                    if val:
                        detected_yl_id = val
                        break
        except Exception as e:
            st.warning(f"No se pudo leer la liga desde la academia: {e}")

    yl_input = st.text_input(
        "ID de Liga Juvenil (se rellena si se detecta o puedes introducir uno manualmente)",
        value=str(detected_yl_id) if detected_yl_id else "",
        placeholder="Ej. 123456",
    ).strip()

    if not yl_input:
        st.info(
            "No se detectó una liga juvenil activa en tu academia en este momento. "
            "Si sabes el ID de una liga juvenil, escríbelo arriba para analizarla."
        )
    else:
        try:
            yl_id = int(yl_input)
            yl = chpp.youth_league(yl_id)
            st.markdown(f"### Liga: {getattr(yl, 'name', yl_id)} (ID: `{yl_id}`)")

            yl_teams = _call_or_attr(yl, "teams", []) or []
            if yl_teams:
                st.dataframe(
                    [
                        {"ID Equipo": getattr(t, "id", ""), "Nombre": getattr(t, "name", "")}
                        for t in yl_teams
                    ],
                    use_container_width=True,
                )
            else:
                st.info("No se encontraron equipos listados en esta liga juvenil.")

            st.divider()
            st.subheader("⏱️ Explorador de franjas horarias y actividad en la liga")

            if st.button("Analizar calendario y franjas de la liga juvenil"):
                fixtures_obj = None
                for method_name in ("youth_league_fixtures", "youth_fixtures"):
                    fn = getattr(chpp, method_name, None)
                    if callable(fn):
                        fixtures_obj = fn(yl_id)
                        break

                raw_matches = []
                if fixtures_obj is not None:
                    for attr in ("matches", "fixtures", "match_list"):
                        candidate = _call_or_attr(fixtures_obj, attr, None)
                        if candidate:
                            raw_matches = list(candidate)
                            break

                day_counts = Counter()
                hour_counts = Counter()
                slot_counts = Counter()
                match_rows = []

                for m in raw_matches:
                    dt = _extract_dt(m)
                    home_name = _call_or_attr(
                        _call_or_attr(m, "home_team"), "name"
                    ) or getattr(m, "home_team_name", "Local")
                    away_name = _call_or_attr(
                        _call_or_attr(m, "away_team"), "name"
                    ) or getattr(m, "away_team_name", "Visitante")

                    if hasattr(dt, "strftime"):
                        day_label = dt.strftime("%A")
                        hour_label = f"{dt.hour:02d}:00"
                        slot_label = f"{day_label} · {hour_label}"
                        day_counts[day_label] += 1
                        hour_counts[hour_label] += 1
                        slot_counts[slot_label] += 1
                        dt_str = dt.strftime("%Y-%m-%d %H:%M")
                    else:
                        dt_str = str(dt) if dt is not None else "N/D"

                    match_rows.append(
                        {
                            "Fecha / Hora": dt_str,
                            "Local": home_name,
                            "Visitante": away_name,
                        }
                    )

                if slot_counts:
                    st.markdown("**Franjas más frecuentes registradas en la liga (día + hora):**")
                    top_slots = [
                        {"Franja (Día · Hora)": slot, "Registros": count}
                        for slot, count in slot_counts.most_common(10)
                    ]
                    st.dataframe(top_slots, use_container_width=True)

                    c_left, c_right = st.columns(2)
                    with c_left:
                        st.markdown("**Distribución por día:**")
                        st.bar_chart(dict(day_counts))
                    with c_right:
                        st.markdown("**Distribución por hora:**")
                        st.bar_chart(dict(sorted(hour_counts.items())))
                else:
                    st.info(
                        "No se encontraron marcas temporales detalladas en los partidos de esta liga juvenil."
                    )

                if match_rows:
                    with st.expander(f"Ver partidos listados ({len(match_rows)})"):
                        st.dataframe(match_rows, use_container_width=True)

        except ValueError:
            st.error("Introduce un ID numérico válido para la liga juvenil.")
        except Exception as e:
            st.warning(f"No se pudo consultar la liga juvenil: {e}")


with tab3:
    if region_id:
        try:
            region = chpp.region(region_id)
            st.subheader(f"Región: {getattr(region, 'name', region_name)} (ID: {region_id})")
            st.write(f"**Usuarios activos en la región:** {getattr(region, 'number_of_users', 'N/D')}")
            st.write(f"**Equipos en la región:** {getattr(region, 'number_of_teams', 'N/D')}")
            st.info(
                "Consejo de ojeadores: las regiones con menor densidad de equipos activos por ojeador "
                "reducen la competencia directa sobre la bolsa regional de juveniles."
            )
        except Exception as e:
            st.warning(f"No se pudieron cargar los detalles de la región: {e}")
    else:
        st.info("No se pudo determinar la región del equipo.")
