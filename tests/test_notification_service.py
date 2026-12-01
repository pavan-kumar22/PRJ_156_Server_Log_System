import unittest
from unittest.mock import MagicMock, patch

import requests
import notification.main as notification


class TestNotificationService(unittest.TestCase):

    def setUp(self):
        notification._recent_alerts.clear()

        self.original_config = {
            "SLACK_WEBHOOK_URL": notification.SLACK_WEBHOOK_URL,
            "SMTP_SERVER": notification.SMTP_SERVER,
            "SMTP_PORT": notification.SMTP_PORT,
            "SMTP_USERNAME": notification.SMTP_USERNAME,
            "SMTP_PASSWORD": notification.SMTP_PASSWORD,
            "ALERT_EMAIL_TO": notification.ALERT_EMAIL_TO,
        }

        self.event = notification.NotificationRequest(
            category="Security Threat",
            confidence=0.95,
            level="CRITICAL",
            service="test-service",
            endpoint="/api/test",
            status_code=500,
            message="Suspicious login detected",
            timestamp="2026-11-29T10:00:00"
        )

    def tearDown(self):
        notification._recent_alerts.clear()

        for name, value in self.original_config.items():
            setattr(notification, name, value)

    def test_critical_event_requires_alert(self):
        result, reason = notification.should_alert(self.event)
        self.assertTrue(result)
        self.assertEqual(reason, "critical severity")

    def test_normal_event_does_not_require_alert(self):
        event = notification.NotificationRequest(
            category="Routine Audit",
            confidence=0.95,
            level="INFO",
            message="Routine operation completed"
        )
        result, reason = notification.should_alert(event)
        self.assertFalse(result)
        self.assertEqual(reason, "below alert threshold")

    def test_first_alert_is_not_duplicate(self):
        self.assertFalse(notification.is_duplicate_alert(self.event))

    def test_repeated_alert_is_duplicate(self):
        self.assertFalse(notification.is_duplicate_alert(self.event))
        self.assertTrue(notification.is_duplicate_alert(self.event))

    def test_expired_alert_is_accepted_again(self):
        fingerprint = notification.create_alert_fingerprint(self.event)
        notification._recent_alerts[fingerprint] = (
            notification.time.time()
            - notification.ALERT_DEDUP_WINDOW_SECONDS
            - 1
        )

        notification.cleanup_old_alerts()
        self.assertFalse(notification.is_duplicate_alert(self.event))

    def test_normal_event_does_not_send_notifications(self):
        event = notification.NotificationRequest(
            category="Routine Audit",
            confidence=0.95,
            level="INFO",
            message="Routine operation completed"
        )

        with patch.object(
            notification, "send_slack_notification"
        ) as slack, patch.object(
            notification, "send_email_notification"
        ) as email:

            result = notification.notify(event)

        self.assertFalse(result["alert"])
        self.assertFalse(result["slack_sent"])
        self.assertFalse(result["email_sent"])
        slack.assert_not_called()
        email.assert_not_called()

    def test_duplicate_alert_does_not_send_notifications(self):
        with patch.object(
            notification, "send_slack_notification"
        ) as slack, patch.object(
            notification, "send_email_notification"
        ) as email:

            first = notification.notify(self.event)
            second = notification.notify(self.event)

        self.assertEqual(first["status"], "accepted")
        self.assertEqual(second["status"], "suppressed")
        self.assertEqual(second["reason"], "duplicate alert")
        slack.assert_called_once()
        email.assert_called_once()

    def test_slack_success(self):
        notification.SLACK_WEBHOOK_URL = "https://mock.invalid/webhook"

        response = MagicMock()

        with patch.object(
            notification.requests, "post", return_value=response
        ) as post:
            result = notification.send_slack_notification(self.event)

        self.assertTrue(result)
        post.assert_called_once()
        response.raise_for_status.assert_called_once()

    def test_slack_failure_is_handled(self):
        notification.SLACK_WEBHOOK_URL = "https://mock.invalid/webhook"

        with patch.object(
            notification.requests,
            "post",
            side_effect=requests.RequestException("mock failure")
        ):
            result = notification.send_slack_notification(self.event)

        self.assertFalse(result)

    def test_email_success(self):
        notification.SMTP_SERVER = "mock.smtp.invalid"
        notification.SMTP_PORT = 587
        notification.SMTP_USERNAME = "test@example.invalid"
        notification.SMTP_PASSWORD = "mock-password"
        notification.ALERT_EMAIL_TO = "alerts@example.invalid"

        smtp_server = MagicMock()

        with patch.object(
            notification.smtplib,
            "SMTP"
        ) as smtp:
            smtp.return_value.__enter__.return_value = smtp_server

            result = notification.send_email_notification(self.event)

        self.assertTrue(result)
        smtp.assert_called_once()
        smtp_server.starttls.assert_called_once()
        smtp_server.login.assert_called_once()
        smtp_server.send_message.assert_called_once()

    def test_email_failure_is_handled(self):
        notification.SMTP_SERVER = "mock.smtp.invalid"
        notification.SMTP_PORT = 587
        notification.SMTP_USERNAME = "test@example.invalid"
        notification.SMTP_PASSWORD = "mock-password"
        notification.ALERT_EMAIL_TO = "alerts@example.invalid"

        with patch.object(
            notification.smtplib,
            "SMTP",
            side_effect=OSError("mock SMTP failure")
        ):
            result = notification.send_email_notification(self.event)

        self.assertFalse(result)


    def test_slack_failure_does_not_block_email(self):
        with patch.object(
            notification, "send_slack_notification", return_value=False
        ) as slack, patch.object(
            notification, "send_email_notification", return_value=True
        ) as email:
            result = notification.notify(self.event)

        self.assertTrue(result["alert"])
        self.assertFalse(result["slack_sent"])
        self.assertTrue(result["email_sent"])
        slack.assert_called_once()
        email.assert_called_once()

    def test_email_failure_does_not_block_slack(self):
        with patch.object(
            notification, "send_slack_notification", return_value=True
        ) as slack, patch.object(
            notification, "send_email_notification", return_value=False
        ) as email:
            result = notification.notify(self.event)

        self.assertTrue(result["alert"])
        self.assertTrue(result["slack_sent"])
        self.assertFalse(result["email_sent"])
        slack.assert_called_once()
        email.assert_called_once()


if __name__ == "__main__":
    unittest.main(verbosity=2)
