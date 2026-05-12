"""
Tests for SCRUM-122:
- Handshake entry in DEFAULT_COMMANDS and default_commands.json
- Consistency between Python list and JSON file
- WebSocketManager.send_json behaviour (connected and disconnected)
- No existing commands altered
"""

import json
import os
import unittest
from unittest.mock import MagicMock, patch

# Ensure the project root is importable regardless of where pytest is invoked.
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utilities import DEFAULT_COMMANDS
from ws_client import WebSocketManager

_JSON_PATH = os.path.join(os.path.dirname(__file__), "..", "default_commands.json")


def _load_json_commands():
    with open(_JSON_PATH, encoding="utf-8") as fh:
        return json.load(fh)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _cmd_by_name(name, source=None):
    """Return the first command dict whose 'name' matches, or None."""
    cmds = source if source is not None else DEFAULT_COMMANDS
    return next((c for c in cmds if c["name"] == name), None)


# ---------------------------------------------------------------------------
# 1. Handshake entry exists in DEFAULT_COMMANDS with correct payload
# ---------------------------------------------------------------------------

class TestHandshakeInDefaultCommands(unittest.TestCase):
    def setUp(self):
        self.cmd = _cmd_by_name("Handshake")

    def test_handshake_entry_exists(self):
        self.assertIsNotNone(self.cmd, "Handshake entry missing from DEFAULT_COMMANDS")

    def test_handshake_payload_type(self):
        self.assertEqual(self.cmd["payload"]["type"], "handshake")

    def test_handshake_payload_device_id(self):
        self.assertEqual(self.cmd["payload"]["deviceId"], "device-001")

    def test_handshake_payload_firmware_version(self):
        self.assertEqual(self.cmd["payload"]["firmwareVersion"], "1.0.0")

    def test_handshake_payload_capabilities(self):
        self.assertEqual(
            self.cmd["payload"]["capabilities"], ["telemetry", "alerts"]
        )

    def test_handshake_index_is_4(self):
        """Handshake must be at index 4 (before HTTP POST sample)."""
        names = [c["name"] for c in DEFAULT_COMMANDS]
        self.assertEqual(names.index("Handshake"), 4)


# ---------------------------------------------------------------------------
# 2. default_commands.json contains the same Handshake entry
# ---------------------------------------------------------------------------

class TestHandshakeInJsonFile(unittest.TestCase):
    def setUp(self):
        self.json_cmds = _load_json_commands()
        self.cmd = _cmd_by_name("Handshake", self.json_cmds)

    def test_handshake_entry_exists_in_json(self):
        self.assertIsNotNone(self.cmd, "Handshake entry missing from default_commands.json")

    def test_handshake_payload_type_in_json(self):
        self.assertEqual(self.cmd["payload"]["type"], "handshake")

    def test_handshake_payload_device_id_in_json(self):
        self.assertEqual(self.cmd["payload"]["deviceId"], "device-001")

    def test_handshake_payload_firmware_version_in_json(self):
        self.assertEqual(self.cmd["payload"]["firmwareVersion"], "1.0.0")

    def test_handshake_payload_capabilities_in_json(self):
        self.assertEqual(
            self.cmd["payload"]["capabilities"], ["telemetry", "alerts"]
        )


# ---------------------------------------------------------------------------
# 3. Consistency: DEFAULT_COMMANDS and default_commands.json must match
# ---------------------------------------------------------------------------

class TestCommandsConsistency(unittest.TestCase):
    def setUp(self):
        self.json_cmds = _load_json_commands()

    def test_same_number_of_commands(self):
        self.assertEqual(len(DEFAULT_COMMANDS), len(self.json_cmds))

    def test_names_match_in_order(self):
        py_names = [c["name"] for c in DEFAULT_COMMANDS]
        json_names = [c["name"] for c in self.json_cmds]
        self.assertEqual(py_names, json_names)

    def test_payloads_match(self):
        for py_cmd, json_cmd in zip(DEFAULT_COMMANDS, self.json_cmds):
            with self.subTest(name=py_cmd["name"]):
                self.assertEqual(
                    py_cmd["payload"],
                    json_cmd["payload"],
                    msg=f"Payload mismatch for command '{py_cmd['name']}'",
                )


# ---------------------------------------------------------------------------
# 4. Existing commands are unchanged
# ---------------------------------------------------------------------------

