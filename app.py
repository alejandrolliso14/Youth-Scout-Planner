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
    import json
    from pathlib import Path

    REGIONS_ES = [
        "Sin especificar",
        "Andalucía",
        "Aragón",
        "Asturias",
        "Barcelona",
        "Canarias",
        "Cantabria",
        "Castilla y León",
        "Castilla-La Mancha",
        "Catalunya",
        "Ceuta y Melilla",
        "Comunitat Valenciana",
        "Euskadi",
        "Extremadura",
        "Galicia",
        "Illes Balears",
        "La Rioja",
        "Madrid",
        "Murcia",
        "Navarra",
    ]

    CRITERIA_OPTIONS = [
        "Cualquier tipo de jugador",
        "Portero",
        "Defensa",
        "Defensa lateral",
        "Mediocampo",
        "Extremo",
        "Delantero",
        "Otro / Personalizado",
    ]

    log_path = Path("historial_academia.json")
    if log_path.exists():
        try:
            history_data = json.loads(log_path.read_text(encoding="utf-8"))
        except Exception:
            history_data = []
    else:
        history_data = []

    if not youth_id:
        st.info("Sin academia juvenil activa.")
    else:
        try:
            yt = chpp.youth_team(youth_id)
            st.subheader(f"Academia: {yt.name} (ID: {yt.id})")
            pl_fn = getattr(yt, "players", None)
            players = pl_fn() if callable(pl_fn) else (pl_fn or [])

            c_reg, c_crit, c_extra = st.columns([2, 2, 2])
            default_region = c_reg.selectbox(
                "Región de búsqueda actual",
                REGIONS_ES,
                key="scout_default_region",
            )
            default_crit = c_crit.selectbox(
                "Criterio / posición actual",
                CRITERIA_OPTIONS,
                key="scout_default_crit",
            )
            if default_crit == "Otro / Personalizado":
                active_crit = (
                    c_extra.text_input(
                        "Especifica criterio",
                        key="scout_custom_crit",
                    ).strip()
                    or "Otro / Personalizado"
                )
            else:
                active_crit = default_crit

            now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
            known_by_id = {
                str(item.get("ID")): item
                for item in history_data
                if item.get("ID") is not None
            }
            current_ids = set()
            new_count = 0

            current_rows = []
            for p in players:
                pid = str(getattr(p, "id", "")).strip()
                pname = (
                    f"{getattr(p, 'first_name', '') or ''} "
                    f"{getattr(p, 'last_name', '') or ''}"
                ).strip() or getattr(p, "name", "N/D")
                spec_val = getattr(p, "specialty", None) or "Ninguna"

                current_rows.append(
                    {
                        "ID": pid,
                        "Nombre": pname,
                        "Especialidad": spec_val,
                    }
                )

                if pid:
                    current_ids.add(pid)
                    if pid not in known_by_id:
                        entry = {
                            "ID": pid,
                            "Nombre": pname,
                            "Detectado": now_str,
                            "Región": default_region,
                            "Criterio": active_crit,
                            "Especialidad": spec_val,
                            "Estado": "En plantilla",
                        }
                        history_data.append(entry)
                        known_by_id[pid] = entry
                        new_count += 1
                    else:
                        known_by_id[pid].setdefault("Región", "Sin especificar")
                        known_by_id[pid].setdefault(
                            "Criterio", "Cualquier tipo de jugador"
                        )
                        known_by_id[pid]["Estado"] = "En plantilla"

            for item in history_data:
                item.setdefault("Región", "Sin especificar")
                item.setdefault("Criterio", "Cualquier tipo de jugador")
                if (
                    str(item.get("ID")) not in current_ids
                    and item.get("Estado") == "En plantilla"
                ):
                    item["Estado"] = "Fuera de plantilla"

            def _save_history(data):
                try:
                    log_path.write_text(
                        json.dumps(data, ensure_ascii=False, indent=2),
                        encoding="utf-8",
                    )
                except Exception as e_save:
                    st.caption(
                        f"Nota: no se pudo escribir el archivo local ({e_save})."
                    )

            _save_history(history_data)

            m1, m2, m3 = st.columns(3)
            m1.metric("Juveniles actuales", len(current_rows))
            m2.metric("Altas nuevas en esta carga", new_count)
            m3.metric("Total registrados en historial", len(history_data))

            if current_rows:
                st.dataframe(current_rows, use_container_width=True)
            else:
                st.info("No hay juveniles en la plantilla.")

            st.divider()
            st.subheader("🕒 Registro automático de altas detectadas")
            if history_data:
                reversed_hist = list(reversed(history_data))
                st.dataframe(reversed_hist, use_container_width=True)

                with st.expander("Asignar o actualizar Región y Criterio a un registro"):
                    labels_map = {
                        f"{item.get('ID')} · {item.get('Nombre')} ({item.get('Detectado')})": item
                        for item in reversed_hist
                    }
                    sel_key = st.selectbox(
                        "Selecciona juvenil del historial",
                        list(labels_map.keys()),
                        key="edit_hist_player_sel",
                    )
                    target_item = labels_map[sel_key]

                    reg_choices = list(REGIONS_ES)
                    cur_reg = target_item.get("Región") or "Sin especificar"
                    if cur_reg not in reg_choices:
                        reg_choices.append(cur_reg)

                    crit_choices = list(CRITERIA_OPTIONS)
                    cur_crit = (
                        target_item.get("Criterio") or "Cualquier tipo de jugador"
                    )
                    if cur_crit not in crit_choices:
                        crit_choices.append(cur_crit)

                    e1, e2 = st.columns(2)
                    new_reg = e1.selectbox(
                        "Región",
                        reg_choices,
                        index=reg_choices.index(cur_reg),
                        key="edit_hist_reg",
                    )
                    new_crit = e2.selectbox(
                        "Criterio",
                        crit_choices,
                        index=crit_choices.index(cur_crit),
                        key="edit_hist_crit",
                    )

                    if st.button("Guardar cambios en este registro"):
                        target_item["Región"] = new_reg
                        target_item["Criterio"] = new_crit
                        _save_history(history_data)
                        st.success("Registro actualizado.")
                        st.rerun()
            else:
                st.info("Aún no hay altas registradas.")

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

            teams_data, names_by_id = [], {}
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
                day_c, hour_c, slot_c, rows = (
                    Counter(),
                    Counter(),
                    Counter(),
                    [],
                )

                for m in xml_fix.findall(".//Match"):
                    dt_str = _val(m, "MatchDate", "Date")
                    h_node = m.find(".//HomeTeam")
                    a_node = m.find(".//AwayTeam")

                    hid = _val(h_node, "HomeTeamID")
                    aid = _val(a_node, "AwayTeamID")
                    h_lbl = (
                        _val(h_node, "HomeTeamName")
                        or names_by_id.get(str(hid))
                        or (f"Equipo {hid}" if hid else "Local")
                    )
                    a_lbl = (
                        _val(a_node, "AwayTeamName")
                        or names_by_id.get(str(aid))
                        or (f"Equipo {aid}" if aid else "Visitante")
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
                            pid = _val(p, "YouthPlayerID")
                            pname = (
                                f"{_val(p, 'FirstName')} {_val(p, 'LastName')}"
                            ).strip() or _val(p, "Name", "YouthPlayerName")
                            p_rows.append(
                                {
                                    "ID": pid,
                                    "Academia": row["Academia"],
                                    "Juvenil": pname,
                                }
                            )
                    except Exception:
                        continue
                st.session_state["yl_players_cache"] = p_rows

            cached_players = st.session_state.get("yl_players_cache", [])
            if cached_players:
                acad_options = ["Todas"] + sorted(
                    {r["Academia"] for r in cached_players if r.get("Academia")}
                )
                f_col1, f_col2 = st.columns(2)
                sel_acad = f_col1.selectbox("Filtrar por academia", acad_options)
                q_text = f_col2.text_input("Buscar por nombre o ID").strip().lower()

                filtered_players = [
                    r
                    for r in cached_players
                    if (sel_acad == "Todas" or r["Academia"] == sel_acad)
                    and (
                        not q_text
                        or q_text in str(r.get("Juvenil", "")).lower()
                        or q_text in str(r.get("ID", "")).lower()
                    )
                ]
                st.caption(
                    f"Mostrando {len(filtered_players)} de {len(cached_players)} juveniles."
                )
                st.dataframe(filtered_players, use_container_width=True)

            if st.checkbox("Probar ficha individual (youthplayer)"):
                sample_pid = None
                if cached_players and str(cached_players[0].get("ID", "")).isdigit():
                    sample_pid = str(cached_players[0]["ID"])
                elif teams_data and str(teams_data[0]["ID Academia"]).isdigit():
                    try:
                        pl0 = chpp.request(
                            file="youthplayerlist",
                            youthTeamId=int(teams_data[0]["ID Academia"]),
                        ).find(".//YouthPlayer")
                        if pl0 is not None:
                            sample_pid = _val(pl0, "YouthPlayerID")
                    except Exception:
                        pass

                if sample_pid and sample_pid.isdigit():
                    try:
                        yp_xml = chpp.request(
                            file="youthplayer", youthPlayerId=int(sample_pid)
                        )
                        st.write(f"Juvenil individual ({sample_pid}):")
                        st.code(
                            {
                                c.tag: (c.text or "").strip()
                                for c in yp_xml.findall(".//*")
                                if len(c) == 0
                            },
                            language="python",
                        )
                    except Exception as e_yp:
                        st.info(
                            f"Ficha individual ({sample_pid}) no disponible con este token/permiso: {e_yp}"
                        )
                else:
                    st.info("No se encontró un ID de juvenil para probar.")

        except Exception as e:
            st.warning(f"No se pudo consultar la liga juvenil: {e}")


with tab3:
    import json
    from pathlib import Path

    st.subheader("🗺️ Análisis Regional y Ventanas de Ojeador")

    log_path = Path("historial_academia.json")
    if log_path.exists():
        try:
            hist_records = json.loads(log_path.read_text(encoding="utf-8"))
        except Exception:
            hist_records = []
    else:
        hist_records = []

    now_dt = datetime.now()
    parsed_times = []
    hour_counts = Counter({f"{h:02d}:00": 0 for h in range(24)})
    weekday_counts = Counter()
    region_counts = Counter()
    crit_counts = Counter()

    for rec in hist_records:
        dt_raw = str(rec.get("Detectado") or "").strip()
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
            try:
                dt_obj = datetime.strptime(dt_raw, fmt)
                parsed_times.append(dt_obj)
                hour_counts[f"{dt_obj.hour:02d}:00"] += 1
                weekday_counts[dt_obj.strftime("%A")] += 1
                break
            except ValueError:
                continue

        reg_val = (
            str(rec.get("Región") or "Sin especificar").strip()
            or "Sin especificar"
        )
        crit_val = (
            str(rec.get("Criterio") or "Cualquier tipo de jugador").strip()
            or "Cualquier tipo de jugador"
        )
        region_counts[reg_val] += 1
        crit_counts[crit_val] += 1

    if parsed_times:
        last_dt = max(parsed_times)
        hours_since_last = round(
            (now_dt - last_dt).total_seconds() / 3600.0, 1
        )
        last_dt_label = last_dt.strftime("%Y-%m-%d %H:%M")
    else:
        hours_since_last = None
        last_dt_label = "Sin registros aún"

    k1, k2, k3 = st.columns(3)
    k1.metric(
        "Horas desde última alta registrada",
        f"{hours_since_last} h" if hours_since_last is not None else "N/D",
    )
    k2.metric("Última alta detectada", last_dt_label)
    k3.metric("Altas históricas en log", len(hist_records))

    st.divider()
    st.subheader("🕒 Distribución horaria y búsqueda de huecos")
    if parsed_times:
        st.bar_chart(dict(hour_counts))

        quiet_slots = sorted(
            hour_counts.items(), key=lambda kv: (kv[1], kv[0])
        )
        st.caption(
            "Horas con menor registro en tu historial (candidatas a franja tranquila):"
        )
        st.dataframe(
            [
                {"Hora": h, "Altas registradas": c}
                for h, c in quiet_slots[:8]
            ],
            use_container_width=True,
        )

        if weekday_counts:
            st.caption("Actividad por día de la semana en tu registro:")
            st.bar_chart(dict(weekday_counts))
    else:
        st.info(
            "Aún no hay marcas de tiempo suficientes en historial_academia.json para graficar franjas."
        )

    st.divider()
    st.subheader("📍 Regiones y criterios en tu historial")
    col_r, col_c = st.columns(2)

    with col_r:
        st.caption("Frecuencia por región registrada")
        if region_counts:
            st.dataframe(
                [
                    {"Región": r, "Registros": c}
                    for r, c in region_counts.most_common()
                ],
                use_container_width=True,
            )
        else:
            st.info("Sin datos regionales aún.")

    with col_c:
        st.caption("Frecuencia por criterio / posición")
        if crit_counts:
            st.dataframe(
                [
                    {"Criterio": cr, "Registros": c}
                    for cr, c in crit_counts.most_common()
                ],
                use_container_width=True,
            )
        else:
            st.info("Sin criterios registrados aún.")

    st.divider()
    st.subheader("🎯 Evaluador rápido antes de llamar a ojeadores")

    eval_regions = [
        "Andalucía",
        "Aragón",
        "Asturias",
        "Barcelona",
        "Canarias",
        "Cantabria",
        "Castilla y León",
        "Castilla-La Mancha",
        "Catalunya",
        "Ceuta y Melilla",
        "Comunitat Valenciana",
        "Euskadi",
        "Extremadura",
        "Galicia",
        "Illes Balears",
        "La Rioja",
        "Madrid",
        "Murcia",
        "Navarra",
        "Sin especificar",
    ]
    eval_criteria = [
        "Cualquier tipo de jugador",
        "Portero",
        "Defensa",
        "Defensa lateral",
        "Mediocampo",
        "Extremo",
        "Delantero",
    ]

    ev_c1, ev_c2, ev_c3 = st.columns(3)
    target_hour = ev_c1.selectbox(
        "Hora objetivo a evaluar",
        [f"{h:02d}:00" for h in range(24)],
        index=now_dt.hour,
        key="eval_target_hour",
    )
    target_reg = ev_c2.selectbox(
        "Región prevista",
        eval_regions,
        key="eval_target_reg",
    )
    target_crit = ev_c3.selectbox(
        "Criterio / posición prevista",
        eval_criteria,
        key="eval_target_crit",
    )

    hour_hits = hour_counts.get(target_hour, 0)
    reg_hits = region_counts.get(target_reg, 0)
    crit_hits = crit_counts.get(target_crit, 0)

    if hour_hits == 0:
        slot_verdict = (
            "Hueco libre en tu historial (0 registros a esa hora)"
        )
    elif hour_hits == 1:
        slot_verdict = (
            "Actividad baja en tu historial (1 registro a esa hora)"
        )
    else:
        slot_verdict = f"Franja con movimiento registrado ({hour_hits} registros a esa hora)"

    st.info(
        f"**Evaluación para {target_hour}** · {slot_verdict}\n\n"
        f"- **Región ({target_reg}):** {reg_hits} registro(s) previo(s) en tu log.\n"
        f"- **Criterio ({target_crit}):** {crit_hits} registro(s) previo(s) en tu log."
    )
