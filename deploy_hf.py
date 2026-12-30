import os
from huggingface_hub import HfApi
from huggingface_hub.errors import RepositoryNotFoundError
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.environ.get('HF_TOKEN', '')
if not TOKEN:
    print("Error: HF_TOKEN environment variable not set.")
    exit(1)

try:
    api = HfApi(token=TOKEN)
    user_info = api.whoami()
    username = user_info["name"]
    space_id = f"{username}/healthbot-pro"
    
    print(f"Creating or fetching Space: {space_id}...")
    try:
        api.space_info(repo_id=space_id)
    except RepositoryNotFoundError:
        api.create_repo(repo_id=space_id, repo_type="space", space_sdk="docker", exist_ok=True)

    # Sync runtime secrets from local .env to the Space (since .env is not uploaded)
    for secret_key in ("NVIDIA_API_KEY", "SECRET_KEY", "GOOGLE_MAPS_API_KEY"):
        secret_val = os.environ.get(secret_key, "").strip()
        if secret_val and not secret_val.startswith("your_"):
            api.add_space_secret(repo_id=space_id, key=secret_key, value=secret_val)
            print(f"Synced Space secret: {secret_key}")

    print("Uploading files to Hugging Face Spaces...")
    api.upload_folder(
        folder_path=".",
        repo_id=space_id,
        repo_type="space",
        ignore_patterns=[
            ".env",
            "__pycache__/*",
            "**/__pycache__/*",
            "*.pyc",
            "**/*.pyc",
            ".git/*",
            "venv/*",
            ".idea/*",
            ".vscode/*",
            "deploy_hf.py",
            "*.db",
            "**/*.db",
            "*.log"
        ]
    )
    
    print(f"\nDeployment triggered successfully!")
    print(f"View your app at: https://huggingface.co/spaces/{space_id}")
except Exception as e:
    print(f"Error during deployment: {str(e)}")
