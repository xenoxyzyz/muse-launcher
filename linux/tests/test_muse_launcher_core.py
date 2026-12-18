import json
import os
import tempfile
import unittest
from pathlib import Path

from muse_launcher_core import (
    Account,
    browser_command,
    data_directory,
    export_accounts,
    import_accounts,
    load_accounts,
    merge_imported,
    normalize_custom_url,
    normalize_proxy,
    normalize_timezone,
    profile_directory,
    save_accounts,
    timezone_options,
)


class MuseLauncherCoreTests(unittest.TestCase):
    def test_data_directory_obeys_xdg(self):
        self.assertEqual(
            Path("/tmp/test-data/muse-launcher"),
            data_directory(environ={"XDG_DATA_HOME": "/tmp/test-data"}, home="/unused"),
        )
        self.assertEqual(
            Path("/home/test/.local/share/muse-launcher"),
            data_directory(environ={}, home="/home/test"),
        )

    def test_proxy_normalization_and_auth_rejection(self):
        self.assertEqual("http://127.0.0.1:7890", normalize_proxy("127.0.0.1:7890"))
        self.assertEqual("socks5://localhost:1080", normalize_proxy("socks5://localhost:1080"))
        with self.assertRaisesRegex(ValueError, "credentials"):
            normalize_proxy("http://user:secret@proxy.example:3128")
        with self.assertRaises(ValueError):
            normalize_proxy("file:///tmp/proxy")

    def test_custom_url_and_iana_timezone_validation(self):
        self.assertEqual("", normalize_custom_url("  "))
        self.assertEqual("https://example.org/path", normalize_custom_url("https://example.org/path"))
        self.assertEqual("", normalize_timezone(""))
        self.assertEqual("Asia/Kolkata", normalize_timezone("Asia/Kolkata"))
        with self.assertRaises(ValueError):
            normalize_custom_url("javascript:alert(1)")
        with self.assertRaises(ValueError):
            normalize_custom_url("https://user:pass@example.org")
        with self.assertRaises(ValueError):
            normalize_timezone("Mars/Olympus_Mons")

    def test_timezone_options_contains_full_iana_catalog(self):
        zones = timezone_options()
        self.assertGreater(len(zones), 400)
        self.assertEqual(sorted(zones), zones)
        self.assertIn("Asia/Kolkata", zones)
        self.assertIn("America/Los_Angeles", zones)
        self.assertIn("UTC", zones)

    def test_account_data_round_trip_is_private_and_keeps_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "nested" / "accounts.json"
            accounts = [Account(3, "Work", "W", "", ["team"], "https://example.org", "Asia/Kolkata")]
            save_accounts(accounts, target)
            restored = load_accounts(target)
            self.assertEqual(accounts[0], restored[0])
            self.assertEqual(0o700, target.parent.stat().st_mode & 0o777)
            self.assertEqual(0o600, target.stat().st_mode & 0o777)
            payload = json.loads(target.read_text(encoding="utf-8"))
            self.assertEqual("https://example.org", payload[0]["custom_url"])
            self.assertEqual("Asia/Kolkata", payload[0]["custom_timezone"])

    def test_import_accepts_android_fields_and_strips_proxy_credentials(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "android-backup.json"
            source.write_text(
                json.dumps([
                    {
                        "id": 7,
                        "name": "Personal",
                        "avatar": "P",
                        "proxy": "http://user:secret@127.0.0.1:8080",
                        "tags": ["main"],
                        "custom_url": "https://example.org/home",
                        "custom_timezone": "Europe/London",
                    }
                ]),
                encoding="utf-8",
            )
            imported = import_accounts(source)
            self.assertEqual("http://127.0.0.1:8080", imported[0].proxy)
            self.assertEqual("https://example.org/home", imported[0].custom_url)
            self.assertEqual("Europe/London", imported[0].timezone)
            backup = Path(tmp) / "linux-backup.json"
            export_accounts(imported, backup)
            self.assertNotIn("secret", backup.read_text(encoding="utf-8"))
            self.assertEqual(imported, import_accounts(backup))

    def test_merge_updates_ids_and_appends_new_accounts(self):
        existing = [Account(1, "Old"), Account(2, "Keep")]
        imported = [Account(1, "Updated", custom_url="https://example.org"), Account(3, "New")]
        merged = merge_imported(existing, imported)
        self.assertEqual([1, 2, 3], [item.id for item in merged])
        self.assertEqual("Updated", merged[0].name)
        self.assertEqual("https://example.org", merged[0].custom_url)

    def test_browser_command_isolates_profiles_and_applies_custom_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = Account(1, "One", custom_url="https://example.org/start", timezone="Asia/Kolkata")
            second = Account(2, "Two")
            one = browser_command(first, browser="/usr/bin/chromium", profile_root=tmp)
            two = browser_command(second, browser="/usr/bin/chromium", profile_root=tmp)
            one_profile = next(arg for arg in one if arg.startswith("--user-data-dir="))
            two_profile = next(arg for arg in two if arg.startswith("--user-data-dir="))
            self.assertNotEqual(one_profile, two_profile)
            self.assertIn("--app=https://example.org/start", one)
            self.assertIn("--force-time-zone-for-testing=Asia/Kolkata", one)
            self.assertIn("--app=https://muse.ai/", two)
            self.assertFalse(any(arg.startswith("--force-time-zone") for arg in two))
            self.assertEqual(profile_directory(1, root=tmp), Path(one_profile.split("=", 1)[1]))

    def test_malformed_file_is_not_treated_as_empty_accounts(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "accounts.json"
            target.write_text("{broken", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_accounts(target)


if __name__ == "__main__":
    unittest.main()
