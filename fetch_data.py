"""
fetch_data.py - get data from every API and save it in DATA/.

Run it:  python fetch_data.py
"""

from app_model.datasets import ALL

if __name__ == "__main__":
    for dataset in ALL:
        print(f"Fetching {dataset.label}...")
        data = dataset.fetch()
        if data is None:
            continue
        try:
            dataset.save(dataset.tidy(data))
        except (KeyError, TypeError) as error:          # the API changed the shape of its reply
            print(f"Unexpected reply, {dataset.label} skipped:", error)
