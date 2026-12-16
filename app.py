from collections import Counter
from datetime import datetime
import streamlit as st
from pychpp import CHPP

APP_URL = "https://youth-scout-planner-yxn5hmoxsddaxuhv5fuqee.streamlit.app"

st.set_page_config(
    page_title="Youth Scout Planner",
    page_icon="⚽",
    layout="wide",
)
st.title("⚽ Youth Scout Planner")
st.caption(
    "Planificador de ojeadores, academias juveniles y actividad regional vía CHPP."
)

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
            toks = c_oauth.get_access_token(
                request_token=rt,
                request_token_secret=rs,
                code=rv,
            )
            st.session_state["access_token"] = (
                toks.get("key")
                or toks.get("oauth_token")
                or toks.get("access_token")
            )
            st.session_state["access_secret"] = (
                toks.get("secret")
                or toks.get("oauth_token_secret")
                or toks.get("access_token_secret")
            )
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
    st.selectbox(
        "Prioridad",
        [
            "Cualquier jugador",
            "Portero",
            "Defensa",
            "Mediocampo",
            "Extremo",
            "Delantero",
        ],
    )
    st.caption(
        f"Con {scouts} ojeador(es), revisa llamadas tras la actualización semanal."
    )

if not st.session_state.get("access_token"):
    if st.button("🔐 Iniciar sesión con Hattrick", type="primary"):
        c_login = CHPP(ck, cs)
        auth = c_login.get_auth(callback_url=APP_URL)
        req_t = (
            auth.get("request_token")
            or auth.get("oauth_token")
            or auth.get("key")
        )
        req_s = (
            auth.get("request_token_secret")
            or auth.get("oauth_token_secret")
            or auth.get("secret")
        )
        if req_t and req_s:
            store[req_t] = req_s
        st.link_button(
            "👉 Continuar a Hattrick",
            auth["url"],
            type="primary",
        )
    st.stop()

try:
    chpp = CHPP(
        ck,
        cs,
        st.session_state["access_token"],
        st.session_state["access_secret"],
    )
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
youth_id = getattr(team, "youth_team_id", None) or getattr(
    getattr(team, "youth_team", None), "id", None
)

c1, c2, c3 = st.columns(3)
c1.metric("Equipo Senior", f"{team.name}", f"ID: {team.id}")
c2.metric("Región", f"{reg_name}", f"ID: {reg_id or 'N/D'}")
c3.metric("Liga", f"{lg_name}", f"ID: {lg_id or 'N/D'}")