class TestExistingCommandsUnchanged(unittest.TestCase):
    def test_ping_payload(self):
        cmd = _cmd_by_name("Ping")
        self.assertIsNotNone(cmd)
        self.assertEqual(cmd["payload"]["action"], "ping")
        self.assertIn("timestamp", cmd["payload"])

    def test_login_payload(self):
        cmd = _cmd_by_name("Login")
        self.assertIsNotNone(cmd)
        self.assertEqual(cmd["payload"]["action"], "login")
        self.assertEqual(cmd["payload"]["username"], "demo_user")
        self.assertIn("token", cmd["payload"])

    def test_subscribe_payload(self):
        cmd = _cmd_by_name("Subscribe")
        self.assertIsNotNone(cmd)
        self.assertEqual(cmd["payload"]["action"], "subscribe")
        self.assertEqual(cmd["payload"]["channel"], "events")

    def test_echo_payload(self):
        cmd = _cmd_by_name("Echo")
        self.assertIsNotNone(cmd)
        self.assertEqual(cmd["payload"]["action"], "echo")
        self.assertEqual(cmd["payload"]["message"], "hello from tkinter client")

    def test_http_post_sample_payload(self):
        cmd = _cmd_by_name("HTTP POST sample")
        self.assertIsNotNone(cmd)
        self.assertEqual(cmd["payload"]["method"], "POST")
        self.assertEqual(cmd["payload"]["path"], "/api/commands")

    def test_command_order(self):
        expected_order = ["Ping", "Login", "Subscribe", "Echo", "Handshake", "HTTP POST sample"]
        actual_order = [c["name"] for c in DEFAULT_COMMANDS]
        self.assertEqual(actual_order, expected_order)


# ---------------------------------------------------------------------------
# 5. DEFAULT_COMMANDS has 6 entries (drives column count in ui.py)
# ---------------------------------------------------------------------------

class TestDefaultCommandsCount(unittest.TestCase):
    def test_six_commands(self):
        self.assertEqual(len(DEFAULT_COMMANDS), 6)


# ---------------------------------------------------------------------------
# 6. WebSocketManager.send_json — connected path (unit, mock)
# ---------------------------------------------------------------------------

class TestWebSocketManagerSendJsonConnected(unittest.TestCase):
    def _make_manager(self):
        mock_logger = MagicMock()
        manager = WebSocketManager(mock_logger)
        manager.connected = True
        manager.ws_app = MagicMock()
        return manager, mock_logger

    def test_send_json_calls_ws_app_send(self):
        manager, _ = self._make_manager()
        payload = DEFAULT_COMMANDS[4]["payload"]  # Handshake
        manager.send_json(payload)
        manager.ws_app.send.assert_called_once()

    def test_send_json_serialises_to_valid_json(self):
        manager, _ = self._make_manager()
        payload = DEFAULT_COMMANDS[4]["payload"]
        manager.send_json(payload)
        raw = manager.ws_app.send.call_args[0][0]
        parsed = json.loads(raw)
        self.assertEqual(parsed, payload)

    def test_send_json_handshake_keys_present(self):
        manager, _ = self._make_manager()
        payload = DEFAULT_COMMANDS[4]["payload"]
        manager.send_json(payload)
        raw = manager.ws_app.send.call_args[0][0]
        parsed = json.loads(raw)
        for key in ("type", "deviceId", "firmwareVersion", "capabilities"):
            self.assertIn(key, parsed)

    def test_send_json_logs_sent_message(self):
        manager, mock_logger = self._make_manager()
        payload = DEFAULT_COMMANDS[4]["payload"]
        manager.send_json(payload)
        mock_logger.log.assert_called_once()
        log_text = mock_logger.log.call_args[0][0]
        self.assertIn("Sent WebSocket message", log_text)

    def test_send_json_capabilities_list_preserved(self):
        manager, _ = self._make_manager()
        payload = DEFAULT_COMMANDS[4]["payload"]
        manager.send_json(payload)
        raw = manager.ws_app.send.call_args[0][0]
        parsed = json.loads(raw)
        self.assertEqual(parsed["capabilities"], ["telemetry", "alerts"])


# ---------------------------------------------------------------------------
# 7. WebSocketManager.send_json — disconnected path (no crash)
# ---------------------------------------------------------------------------

class TestWebSocketManagerSendJsonDisconnected(unittest.TestCase):
    def test_send_when_not_connected_logs_and_does_not_raise(self):
        mock_logger = MagicMock()
        manager = WebSocketManager(mock_logger)
        # connected=False, ws_app=None by default
        payload = DEFAULT_COMMANDS[4]["payload"]
        # Must not raise
        manager.send_json(payload)
        mock_logger.log.assert_called_once()
        log_text = mock_logger.log.call_args[0][0]
        self.assertIn("not connected", log_text)

    def test_send_when_connected_false_but_ws_app_set_logs_and_does_not_raise(self):
        mock_logger = MagicMock()
        manager = WebSocketManager(mock_logger)
        manager.connected = False
        manager.ws_app = MagicMock()
        manager.send_json(DEFAULT_COMMANDS[4]["payload"])
        mock_logger.log.assert_called_once()
        manager.ws_app.send.assert_not_called()

    def test_send_when_ws_app_none_but_connected_true_logs_and_does_not_raise(self):
        """Guard: connected flag is True but ws_app is unexpectedly None."""
        mock_logger = MagicMock()
        manager = WebSocketManager(mock_logger)
        manager.connected = True
        manager.ws_app = None
        manager.send_json(DEFAULT_COMMANDS[4]["payload"])
        mock_logger.log.assert_called_once()
        mock_logger.log.call_args[0][0].index("not connected")  # must mention it


if __name__ == "__main__":
    unittest.main()
