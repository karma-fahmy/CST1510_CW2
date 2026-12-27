"""
views.py - the four screens (Data, Dashboard, Manage, Ask AI), shared by every API's page.
"""

import os

import pandas as pd
import plotly.express as px
import streamlit as st

from app_model.ai import AI_PROVIDER, ask_ai
from app_model.db import connect_database
from app_model.records import (add_record, count_records, delete_record, get_all_records,
                               get_columns, search_records, update_record)
from app_model.schema import create_user_table
from app_model.session import require_login
from app_model.setup import load_missing_tables
from app_model.users import is_admin


def find_setting(name):
    """Look in an environment variable first, then in .streamlit/secrets.toml."""
    value = os.environ.get(name)
    if value:
        return value
    try:
        return st.secrets[name]
    except Exception:          # no secrets file, or no such setting
        return None


def find_api_key():
    return find_setting("AI_API_KEY")


def show_data(table):
    conn = connect_database()

    df = get_all_records(conn, table)
    if df.empty:
        st.info("No data for this dataset yet. Run `python fetch_data.py`, then `python load_data.py`.")
        st.stop()

    # search
    left, right = st.columns([1, 2])
    search_column = left.selectbox("Search in column", get_columns(conn, table))
    search_text = right.text_input("Contains")
    if search_text:
        df = search_records(conn, search_column, search_text, table)

    # sort
    sort_column = st.selectbox("Sort by", df.columns)
    largest_first = st.checkbox("Largest first", value=True)
    df = df.sort_values(sort_column, ascending=not largest_first)

    st.caption(f"Showing {len(df)} of {count_records(conn, table)} rows")
    st.dataframe(df, hide_index=True)
    conn.close()


def draw_map(points, name, colour, details, one_picked):
    """An outline world map that works without WebGL. Hover over a dot for its details."""
    colours = {"5 and above": "#d62728", "4 to 4.9": "#ff7f0e", "below 4": "#f2c200",
               "10 million or more": "#d62728", "1 to 10 million": "#ff7f0e", "under 1 million": "#f2c200"}
    fig = px.scatter_geo(points, lat="latitude", lon="longitude", size="size", color=colour,
                         color_discrete_map=colours, hover_name=name, size_max=25,
                         hover_data={**details, "size": False, colour: False,
                                     "latitude": False, "longitude": False})
    fig.update_traces(marker_sizemin=4)
    fig.update_geos(projection_type="natural earth", showcountries=True, showland=True, landcolor="#e5e5e5")
    if one_picked:          # zoom in on a single choice
        fig.update_geos(center={"lat": points["latitude"].iloc[0], "lon": points["longitude"].iloc[0]},
                        projection_scale=4)
    fig.update_layout(height=550, margin={"l": 0, "r": 0, "t": 0, "b": 0}, legend_title_text="")
    st.plotly_chart(fig)


def show_magnitude_map(df):
    """A map where you can pick earthquakes, and hover over a dot to see which one it is."""
    st.subheader("Magnitude map")
    if not {"latitude", "longitude", "mag"} <= set(df.columns):
        st.info("No coordinates yet. Run `python fetch_data.py`, then `python load_data.py`.")
        return
    points = df.dropna(subset=["latitude", "longitude", "mag"]).sort_values("mag", ascending=False)
    if points.empty:
        st.info("No earthquakes with coordinates to show.")
        return

    # one readable name per earthquake, strongest first
    names = {row.row_id: f"M{row.mag} - {row.place} ({row.time})" for row in points.itertuples()}
    picked = st.multiselect("Choose earthquakes (leave empty to show all)", list(names),
                            format_func=names.get)
    if picked:
        points = points[points["row_id"].isin(picked)]

    points = points[["place", "mag", "time", "depth_km", "latitude", "longitude"]].copy()
    points["size"] = 2 ** points["mag"]          # stronger earthquakes get bigger dots
    points["strength"] = ["5 and above" if m >= 5 else "4 to 4.9" if m >= 4 else "below 4"
                          for m in points["mag"]]
    draw_map(points, name="place", colour="strength",
             details={"mag": True, "depth_km": True, "time": True}, one_picked=len(picked) == 1)
    if picked:
        st.dataframe(points[["place", "mag", "depth_km", "time"]], hide_index=True)


def show_covid_map(df):
    """A map where you can pick countries, and hover over a dot to see their figures."""
    st.subheader("COVID-19 map")
    if not {"latitude", "longitude"} <= set(df.columns):
        st.info("No coordinates yet. Run `python fetch_data.py`, then `python load_data.py`.")
        return
    points = df.dropna(subset=["latitude", "longitude", "cases"]).sort_values("cases", ascending=False)
    if points.empty:
        st.info("No countries with coordinates to show.")
        return

    names = {row.row_id: row.country for row in points.itertuples()}
    picked = st.multiselect("Choose countries (leave empty to show all)", list(names),
                            format_func=names.get)
    if picked:
        points = points[points["row_id"].isin(picked)]

    points = points[["country", "cases", "deaths", "active", "latitude", "longitude"]].copy()
    points["size"] = points["cases"]
    points["level"] = ["10 million or more" if c >= 10_000_000 else "1 to 10 million" if c >= 1_000_000
                       else "under 1 million" for c in points["cases"]]
    draw_map(points, name="country", colour="level",
             details={"cases": True, "deaths": True, "active": True}, one_picked=len(picked) == 1)
    if picked:
        st.dataframe(points[["country", "cases", "deaths", "active"]], hide_index=True)


