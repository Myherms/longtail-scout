import shutil, importlib.util
print("PIL:", bool(importlib.util.find_spec("PIL")))
for b in ("ffmpeg", "wkhtmltoimage", "chromium", "google-chrome", "convert"):
    print(b, "->", shutil.which(b))
