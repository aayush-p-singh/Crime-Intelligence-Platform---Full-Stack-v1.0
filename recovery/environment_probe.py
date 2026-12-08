"""Import-only environment verification; no application import/provider calls."""
import importlib
import importlib.metadata
import json
import platform

MODULES = {"Flask": "flask", "Flask-Cors": "flask_cors", "pandas": "pandas", "numpy": "numpy",
           "joblib": "joblib", "scikit-learn": "sklearn", "neo4j": "neo4j", "python-dotenv": "dotenv",
           "sarvamai": "sarvamai", "requests": "requests", "av": "av", "pytest": "pytest"}
for module in MODULES.values():
    importlib.import_module(module)
print(json.dumps({"python": platform.python_version(), "architecture": platform.machine(),
                  "imports": {name: importlib.metadata.version(name) for name in MODULES}}, indent=2))
