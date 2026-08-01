import requests
from datetime import datetime, timedelta, timezone
from .base import DonationSource


class DonatePaySource(DonationSource):
    def __init__(self, config, logger=None):
        super().__init__(config, logger)
        self.processed_ids = set()

    def get_new_donations(self):
        token = self.config.get('access_token')
        last_id = self.config.get('last_transaction_id', '')
        url = self.config.get('api_url', 'https://donatepay.ru/api/v1/notifications')

        params = {
            'access_token': token,
            'after': last_id,
            'type': 'donation'
        }

        try:
            response = requests.get(url, params=params)
            response.raise_for_status()
            data = response.json()
            donations = data.get('data', [])

            if donations:
                # Обновляем ID последнего доната, так как сортировка по убыванию, первый элемент - самый новый
                self.config['last_transaction_id'] = donations[0]['id']

            formatted = []
            for d in donations:
                d_id = d['id']
                if d_id in self.processed_ids:
                    continue
                self.processed_ids.add(d_id)
                date_string = d.get('created_at', '')
                if not date_string:
                    continue
                donat_datetime = datetime.fromisoformat(date_string.replace('Z', '+00:00'))
                if datetime.now(timezone.utc) - timedelta(minutes=30) > donat_datetime:
                    continue
                formatted.append({
                    'id': d_id,
                    'sum': float(d.get('vars',{}).get('sum')),
                    'message': d.get('vars',{}).get('comment', ''),
                    'username': d.get('username', 'Аноним'),
                    'datetime': donat_datetime
                })
            return formatted

        except Exception as e:
            self.log(_("Ошибка при получении донатов: {}").format(self.clean_log(e)))
            return []

    def clean_log(self, error_msg):
        error_msg = str(error_msg)
        access_token = self.config.get('access_token', '')
        if access_token and access_token in error_msg:
            error_msg = error_msg.replace(access_token, '*' * len(access_token))
        return error_msg
