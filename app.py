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

# --- GESTOR DE ACADEMIAS PROPIAS (SIN chpp.user() NI chpp.team()) ---
academies_cfg_path = Path("academias_propias.json")
saved_academies = _load_json(academies_cfg_path, [])

secret_default_yid = (
    _get_secret("YOUTH_TEAM_ID")
    or _get_secret("HATTRICK_YOUTH_TEAM_ID")
    or ""
).strip()

if secret_default_yid and not any(
    str(item.get("youth_id")) == secret_default_yid
    for item in saved_academies
):
    saved_academies.insert(
        0,
        {
            "youth_id": secret_default_yid,
            "label": "Academia Principal",
            "country": "España",
        },
    )
    _save_json(academies_cfg_path, saved_academies)

with st.sidebar.expander("➕ Añadir academia (España / Camerún / Gibraltar)"):
    new_yid = st.text_input("Youth Team ID", key="sidebar_new_yid")
    new_label = st.text_input(
        "Nombre / Etiqueta (ej. Camerún)", key="sidebar_new_label"
    )
    new_country = st.text_input(
        "País / Liga (ej. Camerún)",
        value="Camerún",
        key="sidebar_new_country",
    )
    if st.button("Guardar academia", key="sidebar_btn_save_yid"):
        clean_yid = new_yid.strip()
        if clean_yid:
            clean_label = new_label.strip() or f"Academia {clean_yid}"
            clean_country = new_country.strip() or "País"
            updated_ac = [
                item
                for item in saved_academies
                if str(item.get("youth_id")) != clean_yid
            ]
            updated_ac.append(
                {
                    "youth_id": clean_yid,
                    "label": clean_label,
                    "country": clean_country,
                }
            )
            _save_json(academies_cfg_path, updated_ac)
            st.rerun()

if saved_academies:
    ac_labels = [
        f"{item.get('label')} ({item.get('country', 'País')}) · YID {item.get('youth_id')}"
        for item in saved_academies
    ]
    sel_ac_idx = st.sidebar.selectbox(
        "🌍 Academia / País activo",
        range(len(ac_labels)),
        format_func=lambda idx: ac_labels[idx],
        key="sidebar_active_academy_idx",
    )
    active_ac_cfg = saved_academies[sel_ac_idx]
    youth_id = str(active_ac_cfg.get("youth_id") or "").strip()
    active_ac_label = str(active_ac_cfg.get("label") or f"Academia {youth_id}")
    active_country = str(active_ac_cfg.get("country") or "País").strip()
else:
    manual_direct_yid = st.sidebar.text_input(
        "Introduce tu Youth Team ID",
        value="",
        key="sidebar_direct_yid_input",
    ).strip()
    if manual_direct_yid and st.sidebar.button(
        "Usar este Youth Team ID", key="sidebar_btn_use_direct_yid"
    ):
        saved_academies = [
            {
                "youth_id": manual_direct_yid,
                "label": "Academia Principal",
                "country": "España",
            }
        ]
        _save_json(academies_cfg_path, saved_academies)
        st.rerun()
    youth_id = manual_direct_yid
    active_ac_label = "Academia"
    active_country = "País"

active_ac_key = youth_id or "default"
history_filename = f"historial_academia_{active_ac_key}.json"

