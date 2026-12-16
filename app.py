from collections import Counter
from datetime import datetime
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


def _first_text(elem, paths):
    if elem is None:
        return ""
    for p in paths:
        val = elem.findtext(p)
        if val and val.strip():
            return val.strip()
        found = elem.find(p)
        if found is not None:
            for attr_k in ("id", "ID", "value", "Value"):
                if found.attrib.get(attr_k):
                    return str(found.attrib[attr_k]).strip()
    return ""


@st.cache_resource
def get_token_store():
    return {}


token_store = get_token_store()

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
        placeholder="Ej. 385782",
    ).strip()

    yl_teams = []
    team_name_by_id = {}

    if yl_input.isdigit():
        try:
            yl_id = int(yl_input)
            xml_yl = chpp.request(file="youthleaguedetails", youthLeagueId=yl_id)
            yl_name = xml_yl.findtext(".//YouthLeagueName") or str(yl_id)
            st.markdown(f"### Liga: {yl_name} (ID: `{yl_id}`)")

            for t in xml_yl.findall(".//Team"):
                team_id_val = (
                    t.attrib.get("id")
                    or t.attrib.get("ID")
                    or _first_text(t, ["YouthTeamID", "TeamID", "ID"])
                )
                team_name_val = (
                    t.attrib.get("name")
                    or t.attrib.get("Name")
                    or _first_text(
                        t, ["YouthTeamName", "TeamName", "Name", "YouthLeagueTeamName"]
                    )
                )
                clean_name = team_name_val or (
                    f"Academia {team_id_val}" if team_id_val else "Academia"
                )
                if team_id_val:
                    team_name_by_id[str(team_id_val).strip()] = clean_name
                yl_teams.append(
                    {
                        "ID Academia": team_id_val,
                        "Academia": clean_name,
                        "Posición": _first_text(t, ["Position", "Rank"]),
                        "Puntos": _first_text(t, ["Points"]),
                    }
                )

            if yl_teams:
                st.dataframe(yl_teams, use_container_width=True)

            st.divider()
            st.subheader("⏱️ Explorador de franjas horarias y actividad en la liga")

            if st.button("Analizar calendario y franjas de la liga juvenil"):
                xml_fix = chpp.request(file="youthleaguefixtures", youthLeagueId=yl_id)
                day_counts = Counter()
                hour_counts = Counter()
                slot_counts = Counter()
                match_rows = []

                for m in xml_fix.findall(".//Match"):
                    dt_raw = _first_text(m, ["MatchDate", "Date", "StartDate"])
                    status = _first_text(m, ["Status", "MatchStatus"])

                    home_node = m.find(".//HomeTeam")
                    away_node = m.find(".//AwayTeam")
                    home_id = (
                        home_node.attrib.get("id") if home_node is not None else ""
                    ) or _first_text(
                        m,
                        [
                            ".//HomeTeam/HomeYouthTeamID",
                            ".//HomeTeam/YouthTeamID",
                            "HomeTeamID",
                            "HomeYouthTeamID",
                        ],
                    )
                    away_id = (
                        away_node.attrib.get("id") if away_node is not None else ""
                    ) or _first_text(
                        m,
                        [
                            ".//AwayTeam/AwayYouthTeamID",
                            ".//AwayTeam/YouthTeamID",
                            "AwayTeamID",
                            "AwayYouthTeamID",
                        ],
                    )

                    home_label = team_name_by_id.get(home_id) or (
                        f"ID {home_id}" if home_id else "Local"
                    )
                    away_label = team_name_by_id.get(away_id) or (
                        f"ID {away_id}" if away_id else "Visitante"
                    )

                    if dt_raw:
                        parsed_dt = None
                        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
                            try:
                                parsed_dt = datetime.strptime(dt_raw, fmt)
                                break
                            except ValueError:
                                continue
                        if parsed_dt:
                            day_label = parsed_dt.strftime("%A")
                            hour_label = f"{parsed_dt.hour:02d}:00"
                            slot_label = f"{day_label} · {hour_label}"
                            day_counts[day_label] += 1
                            hour_counts[hour_label] += 1
                            slot_counts[slot_label] += 1

                    match_rows.append(
                        {
                            "Fecha / Hora": dt_raw or "N/D",
                            "Local": home_label,
                            "Visitante": away_label,
                            "Estado": status,
                        }
                    )

                if slot_counts:
                    st.markdown("**Franjas más frecuentes registradas en la liga (día + hora):**")
                    top_slots = [
                        {"Franja (Día · Hora)": slot, "Partidos": count}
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

                if match_rows:
                    with st.expander(f"Ver partidos listados ({len(match_rows)})"):
                        st.dataframe(match_rows, use_container_width=True)

            st.divider()
            st.subheader("🔎 Rastreo de juveniles en plantillas de la liga")
            only_young = st.checkbox(
                "Mostrar primero juveniles más jóvenes (posibles incorporaciones recientes)",
                value=True,
            )

            if st.button("Inspeccionar juveniles de las academias de la liga"):
                roster_rows = []
                for row in yl_teams:
                    team_id_str = str(row.get("ID Academia") or "").strip()
                    team_label = row.get("Academia")
                    if not team_id_str.isdigit():
                        continue
                    try:
                        xml_players = chpp.request(
                            file="youthplayerlist", youthTeamId=int(team_id_str)
                        )
                        for p in xml_players.findall(".//YouthPlayer"):
                            fname = _first_text(p, ["FirstName"])
                            lname = _first_text(p, ["LastName"])
                            pname = f"{fname} {lname}".strip() or _first_text(
                                p, ["Name", "YouthPlayerName"]
                            )
                            age_str = _first_text(p, ["Age", "AgeYears", "PlayerAge"])
                            days_str = _first_text(p, ["AgeDays", "Days"])

                            age_num = int(age_str) if age_str.isdigit() else None
                            days_num = int(days_str) if days_str.isdigit() else None
                            total_days = (
                                age_num * 112 + days_num
                                if (age_num is not None and days_num is not None)
                                else 999999
                            )

                            roster_rows.append(
                                {
                                    "Academia": team_label,
                                    "Juvenil": pname,
                                    "Edad": age_num if age_num is not None else (age_str or "N/D"),
                                    "Días": days_num if days_num is not None else (days_str or "N/D"),
                                    "Días totales": total_days if total_days != 999999 else None,
                                }
                            )
                    except Exception:
                        continue

                if roster_rows:
                    if only_young:
                        roster_rows.sort(
                            key=lambda r: (
                                r["Días totales"] if r["Días totales"] is not None else 999999
                            )
                        )
                    st.dataframe(roster_rows, use_container_width=True)

            st.divider()
            with st.expander("🛠️ Ver estructura real del XML (1 partido y 1 juvenil)"):
                try:
                    fix_xml = chpp.request(file="youthleaguefixtures", youthLeagueId=yl_id)
                    m0 = fix_xml.
