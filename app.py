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
        placeholder="Ej. 385782",
    ).strip()

    if not yl_input:
        st.info(
            "No se detectó una liga juvenil activa en tu academia en este momento. "
            "Si sabes el ID de una liga juvenil, escríbelo arriba para analizarla."
        )
    else:
        try:
            from datetime import datetime

            yl_id = int(yl_input)
            xml_yl = chpp.request(file="youthleaguedetails", youthLeagueId=yl_id)
            yl_name = xml_yl.findtext(".//YouthLeagueName") or str(yl_id)
            st.markdown(f"### Liga: {yl_name} (ID: `{yl_id}`)")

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

            def _find_team_label(match_elem, side):
                # side: "Home" o "Away"
                container = match_elem.find(f".//{side}Team")
                if container is not None:
                    tid = (
                        container.attrib.get("id")
                        or container.attrib.get("ID")
                        or _first_text(container, [f"{side}YouthTeamID", "YouthTeamID", "TeamID", "ID"])
                    )
                    tname = (
                        container.attrib.get("name")
                        or container.attrib.get("Name")
                        or _first_text(
                            container,
                            [f"{side}YouthTeamName", "YouthTeamName", "TeamName", "Name"],
                        )
                    )
                    if tname:
                        return tname
                    if tid and tid in team_name_by_id:
                        return team_name_by_id[tid]
                    if tid:
                        return f"{team_name_by_id.get(tid, 'Academia')} ({tid})"

                fallback_id = _first_text(match_elem, [f"{side}TeamID", f"{side}YouthTeamID"])
                if fallback_id in team_name_by_id:
                    return team_name_by_id[fallback_id]
                return fallback_id or ("Local" if side == "Home" else "Visitante")

            yl_teams = []
            team_name_by_id = {}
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
                yl_teams.append({
                    "ID Academia": team_id_val,
                    "Academia": clean_name,
                    "Posición": _first_text(t, ["Position", "Rank"]),
                    "Puntos": _first_text(t, ["Points"]),
                })

            if yl_teams:
                st.dataframe(yl_teams, use_container_width=True)
            else:
                st.info("No se encontraron equipos listados en esta liga juvenil.")

            st.divider()
            st.subheader("⏱️ Explorador de franjas horarias y actividad en la liga")    st.divider()
    with st.expander("🛠️ Ver estructura real del XML (1 partido y 1 juvenil)"):
        if yl_input.isdigit():
            try:
                fix_xml = chpp.request(file="youthleaguefixtures", youthLeagueId=int(yl_input))
                m0 = fix_xml.find(".//Match")
                st.write("Primer partido (etiquetas y atributos):")
                st.code(
                    {
                        c.tag: {
                            "text": (c.text or "").strip(),
                            "attrib": c.attrib,
                            "subtags": {sc.tag: (sc.text or "").strip() for sc in c},
                        }
                        for c in (m0 or [])
                    },
                    language="python",
                )
            except Exception as e:
                st.error(f"Error en fixture: {e}")

            if yl_teams:
                tid0 = str(yl_teams[0].get("ID Academia") or "").strip()
                if tid0.isdigit():
                    try:
                        pl_xml = chpp.request(file="youthplayerlist", youthTeamId=int(tid0))
                        p0 = pl_xml.find(".//YouthPlayer")
                        st.write("Primer juvenil (etiquetas y atributos):")
                        st.code(
                            {
                                "player_attrib": p0.attrib if p0 is not None else {},
                                "fields": {c.tag: (c.text or "").strip() for c in (p0 or [])},
                            },
                            language="python",
                        )
                    except Exception as e:
                        st.error(f"Error en youthplayerlist: {e}")


            if st.button("Analizar calendario y franjas de la liga juvenil"):
                xml_fix = chpp.request(file="youthleaguefixtures", youthLeagueId=yl_id)
                day_counts = Counter()
                hour_counts = Counter()
                slot_counts = Counter()
                match_rows = []

                for m in xml_fix.findall(".//Match"):
                    dt_raw = _first_text(m, ["MatchDate", "Date", "StartDate"])
                    home_name = _find_team_label(m, "Home")
                    away_name = _find_team_label(m, "Away")
                    status = _first_text(m, ["Status", "MatchStatus"])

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

                    match_rows.append({
                        "Fecha / Hora": dt_raw or "N/D",
                        "Local": home_name,
                        "Visitante": away_name,
                        "Estado": status,
                    })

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
                else:
                    st.info("No se encontraron fechas válidas en los partidos de esta liga juvenil.")

                if match_rows:
                    with st.expander(f"Ver partidos listados ({len(match_rows)})"):
                        st.dataframe(match_rows, use_container_width=True)

            st.divider()
            st.subheader("🔎 Rastreo de juveniles en plantillas de la liga")
            only_young = st.checkbox("Mostrar primero juveniles más jóvenes (posibles incorporaciones recientes)", value=True)

            if st.button("Inspeccionar juveniles de las academias de la liga"):
                roster_rows = []
                for row in yl_teams:
                    tid = str(row.get("ID Academia") or "").strip()
                    tname = row.get("Academia")
                    if not tid or not tid.isdigit():
                        continue
                    try:
                        xml_players = chpp.request(file="youthplayerlist", youthTeamId=int(tid))
                        for p in xml_players.findall(".//YouthPlayer"):
                            fname = _first_text(p, ["FirstName"])
                            lname = _first_text(p, ["LastName"])
                            pname = f"{fname} {lname}".strip() or _first_text(p, ["Name", "YouthPlayerName"])
                            age_str = _first_text(p, ["Age", "AgeYears", "PlayerAge"])
                            days_str = _first_text(p, ["AgeDays", "Days"])

                            age_num = int(age_str) if age_str.isdigit() else None
                            days_num = int(days_str) if days_str.isdigit() else None
                            total_days = (
                                age_num * 112 + days_num
                                if (age_num is not None and days_num is not None)
                                else 999999
                            )

                            roster_rows.append({
                                "Academia": tname,
                                "Juvenil": pname,
                                "Edad": age_num if age_num is not None else (age_str or "N/D"),
                                "Días": days_num if days_num is not None else (days_str or "N/D"),
                                "Días totales": total_days if total_days != 999999 else None,
                            })
                    except Exception:
                        continue

                if roster_rows:
                    if only_young:
                        roster_rows.sort(key=lambda r: (r["Días totales"] if r["Días totales"] is not None else 999999))
                    st.dataframe(roster_rows, use_container_width=True)
                else:
                    st.info("No se pudieron obtener plantillas juveniles públicas en esta liga.")

        except ValueError:
            st.error("Introduce un ID numérico válido para la liga juvenil.")
        except Exception as e:
            st.warning(f"No se pudo consultar la liga juvenil: {e}")
with st.expander("🛠️ Ver muestra XML de diagnóstico (partido y juvenil)"):
    try:
        sample_fix = chpp.request(file="youthleaguefixtures", youthLeagueId=yl_id)
        first_match = sample_fix.find(".//Match")
        if first_match is not None:
            st.code(
                {child.tag: (child.text or child.attrib) for child in first_match},
                language="python",
            )
    except Exception as e:
        st.write("Error partido:", e)

    if yl_teams:
        first_tid = str(yl_teams[0].get("ID Academia") or "").strip()
        if first_tid.isdigit():
            try:
                sample_pl = chpp.request(file="youthplayerlist", youthTeamId=int(first_tid))
                first_player = sample_pl.find(".//YouthPlayer")
                if first_player is not None:
                    st.code(
                        {child.tag: (child.text or child.attrib) for child in first_player},
                        language="python",
                    )
            except Exception as e:
                st.write("Error juvenil:", e)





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
