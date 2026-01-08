import openai
import json
from typing import Dict, Any
import os

class MissionMessageGenerator:
    def __init__(self, api_base: str = "http://localhost:8080/v1", api_key: str = "", logger=None):
        """
        Инициализация генератора сообщений

        Args:
            api_base: Базовый URL для llama.cpp сервера
            api_key: API ключ (может быть любой строкой для llama.cpp)
        """
        self.client = openai.OpenAI(
            base_url=api_base,
            api_key=api_key
        )
        self.log = logger if logger else print

    def generate_message(self, prompt_file: str, data: dict, options: dict, default_message = "") -> str:
        """
        Генерирует сообщение на основе шаблона и данных
        :param prompt_file: Файл с шаблоном
        :param data: Данные для подстановки
        :param options: Параметры генерации
        :param default_message: Сообщение по умолчанию
        :return: Текстовое сообщение
        """
        if not prompt_file:
            return default_message
        if os.path.exists(prompt_file):
            if os.path.isfile(prompt_file):
                with open(prompt_file, 'r', encoding='utf-8') as f:
                    prompt = f.read()
                try:
                    options['messages'] = [{"role": "user", "content": prompt.format(**data)}]
                    response = self.client.chat.completions.create(**options)
                    return response.choices[0].message.content.strip()
                except Exception as e:
                    self.log(f"Ошибка при генерации сообщения: {e}")
                    return default_message

        return default_message

    def generate_reinforcement_message(self, mission_name: str, mission_description: str) -> str:
        """
        Генерирует сообщение о подкреплении, подходящее к миссии

        Args:
            mission_name: Название миссии
            mission_description: Описание миссии

        Returns:
            Сгенерированное сообщение о подкреплении
        """
        prompt = f"""
        Создай короткое военное сообщение о прибытии подкрепления.
        Сообщение должно соответствовать стилю миссии "{mission_name}" с описанием "{mission_description}".
        
        Сообщение должно:
        - Быть кратким (1-2 предложения)
        - Звучать как официальное военное докладное сообщение
        - Упоминать тип подкрепления
        - Соответствовать тематике миссии
        
        Пример формата: "Докладываю о прибытии дополнительных сил. Подразделение готово к выполнению задачи."
        
        Сообщение:
        """

        try:
            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",  # Модель не важна для llama.cpp
                messages=[
                    {"role": "system", "content": "Ты военный офицер, докладывающий о прибытии подкрепления."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=100,
                stop=["\n\n"]
            )

            return response.choices[0].message.content.strip()

        except Exception as e:
            # В случае ошибки возвращаем стандартное сообщение
            return f"Докладываю о прибытии подкрепления для выполнения задачи '{mission_name}'."

    def generate_event_message(self, event_name: str, event_description: str, is_enemy=True, model_name="gpt-3.5-turbo") -> str:
        """
        Генерирует сообщение для события

        Args:
            event_name: Название события
            event_description: Описание события
            is_enemy: Флаг, указывающий, является ли событие враждебным

        Returns:
            Сгенерированное сообщение
        """
        enemy_prefix = "вражеского" if is_enemy else "дружественного"
        prompt = f"""
        Создай короткое сообщение для события в ходе задания "{event_name}" с описанием "{event_description}".
        Сообщение информирует о прибытии {enemy_prefix} подкрепления и должно соответствовать стилю миссии.
        Игра посвящена команде X-Com, борющейся с вторжением пришельцев и их местными союзниками.
        
        Пример формата: "Внимание! Прибыли подкрепления: [описание действия]"
        
        Сообщение:
        """

        try:
            response = self.client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": "Ты ведущий игры, объявляющий о событиях, происходящих в игре по просьбам зрителей."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.8,
                max_tokens=120
            )

            return response.choices[0].message.content.strip()

        except Exception as e:
            # В случае ошибки возвращаем стандартное сообщение
            return f"Внимание! Прибыли подкрепления!"

# Экземпляр генератора для использования в приложении
message_generator = MissionMessageGenerator()
