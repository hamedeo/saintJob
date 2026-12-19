import unittest
from unittest.mock import Mock, patch

import requests
from urllib3.exceptions import MaxRetryError

from src import main
from src.models import Job
from src.sources.http import career_session


class CollectionTests(unittest.TestCase):
    def test_every_enabled_source_can_be_created(self):
        for config in main.load_source_configs():
            if config.get("enabled", True):
                with self.subTest(source=config["id"]):
                    main.create_source(config)

    def test_monumental_collects_matching_job(self):
        config = next(c for c in main.load_source_configs() if c["type"] == "monumental")
        listing = Mock(text='<a href="/jobs/hardware/mechanical-engineer/">Job</a>')
        detail = Mock(text='<h1>Mechanical Engineer</h1><p>Amsterdam</p>')
        with patch("src.sources.monumental.requests.get", side_effect=[listing, detail]):
            jobs = main.create_source(config).fetch_jobs()
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].title, "Mechanical Engineer")

    def test_source_failure_keeps_successful_jobs(self):
        job = Job("good", "Good", "1", "Engineer", "https://example.com/job")
        configs = [{"name": "failed"}, {"name": "good"}]
        with patch.object(main, "load_source_configs", return_value=configs), patch.object(
            main, "create_source", side_effect=[requests.Timeout("timeout"), Mock(fetch_jobs=lambda: [job])]
        ):
            jobs, failures = main.collect_jobs()
        self.assertEqual(jobs, [job])
        self.assertEqual(failures, 1)

    def test_partial_success_saves_delivered_jobs(self):
        job = Job("good", "Good", "1", "Engineer", "https://example.com/job")
        with patch.object(main, "load_dotenv"), patch.object(
            main, "collect_jobs", return_value=([job], 1)
        ), patch.object(main, "load_seen_job_ids", return_value={"old:1"}), patch.object(
            main, "send_telegram_job"
        ) as send, patch.object(main, "save_seen_job_ids") as save:
            main.main()
        send.assert_called_once_with(job)
        self.assertEqual(save.call_args.args[0], {"old:1", "good:1"})

    def test_total_failure_still_fails(self):
        with patch.object(main, "load_dotenv"), patch.object(
            main, "collect_jobs", return_value=([], 1)
        ), self.assertRaises(RuntimeError):
            main.main()

    def test_retries_are_bounded_and_respect_retry_after(self):
        for methods in (("GET",), ("POST",)):
            with career_session(allowed_methods=methods) as session:
                retry = session.get_adapter("https://example.com").max_retries
                self.assertEqual(retry.total, 2)
                self.assertTrue(retry.respect_retry_after_header)
                self.assertIn(429, retry.status_forcelist)
                self.assertEqual(retry.allowed_methods, methods)
                with self.assertRaises(MaxRetryError):
                    for _ in range(3):
                        retry = retry.increment(method=methods[0], error=requests.ConnectionError())


if __name__ == "__main__":
    unittest.main()