def show_dashboard(table):
    conn = connect_database()
    df = get_all_records(conn, table)
    conn.close()

    if df.empty:
        st.info("The database is empty. Run `python load_data.py` in the terminal first.")
        st.stop()

    # choose what to look at
    text_columns = [c for c in df.select_dtypes(exclude="number").columns if c != "id"]
    number_columns = [c for c in df.select_dtypes("number").columns if c not in ("row_id", "id", "latitude", "longitude")]

    preferred = [c for c in ("mag_type", "continent", "language", "author") if c in text_columns]
    start = text_columns.index(preferred[0]) if preferred else 0
    category = st.sidebar.selectbox("Group by (text column)", text_columns, index=start)
    value = st.sidebar.selectbox("Measure (number column)", number_columns)

    # filter
    choices = sorted(df[category].dropna().unique())
    chosen = st.sidebar.multiselect(f"Show these {category} values", choices, default=choices)
    df = df[df[category].isin(chosen)].dropna(subset=[value])

    if df.empty:
        st.warning("No rows match these filters.")
        st.stop()

    # headline numbers
    c1, c2, c3 = st.columns(3)
    c1.metric("Rows", len(df))
    c2.metric(f"Average {value}", round(df[value].mean(), 2))
    c3.metric(f"Highest {value}", df[value].max())

    # magnitude map (earthquakes only)
    if table == "records":
        show_magnitude_map(df)
    elif table == "covid":
        show_covid_map(df)

    # charts
    left, right = st.columns(2)
    left.subheader(f"Rows per {category}")
    left.bar_chart(df[category].value_counts())
    right.subheader(f"Average {value} per {category}")
    right.bar_chart(df.groupby(category)[value].mean())

    st.subheader(f"Every row: {value}")
    st.line_chart(df[value].reset_index(drop=True))


def show_manage(table):
    conn = connect_database()
    if not is_admin(conn, st.session_state["username"], find_setting("ADMIN_USERNAME")):
        st.warning("Only an admin can change the data.")
        conn.close()
        return

    df = get_all_records(conn, table)
    if df.empty:
        st.info("The database is empty. Run `python load_data.py` in the terminal first.")
        st.stop()

    columns = get_columns(conn, table)
    is_number = {c: pd.api.types.is_numeric_dtype(df[c]) for c in columns}

    add_tab, edit_tab, delete_tab = st.tabs(["Add a row", "Edit a value", "Delete a row"])

    with add_tab:
        with st.form("add_form"):
            values = {}
            for column in columns:
                if is_number[column]:
                    values[column] = st.number_input(column, value=0.0)
                else:
                    values[column] = st.text_input(column)
            if st.form_submit_button("Add row"):
                if any(isinstance(x, str) and not x.strip() for x in values.values()):
                    st.error("Please fill in every text box.")
                elif "id" in df and str(values["id"]) in df["id"].astype(str).tolist():
                    st.error("That id already exists.")
                else:
                    add_record(conn, values, table)
                    st.success("Row added.")

    with edit_tab:
        row_id = st.number_input("row_id (shown on the Data page)", min_value=1, step=1, key="edit_id")
        column = st.selectbox("Column to change", columns, key="edit_col")
        if is_number[column]:
            new_value = st.number_input("New value", value=0.0, key="edit_number")
        else:
            new_value = st.text_input("New value", key="edit_text")
        if st.button("Save change"):
            if update_record(conn, int(row_id), column, new_value, table):
                st.success("Updated.")
            else:
                st.error("No row has that id.")

    with delete_tab:
        delete_id = st.number_input("row_id of the row to delete", min_value=1, step=1, key="delete_id")
        sure = st.checkbox("Yes, delete it for good")
        if st.button("Delete row", disabled=not sure):
            if delete_record(conn, int(delete_id), table):
                st.success("Deleted.")
            else:
                st.error("No row has that id.")

    conn.close()


def show_ask_ai(table):
    st.caption(f"Provider: {AI_PROVIDER}")

    api_key = find_api_key()
    if not api_key:
        st.info(
            "This page needs an API key.\n\n"
            "1. Get a free key at console.groq.com (or use an OpenAI key).\n"
            "2. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`.\n"
            "3. Paste your key in it, then restart the app."
        )
        st.stop()

    conn = connect_database()
    df = get_all_records(conn, table)
    conn.close()
    if df.empty:
        st.info("The database is empty. Run `python load_data.py` first.")
        st.stop()

    chat_key = f"chat_{table}"          # a separate chat for each dataset
    if chat_key not in st.session_state:
        st.session_state[chat_key] = []

    for message in st.session_state[chat_key]:
        with st.chat_message(message["role"]):
            st.write(message["content"])

    question = st.chat_input("Ask a question about the data")
    if question:
        with st.chat_message("user"):
            st.write(question)
        with st.spinner("Thinking..."):
            answer = ask_ai(question, df, api_key, st.session_state[chat_key])
        with st.chat_message("assistant"):
            st.write(answer)
        st.session_state[chat_key] += [
            {"role": "user", "content": question},
            {"role": "assistant", "content": answer},
        ]

    if st.session_state[chat_key] and st.button("Clear chat"):
        st.session_state[chat_key] = []
        st.rerun()


SECTIONS = {"Data": show_data, "Dashboard": show_dashboard, "Manage": show_manage, "Ask AI": show_ask_ai}


def show_menu(title, table):
    """One API's page: check the login, then show its own menu in the sidebar."""
    st.set_page_config(page_title=title, layout="wide")
    require_login()
    conn = connect_database()
    create_user_table(conn)
    load_missing_tables(conn)
    conn.close()
    section = st.sidebar.radio(f"{title} menu", list(SECTIONS), key=f"menu_{table}")
    st.title(f"{title}: {section}")
    SECTIONS[section](table)