"""Platform-neutral core for the Muse Launcher Linux desktop edition.

The Linux edition uses one Chromium user-data directory per Muse account. Account
metadata is compatible with the Android account backup JSON format; browser
cookies and profile data stay local to this Linux computer.
"""

import json
import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional
from urllib.parse import urlsplit, urlunsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

MUSE_URL = "https://muse.ai/"
BROWSER_CANDIDATES = (
    "chromium",
    "chromium-browser",
    "google-chrome",
    "google-chrome-stable",
    "brave-browser",
    "ungoogled-chromium",
)


@dataclass
class Account:
    id: int
    name: str
    avatar: str = "m"
    proxy: str = ""
    tags: Optional[List[str]] = None
    custom_url: str = ""
    timezone: str = ""

    def __post_init__(self):
        if self.tags is None:
            self.tags = []


def data_directory(environ=None, home=None):
    """Return the XDG data directory used by this Linux edition."""
    env = os.environ if environ is None else environ
    if env.get("XDG_DATA_HOME"):
        return Path(env["XDG_DATA_HOME"]) / "muse-launcher"
    return Path(home or Path.home()) / ".local" / "share" / "muse-launcher"


def account_file(environ=None, home=None):
    return data_directory(environ=environ, home=home) / "accounts.json"


def profile_directory(account_id, root=None, environ=None, home=None):
    base = Path(root) if root is not None else data_directory(environ=environ, home=home)
    if not isinstance(account_id, int) or isinstance(account_id, bool) or account_id <= 0:
        raise ValueError("Account ID must be a positive integer")
    return base / "profiles" / str(account_id)


def normalize_proxy(value):
    """Validate a Chromium-supported proxy URL and return a normalized URL.

    Chromium's command-line proxy setting cannot safely handle proxy credentials.
    The Linux edition therefore rejects userinfo rather than exposing passwords
    in process arguments or storing them as plain text.
    """
    raw = (value or "").strip()
    if not raw:
        return ""
    candidate = raw if "://" in raw else "http://" + raw
    try:
        parts = urlsplit(candidate)
        scheme = parts.scheme.lower()
        host = parts.hostname
        port = parts.port
    except ValueError as exc:
        raise ValueError("Proxy address is invalid: {}".format(exc))
    if scheme not in ("http", "https", "socks5"):
        raise ValueError("Use an HTTP, HTTPS, or SOCKS5 proxy")
    if not host or not port:
        raise ValueError("Proxy must include a host and port, for example 127.0.0.1:7890")
    if parts.username is not None or parts.password is not None or "@" in parts.netloc:
        raise ValueError("Proxy credentials/authentication are not supported in the Linux edition")
    if parts.path not in ("", "/") or parts.query or parts.fragment:
        raise ValueError("Proxy address must contain only a scheme, host, and port")
    host_text = "[{}]".format(host) if ":" in host and not host.startswith("[") else host
    return urlunsplit((scheme, "{}:{}".format(host_text, port), "", "", ""))


def normalize_custom_url(value):
    """Return a validated HTTP(S) account home URL; blank selects muse.ai."""
    raw = (value or "").strip()
    if not raw:
        return ""
    try:
        parts = urlsplit(raw)
        scheme = parts.scheme.lower()
        host = parts.hostname
        # Accessing .port validates malformed/out-of-range ports.
        _port = parts.port
    except ValueError as exc:
        raise ValueError("Custom URL is invalid: {}".format(exc))
    if scheme not in ("http", "https") or not host:
        raise ValueError("Custom URL must be a complete http:// or https:// address")
    if parts.username is not None or parts.password is not None:
        raise ValueError("Custom URLs must not contain embedded credentials")
    return raw


def normalize_timezone(value):
    """Validate an IANA time-zone ID. Blank follows the computer's time zone."""
    raw = (value or "").strip()
    if not raw:
        return ""
    try:
        ZoneInfo(raw)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        raise ValueError("Enter a valid IANA time zone, for example Asia/Kolkata or Europe/London")
    return raw


def timezone_options():
    """Return the full available IANA time-zone set, sorted for a selector."""
    zones = set(available_timezones())
    zones.add("UTC")
    return sorted(zones)


def _account_from_json(item, *, strip_proxy_credentials=False):
    if not isinstance(item, dict):
        raise ValueError("Each account entry must be an object")
    account_id = item.get("id")
    if not isinstance(account_id, int) or isinstance(account_id, bool) or account_id <= 0:
        raise ValueError("Every account needs a positive integer ID")
    name = item.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Every account needs a name")
    avatar = item.get("avatar", "m")
    if not isinstance(avatar, str) or not avatar.strip():
        avatar = "m"
    proxy = item.get("proxy", "")
    if not isinstance(proxy, str):
        proxy = ""
    if strip_proxy_credentials and proxy:
        proxy = _strip_proxy_userinfo(proxy)
    proxy = normalize_proxy(proxy)
    raw_tags = item.get("tags", [])
    if not isinstance(raw_tags, list):
        raw_tags = []
    tags = []
    for tag in raw_tags:
        if isinstance(tag, str) and tag.strip() and tag.strip() not in tags:
            tags.append(tag.strip())
    custom_url = item.get("custom_url", item.get("customUrl", ""))
    timezone = item.get("custom_timezone", item.get("customTimezone", item.get("timezone", "")))
    if not isinstance(custom_url, str):
        custom_url = ""
    if not isinstance(timezone, str):
        timezone = ""
    return Account(
        account_id,
        name.strip(),
        avatar.strip(),
        proxy,
        tags,
        normalize_custom_url(custom_url),
        normalize_timezone(timezone),
    )


