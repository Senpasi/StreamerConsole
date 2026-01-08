class Context:
    def __init__(self):
        self._data = {}

    def add(self, key, value):
        if key not in self._data:
            self._data[key] = []
        if not isinstance(self._data[key], list):
            self._data[key] = []
        self._data[key].append(value)

    def set(self, key, value):
        self._data[key] = value

    def get(self, key):
        if key in self._data:
            return self._data[key]
        else:
            return []

    def get_all(self):
        return self._data

    def clear(self):
        self._data = {}

    def __iter__(self):
        return iter(self._data)