tab1, tab2, tab3 = st.tabs(
    ["🎓 Academia Juvenil", "🏆 Liga Juvenil", "🗺️ Análisis Regional"]
)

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
                            "Nombre": (
                                f"{getattr(p, 'first_name', '') or ''} "
                                f"{getattr(p, 'last_name', '') or ''}"
                            ).strip()
                            or getattr(p, "name", "N/D"),
                            "Edad": getattr(p, "age", ""),
                            "Días": getattr(p, "age_days", ""),
                            "Especialidad": getattr(
                                p, "specialty", "Ninguna"
                            ),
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

    if not yl_input.isdigit():
        st.info("Introduce un ID numérico de liga juvenil.")
    else:
        yl_id = int(yl_input)
        try:
            xml_yl = chpp.request(
                file="youthleaguedetails", youthLeagueId=yl_id
            )
            yl_name = _val(xml_yl, "YouthLeagueName") or str(yl_id)
            st.markdown(f"### Liga: {yl_name} (ID: `{yl_id}`)")

            teams_data = []
            names_by_id = {}
            for t in xml_yl.findall(".//Team"):
                tid = t.attrib.get("id") or _val(t, "YouthTeamID", "TeamID")
                tname = (
                    _val(t, "YouthTeamName", "TeamName", "Name")
                    or f"Academia {tid}"
                )
                if tid:
                    names_by_id[str(tid)] = tname
                teams_data.append(
                    {
                        "ID Academia": tid,
                        "Academia": tname,
                        "Posición": _val(t, "Position"),
                        "Puntos": _val(t, "Points"),
                    }
                )

            if teams_data:
                st.dataframe(teams_data, use_container_width=True)

            st.divider()
            st.subheader("⏱️ Explorador de franjas horarias")
            if st.button("Analizar calendario y franjas de la liga juvenil"):
                xml_fix = chpp.request(
                    file="youthleaguefixtures", youthLeagueId=yl_id
                )
                day_c, hour_c, slot_c = Counter(), Counter(), Counter()
                rows = []

                for m in xml_fix.findall(".//Match"):
                    dt_str = _val(m, "MatchDate", "Date")
                    h_node = m.find(".//HomeTeam")
                    a_node = m.find(".//AwayTeam")
                    hid = (
                        h_node.attrib.get("id") if h_node is not None else ""
                    ) or _val(
                        h_node, "HomeYouthTeamID", "YouthTeamID", "TeamID"
                    )
                    aid = (
                        a_node.attrib.get("id") if a_node is not None else ""
                    ) or _val(
                        a_node, "AwayYouthTeamID", "YouthTeamID", "TeamID"
                    )
                    h_lbl = (
                        names_by_id.get(str(hid))
                        or _val(
                            h_node,
                            "HomeYouthTeamName",
                            "YouthTeamName",
                            "TeamName",
                            "Name",
                        )
                        or f"ID {hid}"
                    )
                    a_lbl = (
                        names_by_id.get(str(aid))
                        or _val(
                            a_node,
                            "AwayYouthTeamName",
                            "YouthTeamName",
                            "TeamName",
                            "Name",
                        )
                        or f"ID {aid}"
                    )

                    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
                        try:
                            dt = datetime.strptime(dt_str, fmt)
                            d_lbl = dt.strftime("%A")
                            h_lbl_t = f"{dt.hour:02d}:00"
                            day_c[d_lbl] += 1
                            hour_c[h_lbl_t] += 1
                            slot_c[f"{d_lbl} · {h_lbl_t}"] += 1
                            break
                        except ValueError:
                            continue

                    rows.append(
                        {
                            "Fecha / Hora": dt_str or "N/D",
                            "Local": h_lbl,
                            "Visitante": a_lbl,
                            "Estado": _val(m, "Status"),
                        }
                    )

                if slot_c:
                    st.dataframe(
                        [
                            {"Franja (Día · Hora)": k, "Partidos": v}
                            for k, v in slot_c.most_common(10)
                        ],
                        use_container_width=True,
                    )
                    col_l, col_r = st.columns(2)
                    col_l.bar_chart(dict(day_c))
                    col_r.bar_chart(dict(sorted(hour_c.items())))

                if rows:
                    with st.expander(f"Ver partidos listados ({len(rows)})"):
                        st.dataframe(rows, use_container_width=True)

            st.divider()
            st.subheader("🔎 Rastreo de juveniles en plantillas de la liga")
            if st.button("Inspeccionar juveniles de las academias de la liga"):
                p_rows = []
                for row in teams_data:
                    tid = str(row.get("ID Academia") or "").strip()
                    if not tid.isdigit():
                        continue
                    try:
                        xml_pl = chpp.request(
                            file="youthplayerlist", youthTeamId=int(tid)
                        )
                        for p in xml_pl.findall(".//YouthPlayer"):
                            pname = (
                                f"{_val(p, 'FirstName')} {_val(p, 'LastName')}"
                            ).strip() or _val(
                                p, "Name", "YouthPlayerName"
                            )
                            age_raw = _val(
                                p, "Age", "AgeYears", "PlayerAge"
                            )
                            days_raw = _val(p, "AgeDays", "Days")
                            a_i = int(age_raw) if age_raw.isdigit() else None
                            d_i = int(days_raw) if days_raw.isdigit() else None
                            tot = (
                                (a_i * 112 + d_i)
                                if (a_i is not None and d_i is not None)
                                else None
                            )
                            p_rows.append(
                                {
                                    "Academia": row["Academia"],
                                    "Juvenil": pname,
                                    "Edad": (
                                        a_i
                                        if a_i is not None
                                        else (age_raw or "N/D")
                                    ),
                                    "Días": (
                                        d_i
                                        if d_i is not None
                                        else (days_raw or "N/D")
                                    ),
                                    "Días totales": tot,
                                }
                            )
                    except Exception:
                        continue

                if p_rows:
                    p_rows.sort(
                        key=lambda x: (
                            x["Días totales"]
                            if x["Días totales"] is not None
                            else 999999
                        )
                    )
                    st.dataframe(p_rows, use_container_width=True)

            if st.checkbox(
                "Mostrar etiquetas XML del primer partido y primer juvenil"
            ):
                fix0 = chpp.request(
                    file="youthleaguefixtures", youthLeagueId=yl_id
                ).find(".//Match")
                if fix0 is not None:
                    st.write("Partido:", [c.tag for c in fix0])
                    for c in fix0:
                        if len(c) > 0:
                            st.write(
                                f"  {c.tag} ->",
                                {
                                    sc.tag: (sc.text or "").strip()
                                    for sc in c
                                },
                            )
                if teams_data and str(teams_data[0]["ID Academia"]).isdigit():
                    pl0 = chpp.request(
                        file="youthplayerlist",
                        youthTeamId=int(teams_data[0]["ID Academia"]),
                    ).find(".//YouthPlayer")
                    if pl0 is not None:
                        st.write("Juvenil attrib:", pl0.attrib)
                        st.write(
                            "Juvenil campos:",
                            {c.tag: (c.text or "").strip() for c in pl0},
                        )

        except Exception as e:
            st.warning(f"No se pudo consultar la liga juvenil: {e}")

with tab3:
    if reg_id:
        try:
            reg = chpp.region(reg_id)
            st.subheader(
                f"Región: {getattr(reg, 'name', reg_name)} (ID: {reg_id})"
            )
            st.write(
                f"**Usuarios activos:** "
                f"{getattr(reg, 'number_of_users', 'N/D')}"
            )
            st.write(
                f"**Equipos en la región:** "
                f"{getattr(reg, 'number_of_teams', 'N/D')}"
            )
        except Exception as e:
            st.warning(f"No se pudieron cargar los detalles de la región: {e}")
