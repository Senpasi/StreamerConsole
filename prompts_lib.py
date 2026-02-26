import jinja2
import os
import json
import yaml
import sys

if getattr(sys, 'frozen', False):  # PyInstaller EXE
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

PROMPTS_DIR = os.path.join(BASE_DIR, 'prompts')


class PromptsLib:
    def __init__(self):
        pass

    def has_prompt(self, prompt_name):
        if not prompt_name:
            return False
        return os.path.exists(os.path.join(PROMPTS_DIR, prompt_name))

    def get_prompt(self, prompt_name):
        if not prompt_name:
            return ""
        path = os.path.join(PROMPTS_DIR, prompt_name)
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return jinja2.Template(f.read())
        else:
            return ""

    def get_profile(self, profile_name, default=None):
        if not profile_name:
            return default
        path = os.path.join(PROMPTS_DIR, profile_name)
        if not os.path.exists(path):
            return default

        if profile_name.endswith((".yaml", ".yml")):
            with open(path, "r", encoding="utf-8") as f:
                return yaml.safe_load(f)
        elif profile_name.endswith(".json"):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        else:
            with open(path, "r", encoding="utf-8") as f:
                return yaml.safe_load(f)

