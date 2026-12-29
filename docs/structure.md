# GigRoute project layout

Open C:\GigRoute as the VS Code workspace. Use .venv\Scripts\python.exe
as the interpreter. requirements.txt records the Python dependencies.

| Path | Purpose |
| --- | --- |
| data/raw/ | Six original simulated CSVs from the seeded generator. Keep these unchanged during analysis. |
| data/processed/ | Derived training and evaluation data that can be rebuilt from the originals. |
| gigroute/ | Shared Python package for generation, validation, feature preparation, prediction and application logic. The __init__.py file marks it as a regular package. |
| notebooks/ | Exploratory analysis and explanations of data quality findings. |
| models/ | Saved Joblib models and fitted preprocessing pipelines. |
| database/ | SQLite schema scripts and local runtime database. |
| app.py | Streamlit entry point for authentication, registration and role routing. |
| gigroute/*_ui.py | Admin, demo, company and partner screens. |
| gigroute/interface.py, interface.css and preview.html | Homepage, role dialogs, styles and illustrative maps. |
| static/ | Public courier artwork. Never place secrets or registration files here. |
| .streamlit/ | Theme and example OAuth settings. The real secrets file stays private. |
| run.ps1 | Windows launcher for the local database and Streamlit server. |
| tests/ | Repeatable checks for data integrity, models and application behavior. |
| docs/ | Project notes, design decisions and evaluation reports. |

Keep reusable calculations in gigroute/ so notebooks, tests and Streamlit
can call the same functions. For example, a single net earnings function
can serve both training data preparation and the earnings tracker.

The .gitignore file excludes the local environment, caches, secrets and
runtime SQLite files. Git tracks files, so empty directories stay local
until they contain tracked files.
