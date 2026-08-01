import httpx
import threading
import time
from lxml import etree
from .base_context_source import BaseContextSource


class RSSFeed(BaseContextSource):
    def __init__(self, options=None, logger=None):
        super().__init__(options, logger)
        if options is None:
            options = {}
        self.feed_url = options.get('feed_url', '').strip()
        self.poll_interval = options.get('poll_interval', 30)  # секунды
        self.httpx_options = options.get('httpx', {})
        self.format = options.get('format', '[{pub_date_text}]:{title} — {link}')
        self.logger = logger
        self.running = False
        self.callback = None
        self.seen_entries = set()  # Для отслеживания уже обработанных записей
        self.client = None

    def init(self):
        self.log(_("Инициализация модуля RSS-ленты"))
        return True

    def get_required_fields(self):
        return [
            {
                "id": "feed_url",
                "label": _("URL RSS-ленты"),
                "placeholder": "https://example.com/feed.xml",
                "type": "string",
                "help": _("Ссылка на RSS или Atom-ленту")
            },
            {
                "id": "poll_interval",
                "label": _("Интервал опроса (сек)"),
                "placeholder": "30",
                "type": "number",
                "help": _("Как часто проверять ленту (по умолчанию: 30 сек)")
            }
        ]

    def is_ready(self):
        return bool(self.feed_url)

    def set_config(self, config):
        self.feed_url = config.get("feed_url", "").strip()
        poll_val = config.get("poll_interval", 30)
        try:
            self.poll_interval = float(poll_val) if poll_val else 30
        except (ValueError, TypeError):
            self.poll_interval = 30

    def _fetch_feed(self):
        try:
            response = self.client.get(self.feed_url)
            response.raise_for_status()
            return etree.fromstring(response.content)
        except Exception as e:
            self.log(_("Ошибка при загрузке RSS: {}").format(e), level="error")
            return None

    def _parse_entry(self, item):
        def get_text(element):
            if element is None:
                return ""
            # Если у элемента есть дочерние теги (например, HTML в <content>), можно оставить как строку
            if len(element) == 0:
                return element.text or ""
            else:
                return etree.tostring(element, encoding='unicode', method='html')

        entry = {}

        # Извлекаем теги без namespace в ключ
        for elem in item.iter():
            tag = etree.QName(elem).localname.lower()

            if tag in entry:
                continue

            entry[tag] = get_text(elem).strip()

        description = (
                entry.get('description') or
                entry.get('summary') or
                entry.get('content') or
                ""
        )
        entry['description'] = description
        entry['id'] = entry.get('guid') or entry.get('link') or entry.get('title') or str(hash(description[:50]))
        entry['pub_date_text'] = entry.get('pubdate') or entry.get('published') or entry.get('updated') or ""

        return entry

    def _format_entry(self, entry):
        result = self.format
        for key, value in entry.items():
            placeholder = f"{{{key}}}"
            if placeholder in result:
                # slices: {description:.100}
                import re
                pattern = rf"\{{{key}:\.(\d+)\}}"
                match = re.search(pattern, result)
                if match:
                    max_len = int(match.group(1))
                    value = value[:max_len] + "..." if len(value) > max_len else value
                    result = re.sub(pattern, value, result)
                else:
                    result = result.replace(placeholder, str(value))
        return result

    def _process_feed(self, root):
        namespace = root.nsmap.get(None, '')
        ns = {'ns': namespace} if namespace else {}

        if root.tag == 'feed':  # Atom
            items = root.xpath('//ns:entry', namespaces=ns)
        else:  # RSS
            items = root.xpath('//item')

        new_entries = []

        for item in items:
            entry = self._parse_entry(item)
            if not entry["id"]:
                continue

            if entry["id"] not in self.seen_entries:
                self.seen_entries.add(entry["id"])
                new_entries.append(entry)

        # Отправляем в обратный вызов
        for entry in new_entries:
            if self.callback:
                self.callback(self, self._format_entry(entry))

    def _poll_worker(self):
        while self.running:
            feed_data = self._fetch_feed()
            if feed_data is not None:
                self._process_feed(feed_data)

            # Ждём перед следующим опросом
            for _ in range(int(self.poll_interval * 10)):
                if not self.running:
                    break
                time.sleep(0.1)  # Не блокируем полностью

    def start(self, callback=None):
        if self.running:
            self.log(_("Уже запущено"))
            return

        if not self.feed_url:
            self.log(_("Не указан feed_url"))
            return

        self.callback = callback
        self.running = True

        # Настройка HTTP-клиента
        if self.httpx_options:
            self.client = httpx.Client(**self.httpx_options)
        else:
            self.client = httpx.Client(http2=True, timeout=10.0)

        # Запуск в отдельном потоке
        thread = threading.Thread(target=self._poll_worker, daemon=True)
        thread.start()
        self.log(_("Прослушивание RSS-ленты: {} (каждые {} с.)").format(self.feed_url, self.poll_interval))

    def stop(self):
        if self.running:
            self.running = False
            if self.client:
                self.client.close()
            self.log(_("RSS-лента остановлена"))