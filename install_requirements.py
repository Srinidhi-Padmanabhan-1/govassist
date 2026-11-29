import subprocess
import sys

def install_packages():
    if sys.prefix == sys.base_prefix:
        print("[ERROR] Virtual environment is NOT active.")
        print("Activate 'governance_env' first, then re-run this script.")
        sys.exit(1)

    print("Upgrading pip...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", "pip"])

    print("Installing CPU-only PyTorch...")
    subprocess.check_call([
        sys.executable, "-m", "pip", "install", "torch",
        "--index-url", "https://download.pytorch.org/whl/cpu"
    ])

    packages = [
        "transformers",
        "sentencepiece",
        "accelerate",
        "huggingface_hub",
        "datasets",
        "sentence-transformers",
        "chromadb",
        "gradio",
        "langdetect",
        "reportlab",
        "python-dotenv",
        "pandas",
        "requests",
        "beautifulsoup4"
    ]

    print("Installing project dependencies...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", *packages])
    print("\n[SUCCESS] Environment is ready.")

if __name__ == "__main__":
    install_packages()