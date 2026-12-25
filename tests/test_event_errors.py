"""Verify 400 counters with local mocks and no recorder."""
import unittest
from unittest.mock import AsyncMock, Mock

import aiohttp

from reolink_aio.api import Host
from reolink_aio.exceptions import ApiError


class EventErrorTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.session = Mock(closed=False, post=AsyncMock())
        self.api = Host("localhost", "test", "test", aiohttp_get_session_callback=lambda: self.session)
        self.api._subscribe_url = "http://localhost/"

    async def test_pullpoint_and_other_onvif(self):
        api = self.api
        for code, mutex in [(400, api._long_poll_mutex), (400, api._send_mutex), (404, api._long_poll_mutex)]:
            self.session.post.side_effect = aiohttp.ClientResponseError(Mock(), (), status=code)
            with self.assertRaises(ApiError):
                await api.subscription_send({}, "", mutex=mutex)
        self.assertEqual(api.event_clip_errors_400["pullpoint"], 1)
        self.assertEqual(api.event_clip_errors_400["onvif"], 1)
        self.session.post.side_effect = None
        self.session.post.return_value = Mock(status=400, text=AsyncMock(return_value="error"))
        with self.assertRaises(ApiError):
            await api.subscription_send({}, "", mutex=api._long_poll_mutex)
        self.assertEqual(api.event_clip_errors_400["pullpoint"], 2)

    async def test_bad_status_does_not_interrupt_unsubscribe(self):
        from reolink_aio.enums import SubType
        api = self.api
        api._subscription_manager_url[SubType.push] = "http://localhost/"
        self.session.post.side_effect = aiohttp.ClientResponseError(Mock(), (), status=400)
        with self.assertLogs("reolink_aio.api", level="ERROR"):
            await api.unsubscribe()
        self.assertNotIn(SubType.push, api._subscription_manager_url)
        self.assertEqual(api.event_clip_errors_400["onvif"], 1)

    async def test_baichuan_commands(self):
        bc = self.api.baichuan
        bc._connect_if_needed = AsyncMock()
        bc._logged_in = True
        bc._connection = Mock(send=AsyncMock())
        for cmd, code in [(2,400),(143,400),(144,400),(143,401),(31,400)]:
            bc._connection.send.side_effect = ApiError("test", rspCode=code)
            with self.assertRaises(ApiError):
                await bc.send(cmd, retry=1)
        self.assertEqual(self.api.event_clip_errors_400, {"pullpoint": 0, "onvif": 0, "logout": 1, "download": 2})


if __name__ == "__main__":
    unittest.main()
