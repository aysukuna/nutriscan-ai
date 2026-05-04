import os, sys, subprocess, shutil

ROOT    = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(ROOT, "backend")
ENV     = os.path.join(BACKEND, ".env")

if not os.path.exists(ENV):
    with open(ENV, "w") as f:
        f.write("SECRET_KEY=nutriscan-dev-secret-2024\n")
        f.write("# GEMINI_API_KEY=your_key_here\n")
    print("[OK] Created .env")

print("\n[*] NutriScan AI starting at http://localhost:8000")
print("    Press Ctrl+C to stop.\n")

os.chdir(BACKEND)
subprocess.run([sys.executable, "main.py"])
