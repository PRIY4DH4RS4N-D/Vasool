from pathlib import Path
import shutil, json, hashlib
from invoice_scan import DATA, read_document

dest = Path("instance/vasool-web")
dest.mkdir(exist_ok=True)
for folder in ["static", "templates", "round2_data", "migrations"]:
    shutil.copytree(
        folder,
        dest / folder,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
for name in [
    "app.py",
    "demo.py",
    "operations.py",
    "model.py",
    "engine.py",
    "round2.py",
    "invoice_scan.py",
    "sandbox.py",
    "requirements.txt",
]:
    shutil.copy(name, dest)
(dest / "api").mkdir(exist_ok=True)
(dest / "api/index.py").write_text(
    'from demo import create_demo\napp=create_demo("/tmp",hosted=True)\n'
)
(dest / "vercel.json").write_text(
    json.dumps(
        {
            "framework": None,
            "rewrites": [{"source": "/(.*)", "destination": "/api/index.py"}],
            "functions": {
                "api/index.py": {
                    "includeFiles": "{templates/**,round2_data/**,migrations/**}"
                }
            },
        }
    )
)
folder = dest / "round2_data"
data = (DATA / "Vasool-OCR-KE-1042.pdf").read_bytes()
if (
    not (folder / "ocr.json").exists()
    or json.loads((folder / "ocr.json").read_text())["digest"]
    != hashlib.sha256(data).hexdigest()
):
    text, preview, evidence = read_document(data, "pdf")
    (folder / "ocr.json").write_text(
        json.dumps(
            dict(text=text, evidence=evidence, digest=hashlib.sha256(data).hexdigest())
        )
    )
    (folder / "preview.jpg").write_bytes(preview)
