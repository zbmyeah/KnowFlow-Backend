from app.config import ensure_users_dir, settings
import json

def set_global_settings(username: str):
    users_root = ensure_users_dir()
    user_dir = users_root / username
    settings_path = user_dir / 'library.json'
    with open(settings_path, "r", encoding="utf-8") as f:
        obj = json.load(f)
    
    global_settings = obj["settings"]

    settings.username = global_settings["username"]
    settings.zhipu_api_key = global_settings["zhipuApiKey"]
    settings.provider = global_settings["provider"]
    settings.ollama_model = global_settings["ollamaModel"]
    settings.ollama_endpoint = global_settings["ollamaEndpoint"]
    settings.cloud_model = global_settings["cloudModel"]
    settings.cloud_base_url = global_settings["cloudBaseUrl"]
    settings.cloud_api_key = global_settings["cloudApiKey"]
    settings.conversation_style = global_settings["conversationStyle"]
    settings.assistant_role = global_settings["assistantRole"]
    print("=" * 50)
    print(f"[global settings] 读取用户配置文件library.json进行全局设置")
    print(f"[global settings] Username: {settings.username}")
    print(f"[global settings] Zhipu API Key: {settings.zhipu_api_key}")
    print(f"[global settings] Provider: {settings.provider}")
    if settings.provider == "ollama":
        print(f"[global settings] Ollama Model: {settings.ollama_model}")
        print(f"[global settings] Ollama Endpoint: {settings.ollama_endpoint}")
    else:
        print(f"[global settings] Cloud Model: {settings.cloud_model}")
        print(f"[global settings] Cloud Base URL: {settings.cloud_base_url}")
        print(f"[global settings] Cloud API Key: {settings.cloud_api_key}")
    print(f"[global settings] Conversation Style: {settings.conversation_style}")
    print(f"[global settings] Assistant Role: {settings.assistant_role}")
    print("=" * 50)
