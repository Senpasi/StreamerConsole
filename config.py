import os
from tkinter import messagebox
import os
import shutil
import json
import yaml
import sys


if getattr(sys, 'frozen', False):  # PyInstaller EXE
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

CONFIG_DIR = os.path.join(BASE_DIR, 'config')
os.makedirs(CONFIG_DIR, exist_ok=True)

CONTEXT_DIR = os.path.join(CONFIG_DIR, "contexts")
os.makedirs(CONTEXT_DIR, exist_ok=True)

def load_config_with_recovery(config_file):
    """Загружает config, при ошибке предлагает восстановить из бэкапа"""
    # Попробуем загрузить основной
    if os.path.exists(config_file):
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
            return config
        except json.JSONDecodeError as e:
            messagebox.showerror("Ошибка конфига", f"Файл {config_file} повреждён:\n{e}")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось прочитать конфиг:\n{e}")

    # Если основной файл не прочитался
    backup_file = f"{config_file}.backup"
    if os.path.exists(backup_file):
        try:
            with open(backup_file, 'r', encoding='utf-8') as f:
                result = json.load(f)
            if messagebox.askyesno("Восстановление", f"Найдена резервная копия.\nВосстановить из {backup_file}?"):
                shutil.copy2(backup_file, config_file)
                messagebox.showinfo("Успех", "Конфиг восстановлен из резервной копии.")
                return result
            else:
                messagebox.showwarning("Внимание", "Запуск без конфига. Будут использованы настройки по умолчанию.")
                return {}
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось восстановить бэкап:\n{e}")
            return None
    else:
        messagebox.showerror("Критическая ошибка", f"Нет ни {config_file}, ни {backup_file}. Рабочая директория {os.getcwd()}. CONFIG_DIR={CONFIG_DIR}")

    return None

def load_profile(filename):
    """Загружает один профиль из файла"""
    data = load_config_with_recovery(os.path.join(CONFIG_DIR, filename))
    data['profile_format'] = 'yaml' if filename.lower().endswith('.yaml') else 'json'
    if data is None:
        return None
    if 'name' not in data:
        data['name'] = filename.rsplit('.', 1)[0].title()
    if 'events' not in data:
        data['events'] = []
    data.setdefault('buffer_size', 65536)
    data.setdefault('max_retries', 5)
    data.setdefault('format', 'plain')
    data.setdefault('autostart_values', [])
    return data

def load_all_profiles():
    """Загружает все профили из папки config/"""
    profiles = {}
    if not os.path.exists(CONFIG_DIR):
        messagebox.showwarning("Внимание", f"Папка {CONFIG_DIR} не найдена. Создаю пустую.")
        os.makedirs(CONFIG_DIR, exist_ok=True)
        return profiles

    found = False
    for fname in sorted(os.listdir(CONFIG_DIR)):
        if not fname.lower().endswith('.json') and not fname.lower().endswith('.yaml'):
            continue
        if fname in ['config.yaml', 'config.json']:  # Пропускаем общий config, если он есть
            continue
        found = True
        profile_key = fname.rsplit('.', 1)[0]  # имя без .json
        profile_data = load_profile(fname)
        if profile_data:
            profile_data['profile_format'] = 'yaml' if fname.lower().endswith('.yaml') else 'json'
            profiles[profile_key] = profile_data

    if not found:
        # Создадим дефолтный профиль в папке
        default_profile = {
            "name": "По умолчанию",
            "events": [
                {"id": "test_event", "name": "Тестовое событие", "price": 10.0}
            ],
            "autostart_values": [],
            "buffer_size": 65536,
            "max_retries": 5,
            "format": "plain"
        }
        try:
            with open(os.path.join(CONFIG_DIR, 'default.json'), 'w', encoding='utf-8') as f:
                json.dump(default_profile, f, indent=4, ensure_ascii=False)
            profiles = {'default': default_profile}
            messagebox.showinfo("Создан профиль", "Создан пример профиля: config/default.json")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось создать профиль по умолчанию:\n{e}")

    return profiles

def backup_config(config_file):
    """Создаёт резервную копию config.json"""
    backup_file = f"{config_file}.backup"
    original_file = f"{config_file}.original"
    if os.path.exists(config_file):
        if not os.path.exists(original_file):
            try:
                shutil.copy2(config_file, original_file)
            except Exception as e:
                print(f"[ERROR] Не удалось создать бэкап: {e}")
        try:
            shutil.copy2(config_file, backup_file)
            return True
        except Exception as e:
            print(f"[ERROR] Не удалось создать бэкап: {e}")
            return False
    return False

def save_config(filepath, data, file_format='json'):
    """Сохраняет config"""
    with open(filepath, 'w', encoding='utf-8') as f:
        if file_format == 'yaml':
            yaml.dump(data, f, allow_unicode=True, default_flow_style=False)
        else:
            json.dump(data, f, indent=4, ensure_ascii=False)