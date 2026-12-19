import unittest
from unittest.mock import Mock, patch

from src.models import Job
from src.notifier import TelegramNotificationError, send_telegram_job


class NotificationTests(unittest.TestCase):
    def setUp(self):
        self.job = Job("test", "Test", "1", "Engineer", "https://example.com/job")
        self.destinations = [
            {"name": "private chat", "chat_id": "private"},
            {"name": "group topic", "chat_id": "group", "message_thread_id": 1},
        ]

    def send(self, responses, destinations=None):
        with patch.dict("os.environ", {"TELEGRAM_BOT_TOKEN": "test"}), patch(
            "src.notifier.get_telegram_destinations", return_value=destinations or self.destinations
        ), patch("src.notifier.requests.post", side_effect=responses) as post:
            send_telegram_job(self.job)
            return post

    def response(self, status, description=""):
        return Mock(
            status_code=status, ok=status == 200,
            json=lambda: {"ok": status == 200, "description": description},
        )

    def test_deactivated_private_chat_does_not_stop_group_delivery(self):
        post = self.send([
            self.response(403, "Forbidden: user is deactivated"), self.response(200)
        ])
        self.assertEqual(post.call_count, 2)
        self.assertEqual(post.call_args.kwargs["json"]["chat_id"], "group")

    def test_deactivated_only_destination_still_fails(self):
        with self.assertRaisesRegex(TelegramNotificationError, "deactivated"):
            self.send([self.response(403, "Forbidden: user is deactivated")], self.destinations[:1])

    def test_other_errors_remain_failures_even_when_group_succeeds(self):
        with self.assertRaisesRegex(TelegramNotificationError, "chat not found"):
            self.send([self.response(400, "Bad Request: chat not found"), self.response(200)])

    def test_all_destinations_succeed(self):
        self.assertEqual(self.send([self.response(200), self.response(200)]).call_count, 2)
