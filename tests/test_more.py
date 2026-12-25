"""Extra tests: cleaning, edge cases and admin rights. No internet needed (requests is faked)."""

import pandas as pd
import pytest
import requests

from app_model import datasets
from app_model.db import connect_database
from app_model.records import get_all_records
from app_model.schema import create_user_table
from app_model.setup import load_missing_tables
from app_model.users import is_admin, migrate_users_file, register_user, update_role


@pytest.fixture
def conn(tmp_path):
    connection = connect_database(tmp_path / "test.db")
    create_user_table(connection)
    yield connection
    connection.close()


def test_earthquake_coordinates_are_split():
    data = {"features": [{"id": "a", "geometry": {"coordinates": [55.3, 25.2, 10]},
                          "properties": {"mag": 4, "place": "p", "time": 0, "magType": "mb",
                                         "sig": 1, "tsunami": 0}}]}
    row = datasets.EARTHQUAKES.tidy(data).iloc[0]
    assert (row["latitude"], row["longitude"], row["depth_km"]) == (25.2, 55.3, 10)


def test_covid_rows_without_a_continent_are_dropped():
    base = dict(country="x", cases=1, deaths=0, recovered=0, tests=0, population=1, active=1)
    data = [dict(base, continent="Asia", countryInfo={"_id": 784}),
            dict(base, continent="", countryInfo={"_id": None})]
    assert datasets.COVID.tidy(data)["id"].tolist() == [784]


def test_book_with_missing_fields_is_kept():
    data = {"docs": [{"key": "/works/1", "title": "t", "edition_count": 1}]}
    row = datasets.OPEN_LIBRARY.tidy(data).iloc[0]
    assert pd.isna(row["author"]) and pd.isna(row["first_publish_year"])


def test_network_failure_returns_none(monkeypatch):
    def offline(*args, **kwargs):
        raise requests.ConnectionError("offline")
    monkeypatch.setattr(datasets.requests, "get", offline)
    assert datasets.GITHUB.fetch() is None


def test_short_password_is_refused(conn):
    assert register_user(conn, "anna", "1234567")[0] is False


def test_empty_username_is_refused(conn):
    assert register_user(conn, "   ", "longenough1")[0] is False


def test_only_admins_are_admins(conn):
    register_user(conn, "anna", "longenough1")
    assert is_admin(conn, "anna") is False
    update_role(conn, "anna", "admin")
    assert is_admin(conn, "anna") is True


def test_admin_from_settings_must_be_registered(conn):
    assert is_admin(conn, "boss", "boss") is False
    register_user(conn, "boss", "longenough1")
    assert is_admin(conn, "boss", "BOSS") is True


def test_missing_table_gives_empty_result(conn):
    assert get_all_records(conn, "covid").empty


def test_loading_does_not_overwrite_existing_data(conn, tmp_path, monkeypatch):
    monkeypatch.setattr(datasets, "DATA_DIR", tmp_path)
    pd.DataFrame({"id": [1]}).to_csv(tmp_path / "covid.csv", index=False)
    assert load_missing_tables(conn, [datasets.COVID]) == ["COVID-19"]
    assert load_missing_tables(conn, [datasets.COVID]) == []


def test_blank_line_in_users_file_is_skipped(conn, tmp_path):
    path = tmp_path / "users.txt"
    path.write_text("kae,somehash\n\n")
    assert migrate_users_file(conn, path) == 1
