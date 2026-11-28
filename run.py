import queue
import re
import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time
from datetime import datetime
import os
import sys
import json
import gettext
from config import load_config_with_recovery, load_all_profiles, BASE_DIR, CONFIG_DIR, CONTEXT_DIR, backup_config, save_config
import logging
from logs_handler import QueueHandler
from formats import get_formatter, get_parser
from protocols import get_sender, get_receiver
from donate_sources import get_donate_sources
from context_sources import get_context_sources
from event_preprocessors import get_preprocessors
from triggers import get_trigger
from context import Context
from context_ui import ContextSourcesUI
from prompts_lib import PromptsLib
from upstream import Upstream
from tooltip import Tooltip
from parameters_dialog import ParametersDialog
from event_editor import EventEditorDialog
from ttkbootstrap_icons_bs import BootstrapIcon
from upstream_templates import load_template
from pools import get_pool_class
from context_view import ContextView
import openai
# from mission_messages import message_generator


class EventApp(tk.Tk):
    def __init__(self):
        super().__init__()

        self.messagebox = messagebox
        self.log_queue = queue.Queue()
        self.queue_handler = QueueHandler(self.log_queue)
        self.queue_handler.setFormatter(logging.Formatter('%(levelname)s: %(name)s: %(message)s'))
        logging.getLogger().addHandler(self.queue_handler)
        logging.getLogger().setLevel(logging.INFO)

        # Загрузим конфигурационные данные
        self.config_data = load_config_with_recovery(os.path.join(CONFIG_DIR, "config.json"))
        if self.config_data is None:
            self.config_data = {
                "selected_profile": "default",
                "llm_api_base": "http://localhost:8080/v1",
                "llm_api_key": "",
                "language": "ru"
            }
        self.log_levels = self.config_data.get('log_levels',["debug", "info", "warning", "error"])
        self._set_language(self.config_data.get("language", "ru"))

        # Выбираем первый профиль по умолчанию
        self.profiles = load_all_profiles()
        self.current_profile_key = self.config_data.get("selected_profile", "default")
        if self.current_profile_key not in self.profiles:
            self.current_profile_key = next(iter(self.profiles))
        self.current_profile = self.profiles.get(self.current_profile_key, {})

        # Параметры DonatePay
        self.donation_sources = []
        self.load_donation_sources()
        self.donation_sources_start()

        # Параметры окна
        self.title(self.config_data.get("title", _("Управление событиями")))
        self.geometry(self.config_data.get("geometry", "800x600"))
        self.grid_columnconfigure(0, weight=1)          # Основной столбец растягивается
        self.grid_rowconfigure(5, weight=1)             # log_frame растягивается по вертикали

        # Выбор профиля
        profile_frame = tk.Frame(self)
        profile_frame.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="ew")
        ttk.Label(profile_frame, text="Профиль:").pack(side=tk.LEFT, padx=(0, 10))
        self.profile_var = tk.StringVar(value=self.current_profile['name'])
        self.profile_combo = ttk.Combobox(
            profile_frame,
            textvariable=self.profile_var,
            values=[p['name'] for p in self.profiles.values()],
            state='readonly',
            width=25
        )
        self.profile_combo.pack(side=tk.LEFT, padx=(0, 10))
        self.profile_combo.bind("<<ComboboxSelected>>", self.on_profile_change)

        # Кнопки управления профилями
        reload_btn = ttk.Button(profile_frame, text=_("Перезагрузить"), command=self.reload_profiles)
        reload_btn.pack(side=tk.LEFT, padx=(10, 10))
        save_btn = ttk.Button(profile_frame, text=_("Сохранить профиль"), command=self.save_current_profile)
        save_btn.pack(side=tk.LEFT)
        open_folder_btn = ttk.Button(profile_frame, text="🗁", command=self.open_profiles_folder)
        open_folder_btn.pack(side=tk.LEFT, padx=(10, 0))

        # Фрейм для динамических полей источников контекста
        self.context_ui = None

        # Форма для вывода опросов
        self._poll_window = None

        # Форма для просмотра содержимого контекста
        self._context_view = None

        # Настройка TreeView для вывода событий
        columns = ('autostart', 'id', 'name', 'price')
        self.tree = ttk.Treeview(self, columns=columns, show='headings')
        self.tree.heading('autostart', text=_("Автозапуск"))
        self.tree.heading('id', text=_("ID"))
        self.tree.heading('name', text=_("Название"))
        self.tree.heading('price', text=_("Цена"))
        self.tree.column('autostart', width=80, anchor="center", stretch=False)
        self.tree.column('id', width=50, anchor="center")
        self.tree.column('name', anchor="w", stretch=True)
        self.tree.column('price', width=100, anchor="center")
        tree_scroll = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=tree_scroll.set)
        self.tree.grid(row=3, column=0, padx=20, pady=(20, 0), sticky="nsew")
        tree_scroll.grid(row=3, column=1, padx=(0, 20), pady=(20, 0), sticky="ns")
        self.grid_rowconfigure(3, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=0)
        self.tree.tag_configure('modified', font=('Helvetica', 9, 'italic'), foreground='gray')
        # tree_scroll = ttk.Scrollbar(self.tree, orient=tk.VERTICAL, command=self.tree.yview)
        # tree_scroll.grid(row=3, column=0, sticky="ns")

        # Хранилище состояний чекбоксов: {item_id: True/False}
        self.autostart_states = {}

        # Всплывающие подсказки
        self.tooltip = Tooltip(self.tree)
        self._current_item = None
        self.tree.bind('<Motion>', self.on_tree_motion)
        self.tree.bind('<Leave>', self.on_tree_leave)

        # Привязка клика к области чекбокса (первый столбец)
        self.tree.bind('<ButtonRelease-1>', self.toggle_autostart)

        # Сделаем ячейки столбца с ценами редактируемыми
        self.tree.bind('<Double-Button-1>', lambda event: self.edit_cell(event))

        # Доступность кнопки запуска
        self.tree.bind("<<TreeviewSelect>>", self.update_button_states)

        # Кнопки
        btn_frame = tk.Frame(self)
        btn_frame.grid(row=4, column=0, pady=10)

        icon_play = BootstrapIcon("play-fill", size=18, color="#009e00", style="fill")
        self.launch_event_btn = ttk.Button(btn_frame, image=icon_play.image, text=_("Запустить событие"), compound="left", command=self.launch_event)
        self.launch_event_btn.grid(row=0, column=0, padx=5)
        icon_pen = BootstrapIcon("pencil", size=18, color="#0d6efd", style="outline")
        self.edit_event_btn = ttk.Button(btn_frame, image=icon_pen.image, text=_("Изменить"), compound="left", command=self.edit_event)
        self.edit_event_btn.grid(row=0, column=1, padx=5)
        self.edit_event_btn.config(state='disabled')
        icon_add = BootstrapIcon("database-add", size=18, color="#0d6efd", style="outline")
        self.add_event_btn = ttk.Button(btn_frame, image=icon_add.image, text=_("Добавить"), compound="left", command=self.add_event)
        self.add_event_btn.grid(row=0, column=2, padx=5)
        icon_trash = BootstrapIcon("trash", size=18, color="#dc3545", style="outline")
        self.delete_event_btn = ttk.Button(btn_frame, image=icon_trash.image, text=_("Удалить"), compound="left", command=self.delete_event)
        self.delete_event_btn.grid(row=0, column=3, padx=5)
        self.delete_event_btn.config(state='disabled')

        if self.config_data.get('enable_pools', False):
            icon_poll = BootstrapIcon("list-task", size=18, color="#fd7e14", style="outline")
            self.poll_btn = ttk.Button(btn_frame, image=icon_poll.image, text=_("Опрос"), compound="left", command=self.show_poll_window)
            self.poll_btn.grid(row=0, column=4, padx=5)
        else:
            self.poll_btn = None

        icon_context = BootstrapIcon("card-list", size=18, color="#6f42c1", style="outline")
        self.context_btn = ttk.Button(btn_frame, image=icon_context.image, text=_("Контекст"), compound="left", command=self.show_context_window)
        self.context_btn.grid(row=0, column=5, padx=5)

        # Добавляем лог-окно под кнопками
        log_frame = tk.Frame(self)
        log_frame.grid(row=5, column=0, columnspan=2, padx=20, pady=10, sticky="nsew")
        log_frame.grid_rowconfigure(0, weight=1)
        log_frame.grid_columnconfigure(0, weight=1)

        self.log_text = tk.Text(log_frame, state='disabled', height=10, bg="black", fg="white", font=("Consolas", 10), exportselection=True)
        self.log_text.grid(row=0, column=0, sticky="nsew")
        self.log_text.bind("<Key>", lambda e: "break")
        self.log_text.bind("<Button-3>", self.show_log_menu)
        self.log_text.bind("<Control-c>", lambda e: self.copy_selection())
        self.log_text.bind("<Control-a>", lambda e: self.select_all())
        self.log_text.bind("<Control-s>", lambda e: self.save_log_as())

        self.copy_menu = tk.Menu(self, tearoff=0)
        self.copy_menu.add_command(label=_("Копировать"), command=self.copy_selection)
        self.copy_menu.add_command(label=_("Выделить всё"), command=self.select_all)
        self.copy_menu.add_command(label=_("Очистить"), command=self.clear_log)
        self.copy_menu.add_separator()
        self.copy_menu.add_command(label=_("Сохранить как..."), command=self.save_log_as)

        log_scroll = ttk.Scrollbar(log_frame, orient=tk.VERTICAL, command=self.log_text.yview)
        log_scroll.grid(row=0, column=1, sticky="ns")

        self.log_text.configure(yscrollcommand=log_scroll.set)

        self.log(_("Приложение запущено."))
        self.log_app_version()

        self.context = Context()
        self.context.load(self.current_profile_key)
        self.log(_("Контекст загружен для профиля: {}").format(self.current_profile_key))
        self.context_sources = []
        self.load_context_sources()

        self.poll = None

        self.upstream = Upstream(
            options = self.config_data.get("upstreamer", {}),
            logger = self.log
        )
        if not self.upstream.url:
            self.log(_("Не указан URL для отправки данных в Upstreamer."))

        self.prompts_lib = PromptsLib()
        self.openai_client = None

        self.load_events_from_profile()
        self.update_button_states()
        protocol = self.current_profile.get('protocol', 'pipe')
        self.sender = get_sender(protocol)(
            options = self.current_profile,
            logger = self.log
        )
        self.receiver = get_receiver(protocol)(
            options = self.current_profile,
            on_message=self.on_game_message,
            logger = self.log
        )
        self.receiver.start()
        # self.context_ui.start_all()
        self.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.after(100, self.check_log_queue)  # Запускаем вывод логов каждые 100 мс

    def log_app_version(self) -> str:
        """Читает версию из файла version"""
        import ctypes
        import sys

        version = "vUnknown"
        exe_path = getattr(sys, 'frozen', False) and sys.executable or __file__
        exe_path = os.path.abspath(exe_path)
        if os.path.splitext(exe_path)[1].lower() == '.exe':
            try:
                import win32api
                info = win32api.GetFileVersionInfo(exe_path, '\\')
                ms = info['FileVersionMS']
                ls = info['FileVersionLS']
                version = f"{ms >> 16}.{ms & 0xFFFF}.{ls >> 16}.{ls & 0xFFFF}"
            except Exception as e:
                self.log(e,'warning')
                pass
        self.log(f"StreamerConsole {version}")

    def _set_language(self, lang_code):
        """Переключает язык приложения"""
        try:
            locale_dir = os.path.join(BASE_DIR, 'locale')
            translator = gettext.translation('messages', localedir=locale_dir, languages=[lang_code], fallback=True)
            translator.install()
            self.log(f"Язык переключён на: {lang_code}")
        except FileNotFoundError:
            self.log(f"[WARNING] Файл перевода для языка '{lang_code}' не найден в {locale_dir}. Используется русский/исходный.")

    def reload_profiles(self):
        """Перезагружает все профили из папки config/"""
        old_key = self.current_profile_key
        profiles = load_all_profiles()
        if profiles:
            self.profiles = profiles
            # Сохраняем текущий выбор, если профиль остался
            if old_key in self.profiles:
                self.current_profile_key = old_key
            else:
                self.current_profile_key = next(iter(self.profiles))
            self.current_profile = self.profiles[self.current_profile_key]
            self.profile_combo['values'] = [p['name'] for p in self.profiles.values()]
            self.profile_var.set(self.current_profile['name'])
            self.load_events_from_profile()
            self.log(_("Профили перезагружены."))
        else:
            self.log(_("[ERROR] Не удалось перезагрузить профили."))

    def open_profiles_folder(self):
        """Открывает папку с профилями в проводнике"""
        try:
            os.startfile(CONFIG_DIR)
        except Exception as e:
            self.log(_("[ERROR] Не удалось открыть папку профилей: {}").format(e))
            self.messagebox.showerror(_("Ошибка"), _("Не удалось открыть папку: {}").format(e))

    def on_profile_change(self, event=None):
        self.context.save(self.current_profile_key)
        selected_display_name = self.profile_var.get()
        for key, profile in self.profiles.items():
            if profile.get('name') == selected_display_name:
                self.current_profile_key = key
                self.current_profile = profile
                self.log(_("Выбран профиль: {}").format(profile.get('name')))
                self.load_events_from_profile()
                break
        self.context.load(self.current_profile_key)
        self.log(_("Контекст загружен для профиля: {}").format(self.current_profile_key))
        protocol = self.current_profile.get('protocol', 'pipe')
        self.sender = get_sender(protocol)(
            options = self.current_profile,
            logger = self.log
        )
        self.receiver.stop()
        self.receiver = get_receiver(protocol)(
            options = self.current_profile,
            logger = self.log,
            on_message=self.on_game_message
        )
        self.receiver.start()
        # Сохраняем выбранный профиль в конфиг
        self.config_data['selected_profile'] = self.current_profile_key
        config_path = os.path.join(CONFIG_DIR, "config.json")
        try:
            save_config(config_path, self.config_data)
            backup_config(config_path)
        except Exception as e:
            self.log(_("[ERROR] Не удалось сохранить конфиг: {}").format(e))

    def load_events_from_profile(self):
        """Перезагружает таблицу событий из текущего профиля"""
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.autostart_states.clear()
        autostart_values = self.current_profile.get('autostart_values', [])

        for event in self.current_profile.get('events', []):
            if not event.get("id"):
                continue
            values = ("", event["id"], event.get("name", event["id"]), event.get("price", 0))
            item_id = self.tree.insert('', tk.END, values=values, tags=('modified',) if event.get('modified') else ())
            self.autostart_states[item_id] = event["id"] in autostart_values

        self.update_tree_display()
        count = len(self.current_profile.get('events', []))
        profile_name = self.current_profile.get('name')
        self.log(_("Загружено {} событий из профиля '{}'").format(count, profile_name))

    def toggle_autostart(self, event):
        """Переключает состояние чекбокса при клике в столбце 'Автозапуск'"""
        region = self.tree.identify_region(event.x, event.y)
        column = self.tree.identify_column(event.x)

        if region == "cell" and column == "#1":
            item = self.tree.identify_row(event.y)
            if item:
                new_state = not self.autostart_states[item]
                self.autostart_states[item] = new_state
                # Перерисовываем строку, чтобы обновить отображение
                values = self.tree.item(item)['values']
                values = (self._draw_checkbox(new_state),) + tuple(values[1:])
                self.tree.item(item, values=values)

    def _draw_checkbox(self, state):
        """Возвращает символ чекбокса в зависимости от состояния"""
        return "✅" if state else "⬜"

    # Обновляем отображение значений в TreeView с учётом чекбокса
    def update_tree_display(self):
        """Обновляет отображение всех строк с учётом автозапуска"""
        for item_id in self.autostart_states:
            values = self.tree.item(item_id)['values']
            if values:
                state = self.autostart_states[item_id]
                # self.tree.item(item_id, values=(self._draw_checkbox(state),) + tuple(values))
                self.tree.item(item_id, values=(self._draw_checkbox(state),) + tuple(values[1:]))

    def check_log_queue(self, event=None):
        """Вызывается в главном потоке — обрабатывает сообщения из очереди"""
        try:
            while True:  # Пока есть сообщения
                message = self.log_queue.get_nowait()
                self._safe_log(message)
                self.log_queue.task_done()
        except queue.Empty:
            pass
        finally:
            self.after(100, self.check_log_queue)

    def _safe_log(self, message):
        """Добавляет сообщение в текстовое поле лога"""
        self.log_text.config(state='normal')
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)  # Автопрокрутка вниз
        # self.log_text.config(state='disabled')

    def show_log_menu(self, event):
        # if self.log_text.tag_ranges("sel"):
        self.copy_menu.tk_popup(event.x_root, event.y_root)

    def copy_selection(self):
        try:
            selected_text = self.log_text.get("sel.first", "sel.last")
            self.clipboard_clear()
            self.clipboard_append(selected_text)
        except tk.TclError:
            pass

    def select_all(self, event=None):
        """Выделить весь текст в log_text"""
        self.log_text.tag_add("sel", "1.0", "end")
        return "break"

    def save_log_as(self, event=None):
        """Сохранить содержимое лога в файл"""
        from tkinter import filedialog
        content = self.log_text.get("1.0", "end-1c")  # end-1c чтобы убрать последний \n
        if not content:
            return

        file_path = filedialog.asksaveasfilename(
            title=_("Сохранить лог как..."),
            defaultextension=".log",
            filetypes=[
                ("Log files", "*.log"),
                ("Text files", "*.txt"),
                ("All files", "*.*")
            ]
        )
        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(content)
            except Exception as e:
                pass

    def clear_log(self):
        with self.log_queue.mutex:
            self.log_queue.queue.clear()
            self.log_text.delete("1.0", tk.END)

    def log(self, message, level="info"):
        """Потокобезопасный лог — помещает сообщение в очередь"""
        if level not in self.log_levels:
            return
        self.log_queue.put(str(message))

    def edit_cell(self, event):
        """Обрабатывает двойной клик для редактирования цены"""
        item = self.tree.identify_row(event.y)
        col = int(self.tree.identify_column(event.x)[1:])
        if col != 4 or not item:
            return

        # Редактируемый элемент - цена события
        x, y, width, height = self.tree.bbox(item, "#4")

        # Получаем координаты TreeView относительно всего окна
        tree_x = self.tree.winfo_x()
        tree_y = self.tree.winfo_y()

        # Вычисляем глобальные координаты ячейки
        cell_x = tree_x + x
        cell_y = tree_y + y

        entry_edit = tk.Entry(self, width=10)

        # Позиционируем поле ввода точно поверх ячейки с ценой
        entry_edit.place(x=cell_x, y=cell_y, width=width, height=height)

        old_value = self.tree.set(item, "#4")
        entry_edit.insert(0, old_value)

        def save_edit():
            new_value = entry_edit.get()
            if new_value and new_value != old_value:
                for ev in self.current_profile['events']:
                    if ev.get('id') == self.tree.item(item)['values'][1]:
                        ev['price'] = new_value
                        ev['modified'] = True
                        break
                self.tree.item(item, tags=('modified',))
            self.tree.set(item, "#4", new_value)
            entry_edit.destroy()

        entry_edit.focus_set()
        entry_edit.bind("<Return>", lambda _: save_edit())
        entry_edit.bind("<FocusOut>", lambda _: save_edit())

    def _to_float_price(self, value):
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    def _find_events_with_same_price(self, price, exclude_event_id=None):
        target = self._to_float_price(price if price is not None else 0)
        if target is None:
            return []

        matches = []
        for event in self.current_profile.get('events', []):
            if exclude_event_id is not None and event.get('id') == exclude_event_id:
                continue

            event_price = self._to_float_price(event.get('price', 0))
            if event_price is not None and abs(event_price - target) < 1e-2:
                matches.append(event)

        return matches

    def _log_same_price_warning(self, price, exclude_event_id=None):
        matches = self._find_events_with_same_price(price, exclude_event_id=exclude_event_id)
        if not matches:
            return

        target_display = price if price is not None else 0
        listed_events = '\n'.join(
            "- {} ({})".format(
                event.get('name', event.get('id', '?')),
                event.get('id', '?')
            )
            for event in matches
        )

        self.log(
            _("⚠️ Найдены события с такой же ценой ({}):\n{}").format(
                target_display,
                listed_events
            ),
            "warning"
        )

    def _duplicate_event_id_error(self, candidate_id, exclude_event_id=None):
        if candidate_id is None:
            return _("Не указан ID события.")

        candidate = str(candidate_id).strip()
        if not candidate:
            return _("ID события не может быть пустым.")

        for event in self.current_profile.get('events', []):
            event_id = event.get('id')
            if event_id is None:
                continue

            if exclude_event_id is not None and str(event_id) == str(exclude_event_id):
                continue

            if str(event_id) == candidate:
                event_name = event.get('name') or candidate
                return _("Событие с ID \"{}\" уже существует (название: {}).").format(candidate, event_name)

        return None

    def _replace_event_id_in_autostart(self, from_id, to_id):
        if str(from_id) == str(to_id):
            return

        autostart = self.current_profile.get('autostart_values')
        if not isinstance(autostart, list):
            autostart = []

        self.current_profile['autostart_values'] = [
            to_id if str(value) == str(from_id) else value
            for value in autostart
        ]

    def edit_event(self):
        selected_item = self.tree.selection()
        if not selected_item:
            return

        event_id = self.tree.item(selected_item[0])['values'][1]
        event_data = self.get_event_row(event_id, {})
        if not event_data:
            self.log(_("[ERROR] Не найдены данные события с ID: {}").format(event_id))
            return

        def on_save(edited_id, new_data):
            candidate_id = str(new_data.get('id', '')).strip()
            if isinstance(candidate_id, str):
                candidate_id = candidate_id.strip()
                new_data['id'] = candidate_id

            error = self._duplicate_event_id_error(candidate_id, exclude_event_id=edited_id)
            if error:
                self.log(error)
                return error

            self._log_same_price_warning(new_data.get('price'), exclude_event_id=edited_id)

            replaced = False
            for i, ev in enumerate(self.current_profile['events']):
                if str(ev.get('id')) == str(edited_id):
                    self.current_profile['events'][i] = new_data
                    replaced = True
                    break

            if not replaced:
                error = _("Событие с ID {} не найдено в текущем профиле.").format(edited_id)
                self.log(error)
                return error

            self._replace_event_id_in_autostart(edited_id, candidate_id)

            self.log(_("✅ Событие {} обновлено.").format(new_data.get('id')))
            self.load_events_from_profile()
            return None

        EventEditorDialog(self, event_id, event_data, on_save, self.config_data.get('edit_dialog_format', 'json'))

    def add_event(self):
        """Открывает диалог для создания нового события"""
        new_event_template = {
            "id": f"new_event_{int(time.time())}",  # Уникальный ID на основе времени
            "name": _("Новое событие"),
            "price": 0
        }

        def on_save(event_id, new_data):
            candidate_id = str(new_data.get('id', '')).strip()
            if not candidate_id:
                error = _("ID события не может быть пустым.")
                self.log(error)
                return error

            new_data['id'] = candidate_id

            error = self._duplicate_event_id_error(candidate_id)
            if error:
                self.log(error)
                return error

            self._log_same_price_warning(new_data.get('price'), exclude_event_id=event_id)
            self.current_profile['events'].append(new_data)
            self.log(_("✅ Событие {} добавлено.").format(new_data.get('id')))
            self.load_events_from_profile()  # Обновим отображение
            return None

        EventEditorDialog(
            parent=self,
            event_id=new_event_template["id"],
            event_data=new_event_template,
            on_save=on_save,
            text_format=self.config_data.get('edit_dialog_format', 'json')
        )

    def delete_event(self):
        """Удаляет выбранное событие из профиля"""
        selected_item = self.tree.selection()
        if not selected_item:
            return

        item_values = self.tree.item(selected_item[0])['values']
        if not item_values or len(item_values) < 2:
            self.log(_("[ERROR] Не удалось получить ID удаляемого события."))
            return

        event_id = item_values[1]
        event_name = item_values[2]

        if not messagebox.askyesno(_("Подтверждение"), _("Вы действительно хотите удалить событие:\n\"{}\" (ID: {})?").format(event_name, event_id)):
            return

        # Удаляем из дерева
        self.tree.delete(selected_item[0])
        self.autostart_states.pop(selected_item[0], None)

        # Удаляем из данных профиля
        self.current_profile['events'] = [
            ev for ev in self.current_profile.get('events', [])
            if ev.get('id') != event_id
        ]
        autostart = self.current_profile.get('autostart_values', [])
        if event_id in autostart:
            autostart.remove(event_id)
            self.current_profile['autostart_values'] = autostart

        self.log(_("🗑️ Событие удалено: {} (ID: {})").format(event_name, event_id))
        self.update_button_states()

    def show_poll_window(self):
        """Показывает окно опроса"""
        if not self.poll:
            self.log(_("[Опрос] Нет активного опроса"))
            return

        # Если окно уже открыто — фокус на него
        if hasattr(self, '_poll_window') and self._poll_window:
            self._poll_window.lift()
            return

        self._poll_window = self.poll.getForm(self, self._on_poll_window_close, self._on_poll_finish)
        self.poll.update_poll_display()

    def show_context_window(self):
        """Открывает окно для просмотра содержимого контекста"""
        # Если окно уже открыто — просто фокусируем
        if self._context_view:
            self._context_view.lift()
            return
        self._context_view = ContextView(self, self.log)

    def _on_poll_window_close(self):
        """Обработка закрытия окна опроса"""
        if hasattr(self, '_poll_window') and self._poll_window:
            self._poll_window.destroy()
            self._poll_window = None

    def _on_poll_finish(self):
        """Обработка завершения опроса"""
        data = self.poll.get_finish_data()
        self._finalize_send('poll_finish', data)
        self.log(_("[Опрос] Опрос завершен, {}").format(data))
        self._run_triggers('on_poll_finish', poll_data=data)

    def update_button_states(self, event=None):
        if self.tree.selection():
            self.launch_event_btn.config(state='normal')
            self.edit_event_btn.config(state='normal')
            self.delete_event_btn.config(state='normal')
        else:
            self.launch_event_btn.config(state='disabled')
            self.edit_event_btn.config(state='disabled')
            self.delete_event_btn.config(state='disabled')
        if self.poll_btn:
            self.poll_btn.config(state='normal' if self.poll else 'disabled')

    def on_tree_motion(self, event):
        """Показывает подсказку при наведении на строку"""
        item = self.tree.identify_row(event.y)
        if item == self._current_item:
            return
        self.tooltip.hidetip()
        if not item:
            self._current_item = None
            return
        self._current_item = item
        values = self.tree.item(item, 'values')
        if not values or len(values) < 2:
            return
        event_id = values[1]
        for event_data in self.current_profile.get('events', []):
            if event_data.get('id') == event_id:
                if description := event_data.get('description', '').strip():
                    self.tooltip.showtip(description, event.x, event.y)
                break

    def on_tree_leave(self, event):
        """Скрывает подсказку при уходе мыши"""
        self.tooltip.hidetip()
        self._current_item = None

    def launch_event(self):
        selected_item = self.tree.selection()
        if not selected_item:
            return

        event_id = self.tree.item(selected_item[0])['values'][1]
        self.log(_('Отправляем запрос для события {}').format(event_id))
        # Запускаем отправку в фоновом потоке
        send_thread = threading.Thread(target=self.send_event, args=(event_id,))
        send_thread.daemon = True
        send_thread.start()

    def send_event(self, event_id, donation=None, data=None, dont_ask=False):
        try:
            event_data = self.current_profile.get('additional_data', {})
            if data:
                event_data.update(data)
            if donation:
                event_data['donation'] = donation

            self._run_triggers('on_event_launch', event_id=event_id, event_data=event_data, donation=donation)

            event_row = self.get_event_row(event_id, {})
            event_data.update(event_row)

            for before_format in event_data.pop('before_format', []):
                self.do_before_format(before_format, event_id, event_data)

            parameters = event_data.pop('parameters', None)

            if parameters and not dont_ask:
                def on_submit(values):
                    if values is None:
                        self.log(_("Вызов события {} отменён.").format(event_id))
                        return
                    event_data.update(values)
                    self._finalize_send(event_id, event_data)
                self.after(0, lambda: ParametersDialog(self, event_id=event_id, parameters=parameters,
                                                           on_submit=on_submit, data=event_data,
                                                           context=self.context.get_all()))
            else:
                self._finalize_send(event_id, event_data)

        except Exception as e:
            import traceback
            self.log(_("[ERROR] Ошибка подготовки события: {}\nTraceback: {}").format(e, traceback.format_exc()))

    def _finalize_send(self, event_id, event_data):
        """Финальный этап отправки: форматирование и отправка"""
        console_events = event_data.pop('console_events', [])
        for console_event in console_events:
            action = console_event.get('action')
            if action == 'new_poll':
                if self.poll:
                    self.poll.on_new_poll(console_event)
                    self.log(_("Обновлен опрос"))
                else:
                    if poll_class := get_pool_class(console_event.get('type')):
                        self.poll = poll_class(console_event, self.log)
                        self.log(_("Новый опрос запущен: {}").format(console_event.get('type')))
                    else:
                        self.log(_("[ERROR] Не удалось запустить опрос: {}").format(console_event.get('type')))
                self.update_button_states()
                self.show_poll_window()
                return
        try:
            formatter = get_formatter(self.current_profile.get('format', 'plain'))
            message = formatter(event_id, event_data, self.current_profile)
            self.send_message(message)
        except Exception as e:
            self.log(_("[ERROR] Ошибка форматирования сообщения: {}").format(e))

    def do_before_format(self, options, event_id, event_data):
        """Выполняет действия перед форматированием сообщения. Меняет event_data согласно options."""
        preprocessor_class = get_preprocessors(options.get('preprocessor'))
        if not preprocessor_class:
            self.log(_("[ERROR] Не удалось найти предобработчик: {}").format(options.get('preprocessor')))
            return
        preprocessor = preprocessor_class(options, self.log)
        preprocessor.process(event_data, event_id, self.context)

    def send_message(self, message):
        if not self.sender.send(message):
            self.messagebox.showerror(_("Ошибка"), _("Не удалось отправить сообщение. Подробности в логе."))

    def donation_sources_start(self):
        for source in self.donation_sources:
            try:
                source.start()
            except Exception as e:
                self.log(_("[ERROR] Ошибка запуска источника донатов: {}").format(e))

    def donation_sources_stop(self):
        for source in self.donation_sources:
            try:
                source.stop()
            except Exception as e:
                self.log(_("[ERROR] Ошибка остановки источника донатов: {}").format(e))

    def check_donations(self):
        if not self.donation_sources:
            self.log(_("Нет активных источников донатов. Режим ручного запуска."))
            return
        delay = self.config_data.get("donation_check_delay", 30)
        while True:
            for source in self.donation_sources:
                try:
                    donations = source.get_new_donations()
                    for donation in donations:
                        self.log(_("Получен донат: {}").format(donation))
                        amount = donation['sum']
                        matched = False
                        for item_id in self.autostart_states:
                            if not self.autostart_states[item_id]:
                                continue
                            values = self.tree.item(item_id)['values']
                            if len(values) < 4:
                                continue
                            event_id, name, price_str = values[1], values[2], values[3]
                            try:
                                price = float(price_str)
                            except ValueError:
                                continue
                            if abs(amount - price) < 1e-2:  # Сравнение с плавающей точкой
                                self.log(_("🎯 Автозапуск события: {} за {} руб.").format(name, amount))
                                send_thread = threading.Thread(target=self.send_event, args=(event_id,donation))
                                send_thread.daemon = True
                                send_thread.start()
                                matched = True
                                self._run_triggers('on_donation_match', donation=donation, event_id=event_id)
                                break
                        if matched:
                            break  # Один донат — одно событие
                        if matches:=re.findall(r"#(\w{8})", donation['message']):
                            for match in matches:
                                self.log(_("обнаружен код корзины: {}").format(match[1]))
                                # if self.process_basket_code(match[1]): todo: process_basket_code
                                #     matched = True
                                #     break
                                ...
                except Exception as e:
                    self.log(_("[ERROR] Ошибка обработки источника: {}").format(e))
                time.sleep(delay)

    def load_donation_sources(self):
        """Загружает все активные источники донатов из конфига"""
        sources_config = self.config_data.get("donation_sources", [])
        self.donation_sources = []
        for src in sources_config:
            if not src.get("enabled", False):
                continue
            src_type = src.get("type")
            if not src_type:
                continue
            cls = get_donate_sources(src_type)
            instance = cls(src, logger=self.log)
            self.donation_sources.append(instance)
            self.log(_("✅ Подключён источник донатов: {}").format(src_type))

    def save_current_profile(self):
        """Сохраняет текущий профиль в файл config/<ключ>.json и отправляет на сервер апстрима, если указан"""
        profile_key = self.current_profile_key
        if self.current_profile['profile_format'] == 'yaml':
            profile_format = 'yaml'
        else:
            profile_format = 'json'
        filename = f"{profile_key}.{profile_format}"
        filepath = os.path.join(CONFIG_DIR, filename)

        # Собираем данные
        updated_events = []
        autostart_ids = []
        for item_id in self.tree.get_children():
            values = self.tree.item(item_id)['values']
            if len(values) < 4:
                continue
            autostart_flag, event_id, name, price_str = values
            event_row = self.get_event_row(event_id, {}).copy()
            event_row.update({
                "id": event_id,
                "name": name,
                "price": float(price_str) if self.is_float(price_str) else 0
            })
            event_row.pop('modified', None)
            updated_events.append(event_row)
            if self.autostart_states.get(item_id, False):
                autostart_ids.append(event_id)

        # Обновляем профиль
        self.current_profile['events'] = updated_events
        self.current_profile['autostart_values'] = autostart_ids

        # Сохраняем
        try:
            backup_config(filepath)
            save_config(filepath, self.current_profile, profile_format)
            self.log(_("✅ Профиль '{}' сохранён в {}").format(self.current_profile['name'], filename))
            self.load_events_from_profile()
            if self.upstream.send_profile and self.upstream.send({
                "profile_key": profile_key,
                "profile": self.current_profile,
            }):
                self.log(_("✅ Профиль '{}' отправлен на сервер апстрима").format(self.current_profile['name']))
        except Exception as e:
            self.log(_("[ERROR] Не удалось сохранить профиль: {}").format(e))
            messagebox.showerror("Ошибка", _("Не удалось сохранить: {}").format(e))

        self._run_triggers('on_profile_save', profile_key=self.current_profile_key)

    def get_event_row(self, event_id, default=None):
        for event in self.current_profile.get('events', []):
            if event.get('id') == event_id:
                return event
        return default

    def is_float(self, s):
        """Проверяет, можно ли преобразовать строку в float"""
        try:
            float(s)
            return True
        except ValueError:
            return False

    def on_game_message(self, message):
        """Обрабатывает входящее сообщение от игры"""
        if not message:
            self.log(_("[ИГРА] Получено пустое сообщение"))
            return
        parser_format = self.current_profile.get('format_receive', 'plain')
        try:
            data = get_parser(parser_format)(message)
            if not data:
                self.log(_("[ИГРА] Сообщение игры не соответствует формату: {}").format(message))
                return
            action = data.get('action')
            if 'action' in data:
                self._run_triggers('on_game_action', action=data['action'], raw=message, parsed=data)
            if action == 'generate_reinforcement_message':
                self.log(_("[ИГРА] Запрос на генерацию сообщения для доната"))
                # mission_name = data.get('mission_name')
                # description = f"{data.get('brief','')}"
                # if units := data.get('units'):
                #     description += f"\n\nЮниты: {units}"
                # if mission_name:
                # message = llm_message_generator.generate_event_message(
                #     mission_name,
                #     description
                # )
            elif action == 'upstream':
                self.send_upstream(data)
            elif action == 'context-stream':
                source = data.get('source','game-stream')
                self.context.add(source, data.get('text'))
                self._run_triggers('on_context_update', source=source, text=data.get('text'))
            elif action == 'context':
                source = data.pop('source','game')
                self.context.set(source, data)
                self._run_triggers('on_context_update', source=source, data=data)
            elif action == 'poll':
                if self.poll:
                    self.poll.on_game_message(data)
                else:
                    self.log(_("[ИГРА] Получено сообщение опроса, но опрос не запущен"))
            elif action == 'new_poll':
                if self.poll:
                    self.poll.on_new_poll(data)
                    self.log(_("[ИГРА] Новый опрос запущен"))
                else:
                    self.poll = get_pool_class(data.get('type'))(data, self.log)
                    self.log(_("[ИГРА] Новый опрос запущен: {}").format(data.get('type')))
                self.update_button_states()
                self.show_poll_window()
            else:
                self.log(_("[ИГРА] {}").format(message))
        except ValueError as e:
            self.log(_("[ИГРА] Некорректный формат: {}\n{}").format(e, message))
        except Exception as e:
            self.log(_("[ИГРА] Ошибка обработки сообщения игры: {}\n{}").format(e, message))

    def send_upstream(self, data):
        template = load_template(template_name=self.current_profile.get('upstream_template', 'default.j2'),
                                 profile=self.current_profile_key,
                                 logger=self.log)
        if template:
            self.upstream.send({
                'title': self.current_profile.get('upstream_title', ''),
                'description': template.render(**data)
            })

    def on_context_message(self, source, text):
        """Обрабатывает данные из источников контекста"""
        self.context.add(source.getId(), text)
        self.log(_("[Контекст] {}: {}").format(source.getId(), text), 'debug')
        self._run_triggers('on_context_update', source=source, text=text)

    def load_context_sources(self):
        for src in self.config_data.get("context_sources", []):
            if src.get("enabled", False):
                src_type = src.get("type")
                if not src_type:
                    self.log(_("❌ Не указан тип источника контекста: {}").format(src))
                    continue
                cls = get_context_sources(src_type)
                if not cls:
                    self.log(_("❌ Не удалось загрузить источник контекста: {}").format(src_type))
                    continue
                instance = cls(src, logger=self.log)
                if instance.init():
                    self.context_sources.append(instance)
                else:
                    self.log(_("❌ Инициализация провалена: {}").format(src_type))

        self.context_ui = ContextSourcesUI(
            parent=self,
            sources=self.context_sources,
            on_start=self._start_context_source,
            on_stop=self._stop_context_source,
            on_log=self.log
        )

    def _start_context_source(self, source, config):
        try:
            source.set_config(config)
            if not source.is_ready():
                if not source.init():
                    self.log(_("❌ Инициализация {} не удалась.").format(source.getId()))
                    return
            if not getattr(source, 'running', False):
                source.start(callback=self.on_context_message)
                self.log(_("✅ Запущен источник: {}").format(source.getId()))
        except Exception as e:
            self.log(_("[ERROR] Не удалось запустить {}: {}").format(source.getId(), e))

    def _stop_context_source(self, source):
        try:
            source.stop()
            self.log(_("🛑 Остановлен источник: {}").format(source.getId()))
        except Exception as e:
            self.log(_("[ERROR] Ошибка при остановке {}: {}").format(source.getId(), e))

    def _run_triggers(self, trigger_type, **kwargs):
        """Запускает триггеры заданного типа из текущего профиля"""
        triggers = self.current_profile.get('triggers', [])
        for trigger in triggers:
            try:
                trigger_types = trigger.get('type', [])
                if isinstance(trigger_types, str):
                    trigger_types = [trigger_types]
                if trigger_type not in trigger_types:
                    continue
                if not trigger.get('enabled', True):
                    continue
                trigger_obj = get_trigger(trigger['class'])(self, trigger, self.log)

                if 'condition' in trigger:
                    if not trigger_obj.check_condition(kwargs):
                        continue

                action = trigger.get('action')
                trigger_obj.execute_action(action, kwargs)
            except Exception as e:
                import traceback
                self.log(_("[ERROR] Ошибка при выполнении триггера {}: {e}\nTraceback: {}").format(trigger.get('name', ''), traceback.format_exc()))

    def get_openai_client(self, connection_name=None):
        if connection_name is None:
            connection_name = 'openai'
        if self.openai_client:
            return self.openai_client
        if openai_config := self.config_data.get(connection_name):
            self.openai_client = openai.OpenAI(**openai_config)
            return self.openai_client
        return None

    def on_closing(self):
        """Вызывается при закрытии окна"""
        for source in self.context_sources:
            try:
                source.stop()
            except Exception as e:
                self.log(_("[ERROR] Ошибка при остановке источника контекста: {}").format(e))
        self.donation_sources_stop()
        self.receiver.stop()
        self.context.save(self.current_profile_key)
        self.log(_("Приложение закрывается..."))
        time.sleep(0.5)
        self.destroy()


if __name__ == "__main__":
    app = EventApp()

    theme = app.config_data.get("theme", "Sun Valley Dark")
    if theme == "Sun Valley Dark":
        import sv_ttk
        sv_ttk.set_theme("dark")
    elif theme == "Sun Valley Light":
        import sv_ttk
        sv_ttk.set_theme("light")
    else:
        ttk.Style().theme_use(theme)

    # Запустим фоновую проверку донатов
    thread = threading.Thread(target=app.check_donations)
    thread.daemon = True
    thread.start()

    app.mainloop()