st.sidebar.markdown("---")
st.sidebar.caption(f"Academia activa: **{active_ac_label}**")
st.sidebar.caption(f"País / Referencia: **{active_country}**")
st.sidebar.caption(f"Youth Team ID: **{youth_id or 'Pendiente'}**")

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
            "Introduce tu **Youth Team ID** en la barra lateral para cargar tu academia y registrar altas."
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
                key=f"scout_default_region_{active_ac_key}",
            )
            default_crit = c_crit.selectbox(
                "Criterio / posición actual",
                CRITERIA_OPTIONS,
                key=f"scout_default_crit_{active_ac_key}",
            )
            if default_crit == "Otro / Personalizado":
                active_crit = (
                    c_extra.text_input(
                        "Especifica criterio",
                        key=f"scout_custom_crit_{active_ac_key}",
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
                        key=f"edit_hist_player_sel_{active_ac_key}",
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
                        key=f"edit_hist_reg_{active_ac_key}",
                    )
                    new_crit = e2.selectbox(
                        "Criterio",
                        crit_choices,
                        index=crit_choices.index(cur_crit),
                        key=f"edit_hist_crit_{active_ac_key}",
                    )

                    if st.button(
                        "Guardar cambios en este registro",
                        key=f"btn_save_hist_{active_ac_key}",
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
    st.subheader("🔎 Ojeadores y Ventana Semanal")
    st.info(
        "En Hattrick puedes llamar a tus ojeadores una vez por semana a partir del **sábado a las 02:00**."
    )

    hist_t2 = _load_json(Path(history_filename), [])
    if hist_t2:
        st.caption(f"Últimos movimientos registrados en {active_ac_label}:")
        st.dataframe(list(reversed(hist_t2[-15:])), use_container_width=True)
    else:
        st.caption("Aún no hay registros de llamadas/altas en esta academia.")


# --- PESTAÑA 3: RADAR NACIONAL DE ACADEMIAS (POR LISTA DE YOUTH IDS) ---
with tab3:
    safe_country_slug = (
        "".join(
            ch if ch.isalnum() else "_" for ch in active_country.lower()
        ).strip("_")
        or "pais"
    )
    st.subheader(f"📡 Radar Nacional de Academias — {active_country}")
    st.caption(
        "Añade los Youth Team IDs de las academias que quieras monitorizar en este país "
        "(ideal para Camerún con ~100 equipos o Gibraltar) y escanea instantáneas para detectar "
        "picos tras el sábado 02:00 y franjas con menos altas."
    )

    radar_pool_path = Path(f"radar_pool_{safe_country_slug}.json")
    radar_snap_path = Path(f"radar_snap_{safe_country_slug}.json")

    radar_pool = _load_json(radar_pool_path, [])
    snap_state = _load_json(
        radar_snap_path,
        {"known_players": {}, "events": [], "last_scan": None},
    )

    with st.expander("📋 Gestionar lista de academias a escanear en este país"):
        bulk_ids_text = st.text_area(
            "Pega Youth Team IDs (separados por comas, espacios o saltos de línea)",
            placeholder="Ej. 123456, 789012\n345678",
            key=f"radar_bulk_ids_{safe_country_slug}",
        )
        col_p1, col_p2 = st.columns(2)
        if col_p1.button(
            "Añadir IDs a la lista",
            key=f"btn_add_radar_ids_{safe_country_slug}",
        ):
            tokens = [
                tok.strip()
                for tok in bulk_ids_text.replace(",", "\n").splitlines()
                if tok.strip().isdigit()
            ]
            existing_set = {
                str(x.get("youth_id")) for x in radar_pool if x.get("youth_id")
            }
            added_n = 0
            for tk in tokens:
                if tk not in existing_set:
                    existing_set.add(tk)
                    radar_pool.append(
                        {"youth_id": tk, "region": "Sin especificar"}
                    )
                    added_n += 1
            _save_json(radar_pool_path, radar_pool)
            st.success(f"Añadidos {added_n} IDs nuevos a {active_country}.")
            st.rerun()

        if col_p2.button(
            "Limpiar lista de academias",
            key=f"btn_clear_radar_ids_{safe_country_slug}",
        ):
            radar_pool = []
            _save_json(radar_pool_path, radar_pool)
            st.rerun()

        if radar_pool:
            st.caption(
                f"Academias configuradas en {active_country}: **{len(radar_pool)}**"
            )
            st.dataframe(radar_pool, use_container_width=True)

    c_s1, c_s2 = st.columns([2, 2])
    run_radar_scan = c_s1.button(
        "📡 Escanear pulso ahora",
        key=f"btn_run_radar_{safe_country_slug}",
    )
    max_radar_items = c_s2.number_input(
        "Máximo de academias por escaneo",
        min_value=1,
        max_value=250,
        value=120,
        key=f"radar_limit_{safe_country_slug}",
    )

    st.caption(
        f"Academias en lista: **{len(radar_pool)}** | "
        f"Último escaneo: **{snap_state.get('last_scan') or 'Nunca'}**"
    )

    if run_radar_scan:
        if not radar_pool:
            st.warning(
                "Primero añade uno o más Youth Team IDs en el desplegable superior."
            )
        else:
            target_batch = radar_pool[: int(max_radar_items)]
            now_scan_dt = datetime.now()
            now_scan_str = now_scan_dt.strftime("%Y-%m-%d %H:%M")
            known_p = snap_state.get("known_players", {})
            events_list = snap_state.get("events", [])
            is_first_baseline = len(known_p) == 0
            new_detected = 0

            with st.spinner(
                f"Escaneando {len(target_batch)} academias..."
            ):
                prog = st.progress(0.0)
                for idx_ac, ac_item in enumerate(target_batch):
                    yid_val = str(ac_item.get("youth_id", "")).strip()
                    reg_val = str(
                        ac_item.get("region", "Sin especificar")
                    ).strip()
                    if yid_val.isdigit():
                        try:
                            yt_obj = chpp.youth_team(int(yid_val))
                            pl_fn = getattr(yt_obj, "players", None)
                            pl_list = (
                                pl_fn() if callable(pl_fn) else (pl_fn or [])
                            )
                            for p_item in pl_list:
                                pid_s = str(
                                    getattr(p_item, "id", "")
                                ).strip()
                                if pid_s and pid_s not in known_p:
                                    known_p[pid_s] = now_scan_str
                                    if not is_first_baseline:
                                        new_detected += 1
                                        events_list.append(
                                            {
                                                "Detectado": now_scan_str,
                                                "Hora": f"{now_scan_dt.hour:02d}:00",
                                                "Día": now_scan_dt.strftime(
                                                    "%A"
                                                ),
                                                "YouthID": yid_val,
                                                "Región": reg_val,
                                                "PlayerID": pid_s,
                                            }
                                        )
                        except Exception:
                            pass
                    prog.progress((idx_ac + 1) / max(len(target_batch), 1))

            snap_state["known_players"] = known_p
            snap_state["events"] = events_list
            snap_state["last_scan"] = now_scan_str
            _save_json(radar_snap_path, snap_state)

            if is_first_baseline:
                st.info(
                    f"Línea base guardada con {len(known_p)} juveniles activos. "
                    "Los siguientes escaneos detectarán las altas nuevas con hora y día."
                )
            else:
                st.success(
                    f"Escaneo finalizado: **{new_detected}** altas nuevas detectadas."
                )

    events_recorded = snap_state.get("events", [])
    now_dt = datetime.now()

    if events_recorded:
        ev_times = []
        ev_hours = Counter({f"{h:02d}:00": 0 for h in range(24)})
        for ev in events_recorded:
            try:
                dt_e = datetime.strptime(ev["Detectado"], "%Y-%m-%d %H:%M")
                ev_times.append(dt_e)
                ev_hours[f"{dt_e.hour:02d}:00"] += 1
            except Exception:
                pass

        hrs_idle = (
            round((now_dt - max(ev_times)).total_seconds() / 3600.0, 1)
            if ev_times
            else None
        )
        m1, m2, m3 = st.columns(3)
        m1.metric(
            "Horas sin altas detectadas",
            f"{hrs_idle} h" if hrs_idle is not None else "N/D",
        )
        m2.metric("Altas nuevas post-base", len(events_recorded))
        m3.metric("Academias en lista", len(radar_pool))

        st.caption("Altas nuevas detectadas por franja horaria:")
        st.bar_chart(dict(ev_hours))
        st.dataframe(
            list(reversed(events_recorded[-25:])), use_container_width=True
        )
    else:
        st.info(
            "Aún no hay altas nuevas post-base en este radar. Añade IDs de academias y pulsa "
            "'Escanear pulso ahora' (haz una captura inicial y luego compara tras el sábado 02:00)."
        )
