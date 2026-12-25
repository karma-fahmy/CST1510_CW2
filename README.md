# CST1510 CW2: data dashboard

Log in (or register), explore data from four APIs (earthquakes, COVID-19, GitHub, Open Library) and ask questions about it using the AI feature included in the app.

## Run it
    python -m pip install -r requirements.txt
    python fetch_data.py        # get the data from the API
    python load_data.py         # put it in the database
    streamlit run main.py       # start the app

To use the Ask AI page, copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and put your key in it (never upload that file) (make sure that the API key is from groq).

## Admin rights
Only admins can use Manage. Register, then run `python make_admin.py USERNAME`, or add your username to `.streamlit/secrets.toml` after you register.

## Test it
    python -m pytest

## Deploy (Streamlit Community Cloud)
1. Commit the code and the CSV files in `DATA/`, then push to GitHub. Never commit `secrets.toml`.
2. On share.streamlit.io create an app from the repository with `main.py` as the main file.
3. In the app's Secrets settings, paste `AI_API_KEY` and `ADMIN_USERNAME`.
4. Register the admin username straight away, so nobody else can take it.

The online database is temporary: registrations and edits can be lost when the app restarts.

## How it connects
API -> `datasets.py` -> CSV -> `records.py` (SQLite) -> `views.py` -> one page per API.
Login: `users.py` (bcrypt) and `session.py`.
