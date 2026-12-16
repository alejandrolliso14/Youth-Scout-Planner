from collections import Counter
from datetime import datetime
import json
import os
from pathlib import Path
from pychpp import CHPP
import streamlit as st

st.set_page_config(
    page_title="Youth Scout Planner",
    page_icon="⚽",
    layout="wide",
)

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


def _get_secret(key: str, default: str = "") -> str:
    try:
        if key in st.secrets:
            return str(st.secrets[key])
    except Exception:
        pass
    return os.environ.get(key, default)


def _load_json(p: Path, default_val):
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return default_val
    return default_val


def _save_json(p: Path, data_val):
    try:
        p.write_text(
            json.dumps(data_val, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception as e_io:
        st.caption(f"Aviso de almacenamiento local: {e_io}")


@st.cache_resource
def _init_chpp() -> CHPP:
    consumer_key = _get_secret("CONSUMER_KEY") or _get_secret(
        "HATTRICK_CONSUMER_KEY"
    )
    consumer_secret = _get_secret("CONSUMER_SECRET") or _get_secret(
        "HATTRICK_CONSUMER_SECRET"
    )
    access_token = _get_secret("ACCESS_TOKEN") or _get_secret(
        "HATTRICK_ACCESS_TOKEN"
    )
    access_token_secret = _get_secret("ACCESS_TOKEN_SECRET") or _get_secret(
        "HATTRICK_ACCESS_TOKEN_SECRET"
    )

    return CHPP(
        consumer_key,
        consumer_secret,
        access_token,
        access_token_secret,
    )


try:
    chpp = _init_chpp()
except Exception as e_auth:
    st.error(
        "No se pudo inicializar CHPP. Revisa `CONSUMER_KEY`, `CONSUMER_SECRET`, "
        "`ACCESS_TOKEN` y `ACCESS_TOKEN_SECRET` en `st.secrets`."
    )
    st.exception(e_auth)
    st.stop()

st.title("⚽ Youth Scout Planner")

# --- SELECTOR MULTI-EQUIPO POR ID (SIN LLAMAR A chpp.user()) ---
teams_config_path = Path("equipos_config.json")
saved_teams = _load_json(teams_config_path, [])

try:
    default_team = chpp.team()
    default_tid = str(getattr(default_team, "id", "") or "")
    default_tname = getattr(default_team, "name", f"Equipo {default_tid}")
except Exception as e_def:
    st.error(f"Error al consultar el equipo principal con chpp.team(): {e_def}")
    st.stop()

if default_tid and not any(
    str(item.get("team_id")) == default_tid for item in saved_teams
):
    saved_teams.insert(
        0,
        {
            "team_id": default_tid,
            "label": f"{default_tname} (Principal)",
            "youth_id": "",
        },
    )
    _save_json(teams_config_path, saved_teams)

with st.sidebar.expander("➕ Añadir otro equipo (Camerún / Gibraltar / etc.)"):
    new_tid_input = st.text_input("Team ID", key="add_team_id_input")
    new_tlabel_input = st.text_input(
        "Etiqueta (ej. Camerún)", key="add_team_label_input"
    )
    new_yid_input = st.text_input(
        "Youth Team ID (opcional)", key="add_youth_id_input"
    )
    if st.button("Guardar equipo", key="btn_save_new_team"):
        clean_tid = new_tid_input.strip()
        if clean_tid:
            clean_label = (
                new_tlabel_input.strip() or f"Equipo {clean_tid}"
            )
            clean_yid = new_yid_input.strip()
            updated = [
                item
                for item in saved_teams
                if str(item.get("team_id")) != clean_tid
            ]
            updated.append(
                {
                    "team_id": clean_tid,
                    "label": clean_label,
                    "youth_id": clean_yid,
                }
            )
            _save_json(teams_config_path, updated)
            st.rerun()

if saved_teams:
    choice_labels = [
        f"{item.get('label')} · ID {item.get('team_id')}"
        for item in saved_teams
    ]
    selected_idx = st.sidebar.selectbox(
        "🌍 Equipo / País activo",
        range(len(choice_labels)),
        format_func=lambda i: choice_labels[i],
        key="active_team_idx_select",
    )
    active_cfg = saved_teams[selected_idx]
    chosen_tid = str(active_cfg.get("team_id") or default_tid)
    manual_yid = str(active_cfg.get("youth_id") or "").strip()
else:
    chosen_tid = default_tid
    manual_yid = ""

try:
    if chosen_tid and chosen_tid != default_tid:
        team = chpp.team(int(chosen_tid))
    else:
        team = default_team
except Exception as e_t:
    st.warning(
        f"No se pudo cargar el Team ID {chosen_tid} ({e_t}). Usando equipo principal."
    )
    team = default_team

if manual_yid:
    youth_id = manual_yid
else:
    yt_attr = getattr(team, "youth_team", None)
    if callable(yt_attr):
        try:
            yt_resolved = yt_attr()
            youth_id = getattr(yt_resolved, "id", None)
        except Exception:
            youth_id = getattr(team, "youth_team_id", None)
    else:
        youth_id = getattr(yt_attr, "id", None) or getattr(
            team, "youth_team_id", None
        )

active_team_id = str(getattr(team, "id", chosen_tid or "default"))
active_league_obj = getattr(team, "league", None)
active_league_id = getattr(active_league_obj, "id", None)
active_league_name = getattr(active_league_obj, "name", "País actual")
history_filename = f"historial_academia_{active_team_id}.json"

st.sidebar.markdown("---")
st.sidebar.caption(f"Club activo: **{getattr(team, 'name', active_team_id)}**")
st.sidebar.caption(f"Liga / País: **{active_league_name}**")
st.sidebar.caption(f"Youth Team ID: **{youth_id or 'No disponible'}**")

tab1, tab2, tab3 = st.tabs(
    [
        "🏟️ Academia Juvenil",
        "🔎 Ojeadores y Llamadas",
        "📡 Radar Nacional y Análisis",
    ]
)

# --- PESTAÑA 1: ACADEMIA JUVENIL + REGISTRO AUTOMÁTICO ---
with tab1:
    log_path = Path(history_filename)
    history_data = _load_json(log_path, [])

    if not youth_id:
        st.info(
            "Sin academia juvenil activa en este equipo. Puedes indicar su Youth Team ID en la barra lateral."
        )
    else:
        try:
            yt = chpp.youth_team(int(youth_id))
            st.subheader(f"Academia: {yt.name} (ID: {yt.id})")
            pl_fn = getattr(yt, "players", None)
            players = pl_fn() if callable(pl_fn) else (pl_fn or [])

            c_reg, c_crit, c_extra = st.columns([2, 2, 2])
            default_region = c_reg.selectbox(
                "Región de búsqueda actual",
                REGIONS_ES,
                key=f"scout_default_region_{active_team_id}",
            )
            default_crit = c_crit.selectbox(
                "Criterio / posición actual",
                CRITERIA_OPTIONS,
                key=f"scout_default_crit_{active_team_id}",
            )
            if default_crit == "Otro / Personalizado":
                active_crit = (
                    c_extra.text_input(
                        "Especifica criterio",
                        key=f"scout_custom_crit_{active_team_id}",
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
                        known_by_id[pid].setdefault(
                            "Región", "Sin especificar"
                        )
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

            _save_json(log_path, history_data)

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

                with st.expander(
                    "Asignar o actualizar Región y Criterio a un registro"
                ):
                    labels_map = {
                        f"{item.get('ID')} · {item.get('Nombre')} ({item.get('Detectado')})": item
                        for item in reversed_hist
                    }
                    sel_key = st.selectbox(
                        "Selecciona juvenil del historial",
                        list(labels_map.keys()),
                        key=f"edit_hist_player_sel_{active_team_id}",
                    )
                    target_item = labels_map[sel_key]

                    reg_choices = list(REGIONS_ES)
                    cur_reg = target_item.get("Región") or "Sin especificar"
                    if cur_reg not in reg_choices:
                        reg_choices.append(cur_reg)

                    crit_choices = list(CRITERIA_OPTIONS)
                    cur_crit = (
                        target_item.get("Criterio")
                        or "Cualquier tipo de jugador"
                    )
                    if cur_crit not in crit_choices:
                        crit_choices.append(cur_crit)

                    e1, e2 = st.columns(2)
                    new_reg = e1.selectbox(
                        "Región",
                        reg_choices,
                        index=reg_choices.index(cur_reg),
                        key=f"edit_hist_reg_{active_team_id}",
                    )
                    new_crit = e2.selectbox(
                        "Criterio",
                        crit_choices,
                        index=crit_choices.index(cur_crit),
                        key=f"edit_hist_crit_{active_team_id}",
                    )

                    if st.button(
                        "Guardar cambios en este registro",
                        key=f"btn_save_hist_{active_team_id}",
                    ):
                        target_item["Región"] = new_reg
                        target_item["Criterio"] = new_crit
                        _save_json(log_path, history_data)
                        st.success("Registro actualizado.")
                        st.rerun()
            else:
                st.info("Aún no hay altas registradas.")

        except Exception as e:
            st.warning(f"Error en academia: {e}")


# --- PESTAÑA 2: OJEADORES Y LLAMADAS ---
with tab2:
    st.subheader("🔎 Ojeadores de la Academia")
    st.caption(
        "Recuerda que en Hattrick las llamadas a ojeadores se habilitan una vez por semana "
        "a partir del sábado a las 02:00."
    )

    if not youth_id:
        st.info("Sin academia juvenil activa en este equipo.")
    else:
        try:
            scouts_fn = getattr(chpp, "youth_scouts", None)
            scouts_list = []
            if callable(scouts_fn):
                res_sc = scouts_fn(int(youth_id))
                scouts_list = res_sc() if callable(res_sc) else (res_sc or [])
            else:
                yt_sc = chpp.youth_team(int(youth_id))
                sc_attr = getattr(yt_sc, "scouts", None)
                scouts_list = sc_attr() if callable(sc_attr) else (sc_attr or [])

            if scouts_list:
                scout_rows = []
                for sc in scouts_list:
                    scout_rows.append(
                        {
                            "ID": getattr(sc, "id", ""),
                            "Nombre": getattr(sc, "name", "N/D"),
                            "Región": getattr(
                                getattr(sc, "region", None),
                                "name",
                                getattr(sc, "region_id", "N/D"),
                            ),
                            "Habilidad / Estado": getattr(
                                sc, "status", getattr(sc, "last_call", "")
                            ),
                        }
                    )
                st.dataframe(scout_rows, use_container_width=True)
            else:
                st.info(
                    "No se listaron ojeadores o la información no está disponible para este equipo."
                )
        except Exception as e_sc:
            st.warning(f"No se pudieron consultar los ojeadores: {e_sc}")


# --- PESTAÑA 3: RADAR NACIONAL DE ACADEMIAS + ANÁLISIS ---
with tab3:
    st.subheader(f"📡 Radar Nacional de Academias ({active_league_name})")
    st.caption(
        "Escanea academias juveniles de la liga/país del equipo activo (ideal para Camerún con ~100 equipos o Gibraltar) "
        "y compara instantáneas para detectar el pulso tras el sábado 02:00 y las horas sin altas."
    )

    radar_cache_path = Path(
        f"radar_academias_{active_league_id or active_team_id}.json"
    )
    radar_snap_path = Path(
        f"radar_snapshot_{active_league_id or active_team_id}.json"
    )

    cached_academies = _load_json(radar_cache_path, [])
    snap_state = _load_json(
        radar_snap_path,
        {"known_players": {}, "events": [], "last_scan": None},
    )

    c_r1, c_r2, c_r3 = st.columns([2, 2, 2])
    discover_btn = c_r1.button(
        "1. Descubrir academias del país",
        key=f"btn_discover_{active_league_id or active_team_id}",
    )
    scan_btn = c_r2.button(
        "2. Escanear pulso ahora",
        key=f"btn_scan_{active_league_id or active_team_id}",
    )
    max_scan = c_r3.number_input(
        "Límite de academias por escaneo",
        min_value=10,
        max_value=250,
        value=120,
        step=10,
        key=f"radar_max_scan_{active_league_id or active_team_id}",
    )

    if discover_btn:
        if not active_league_id:
            st.warning(
                "No se pudo determinar el ID de liga/país del equipo activo."
            )
        else:
            with st.spinner(
                "Buscando divisiones y equipos con academia en el país..."
            ):
                discovered = []
                seen_yids = set()
                try:
                    wd = chpp.world_details(league_id=active_league_id)
                    leagues_list = getattr(wd, "leagues", None)
                    if callable(leagues_list):
                        leagues_list = leagues_list()
                    target_league = leagues_list[0] if leagues_list else None

                    num_levels = int(
                        getattr(target_league, "number_of_levels", 3) or 3
                    )
                    unit_ids = []
                    for lvl in range(1, min(num_levels + 1, 6)):
                        try:
                            llu = chpp.league_levels(
                                league_id=active_league_id, league_level=lvl
                            )
                            units = getattr(llu, "league_level_units", None)
                            if callable(units):
                                units = units()
                            for u in units or []:
                                uid = getattr(u, "id", None)
                                if uid:
                                    unit_ids.append(uid)
                        except Exception:
                            continue

                    prog = st.progress(0.0)
                    total_u = max(len(unit_ids), 1)
                    for idx_u, uid in enumerate(unit_ids):
                        try:
                            l_details = chpp.league_details(
                                league_level_unit_id=uid
                            )
                            t_list = getattr(l_details, "teams", None)
                            if callable(t_list):
                                t_list = t_list()
                            for tm in t_list or []:
                                tid = getattr(tm, "id", None)
                                if not tid:
                                    continue
                                try:
                                    t_full = chpp.team(tid)
                                    yt_f = getattr(t_full, "youth_team", None)
                                    yid_f = getattr(
                                        yt_f, "id", None
                                    ) or getattr(
                                        t_full, "youth_team_id", None
                                    )
                                    reg_f = getattr(
                                        getattr(t_full, "region", None),
                                        "name",
                                        "Desconocida",
                                    )
                                    if yid_f and str(yid_f) not in seen_yids:
                                        seen_yids.add(str(yid_f))
                                        discovered.append(
                                            {
                                                "youth_id": str(yid_f),
                                                "team_name": getattr(
                                                    t_full,
                                                    "name",
                                                    f"Team {tid}",
                                                ),
                                                "region": reg_f,
                                            }
                                        )
                                except Exception:
                                    continue
                        except Exception:
                            pass
                        prog.progress((idx_u + 1) / total_u)

                    cached_academies = discovered
                    _save_json(radar_cache_path, cached_academies)
                    st.success(
                        f"Caché actualizada: {len(cached_academies)} academias juveniles encontradas en {active_league_name}."
                    )
                except Exception as e_disc:
                    st.warning(
                        f"No se pudo completar el descubrimiento automático: {e_disc}"
                    )

    st.caption(
        f"Academias en caché para {active_league_name}: **{len(cached_academies)}** | "
        f"Último escaneo: **{snap_state.get('last_scan') or 'Nunca'}**"
    )

    if scan_btn:
        if not cached_academies:
            st.warning(
                "Primero pulsa '1. Descubrir academias del país' para generar la lista de academias."
            )
        else:
            to_scan = cached_academies[: int(max_scan)]
            now_scan_dt = datetime.now()
            now_scan_str = now_scan_dt.strftime("%Y-%m-%d %H:%M")
            known_p = snap_state.get("known_players", {})
            events_list = snap_state.get("events", [])
            is_first_baseline = len(known_p) == 0
            new_detected = 0

            with st.spinner(
                f"Escaneando {len(to_scan)} academias de {active_league_name}..."
            ):
                s_prog = st.progress(0.0)
                for i_ac, ac in enumerate(to_scan):
                    yid_s = ac.get("youth_id")
                    reg_s = ac.get("region", "Desconocida")
                    try:
                        yt_obj = chpp.youth_team(int(yid_s))
                        pl_s = getattr(yt_obj, "players", None)
                        pl_s = pl_s() if callable(pl_s) else (pl_s or [])
                        for p_item in pl_s:
                            pid_s = str(getattr(p_item, "id", "")).strip()
                            if pid_s and pid_s not in known_p:
                                known_p[pid_s] = now_scan_str
                                if not is_first_baseline:
                                    new_detected += 1
                                    events_list.append(
                                        {
                                            "Detectado": now_scan_str,
                                            "Hora": f"{now_scan_dt.hour:02d}:00",
                                            "Día": now_scan_dt.strftime("%A"),
                                            "Región": reg_s,
                                            "Academia": ac.get(
                                                "team_name", yid_s
                                            ),
                                            "PlayerID": pid_s,
                                        }
                                    )
                    except Exception:
                        pass
                    s_prog.progress((i_ac + 1) / max(len(to_scan), 1))

            snap_state["known_players"] = known_p
            snap_state["events"] = events_list
            snap_state["last_scan"] = now_scan_str
            _save_json(radar_snap_path, snap_state)

            if is_first_baseline:
                st.info(
                    f"Línea base inicializada con {len(known_p)} juveniles activos en {len(to_scan)} academias. "
                    "A partir del próximo escaneo se registrarán todas las altas nuevas con su hora exacta."
                )
            else:
                st.success(
                    f"Escaneo completado: **{new_detected}** altas nuevas detectadas en {active_league_name}."
                )

    events_recorded = snap_state.get("events", [])
    now_dt = datetime.now()

    if events_recorded:
        ev_times = []
        ev_hours = Counter({f"{h:02d}:00": 0 for h in range(24)})
        ev_regions = Counter()
        for ev in events_recorded:
            try:
                dt_e = datetime.strptime(ev["Detectado"], "%Y-%m-%d %H:%M")
                ev_times.append(dt_e)
                ev_hours[f"{dt_e.hour:02d}:00"] += 1
            except Exception:
                pass
            ev_regions[ev.get("Región", "Desconocida")] += 1

        hrs_idle = (
            round((now_dt - max(ev_times)).total_seconds() / 3600.0, 1)
            if ev_times
            else None
        )
        m_a, m_b, m_c = st.columns(3)
        m_a.metric(
            "Horas sin altas en el país",
            f"{hrs_idle} h" if hrs_idle is not None else "N/D",
        )
        m_b.metric("Altas nuevas capturadas (post-base)", len(events_recorded))
        m_c.metric("Academias monitorizadas", len(cached_academies))

        st.caption("Altas nuevas detectadas en el país por franja horaria:")
        st.bar_chart(dict(ev_hours))

        col_er1, col_er2 = st.columns(2)
        with col_er1:
            st.caption("Altas detectadas por región del país")
            st.dataframe(
                [
                    {"Región": r, "Altas": c}
                    for r, c in ev_regions.most_common()
                ],
                use_container_width=True,
            )
        with col_er2:
            st.caption("Últimas altas detectadas en el país")
            st.dataframe(
                list(reversed(events_recorded[-25:])),
                use_container_width=True,
            )
    else:
        st.info(
            "Todavía no hay altas nuevas post-base en este país. Pulsa '1. Descubrir academias del país' y luego "
            "'2. Escanear pulso ahora' (repítelo tras el sábado 02:00 y en distintas horas para medir picos y valles)."
        )

    st.divider()
    st.subheader("📓 Bitácora de llamadas de tu academia activa")
    hist_records = _load_json(Path(history_filename), [])
    if hist_records:
        st.dataframe(list(reversed(hist_records)), use_container_width=True)
    else:
        st.caption("Aún no hay registros en el historial de esta academia.")