def _strip_proxy_userinfo(proxy):
    candidate = proxy.strip()
    if "://" not in candidate:
        candidate = "http://" + candidate
    try:
        parts = urlsplit(candidate)
        if "@" not in parts.netloc:
            return proxy.strip()
        host_port = parts.netloc.rsplit("@", 1)[1]
        return urlunsplit((parts.scheme, host_port, parts.path, parts.query, parts.fragment))
    except ValueError:
        return proxy.strip()


def load_accounts(path=None):
    """Load account metadata. A malformed file raises rather than being replaced."""
    target = Path(path) if path is not None else account_file()
    if not target.exists():
        return []
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Could not read account file: {}".format(exc))
    if not isinstance(payload, list):
        raise ValueError("Account file must contain a JSON array")
    accounts = []
    seen = set()
    for item in payload:
        account = _account_from_json(item)
        if account.id in seen:
            raise ValueError("Account file contains duplicate ID {}".format(account.id))
        seen.add(account.id)
        accounts.append(account)
    return accounts


def _as_json(account):
    return {
        "id": account.id,
        "name": account.name,
        "avatar": account.avatar,
        "hasImage": False,
        "proxy": normalize_proxy(account.proxy),
        "tags": list(account.tags or []),
        "custom_url": normalize_custom_url(account.custom_url),
        "custom_timezone": normalize_timezone(account.timezone),
    }


def save_accounts(accounts, path=None):
    """Atomically persist metadata with user-only directory/file permissions."""
    target = Path(path) if path is not None else account_file()
    records = [_as_json(account) for account in accounts]
    ids = [record["id"] for record in records]
    if len(set(ids)) != len(ids):
        raise ValueError("Cannot save duplicate account IDs")
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        target.parent.chmod(0o700)
    except OSError:
        pass
    fd, temporary_name = tempfile.mkstemp(prefix=".accounts-", suffix=".tmp", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(records, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary_name, 0o600)
        os.replace(temporary_name, target)
    except Exception:
        try:
            os.unlink(temporary_name)
        except OSError:
            pass
        raise


def next_account_id(accounts):
    return max((account.id for account in accounts), default=0) + 1


def merge_imported(existing, imported):
    """Update matching IDs in place and append new accounts, like Android import."""
    merged = list(existing)
    positions = {account.id: index for index, account in enumerate(merged)}
    seen_import_ids = set()
    for account in imported:
        if account.id in seen_import_ids:
            continue
        seen_import_ids.add(account.id)
        if account.id in positions:
            merged[positions[account.id]] = account
        else:
            positions[account.id] = len(merged)
            merged.append(account)
    return merged


def import_accounts(path):
    """Read an Android-compatible account backup, stripping proxy credentials."""
    source = Path(path)
    try:
        payload = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Could not read backup: {}".format(exc))
    if not isinstance(payload, list):
        raise ValueError("Backup must contain a JSON array")
    imported = []
    seen = set()
    for item in payload:
        account = _account_from_json(item, strip_proxy_credentials=True)
        if account.id in seen:
            continue
        seen.add(account.id)
        imported.append(account)
    return imported


def export_accounts(accounts, path):
    """Export account metadata in Android-compatible JSON (never proxy passwords)."""
    target = Path(path)
    records = [_as_json(account) for account in accounts]
    target.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        target.chmod(0o600)
    except OSError:
        pass


def ensure_profile_directory(account_id, root=None):
    target = profile_directory(account_id, root=root)
    for directory in (target.parent.parent, target.parent, target):
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            directory.chmod(0o700)
        except OSError:
            pass
    return target


def remove_profile_directory(account_id, root=None):
    target = profile_directory(account_id, root=root)
    lock = target / "SingletonLock"
    if lock.exists() or lock.is_symlink():
        raise RuntimeError("Close this account's Chromium window before deleting its local profile")
    if target.exists():
        shutil.rmtree(target)


def find_browser(environ=None):
    """Find an installed Chromium-family browser, honoring MUSE_LAUNCHER_BROWSER."""
    env = os.environ if environ is None else environ
    configured = env.get("MUSE_LAUNCHER_BROWSER", "").strip()
    if configured:
        if os.path.sep in configured:
            path = Path(configured).expanduser()
            if path.is_file() and os.access(str(path), os.X_OK):
                return str(path)
        else:
            found = shutil.which(configured)
            if found:
                return found
        raise FileNotFoundError("MUSE_LAUNCHER_BROWSER does not point to an executable")
    for candidate in BROWSER_CANDIDATES:
        found = shutil.which(candidate)
        if found:
            return found
    raise FileNotFoundError("Install Chromium, Google Chrome, Brave, or another supported Chromium browser")


def browser_command(account, browser=None, profile_root=None):
    """Build an argv list; subprocess can execute it without a shell."""
    executable = browser or find_browser()
    profile = ensure_profile_directory(account.id, root=profile_root)
    custom_url = normalize_custom_url(account.custom_url)
    command = [
        executable,
        "--user-data-dir={}".format(profile),
        "--profile-directory=Default",
        "--app={}".format(custom_url or MUSE_URL),
        "--no-first-run",
        "--no-default-browser-check",
    ]
    timezone = normalize_timezone(account.timezone)
    if timezone:
        command.append("--force-time-zone-for-testing={}".format(timezone))
    proxy = normalize_proxy(account.proxy)
    if proxy:
        command.append("--proxy-server={}".format(proxy))
    return command
