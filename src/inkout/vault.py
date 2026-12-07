"""Vault: placeholder to original value map, with JSON export for multi-turn chats."""

from __future__ import annotations

import json
import re
import threading
from collections.abc import Iterable, Iterator
from typing import Any

DEFAULT_TEMPLATE = "<{ENTITY}_{n}>"
_VERSION = 1

# Entities whose full value is never handed back or written out unless the caller opts in by
# name. Aadhaar numbers are the case: UIDAI treats storing or displaying a full number as
# restricted, and a restored reply usually ends up in logs, dashboards or transcripts.
GUARDED_ENTITIES = frozenset({"IN_AADHAAR"})


def mask_aadhaar(value: str) -> str:
    """UIDAI's masked form: the first eight digits hidden, the last four shown."""
    digits = "".join(ch for ch in value if "0" <= ch <= "9")
    return f"XXXX XXXX {digits[-4:]}" if len(digits) >= 4 else "XXXX XXXX XXXX"


def parse_template(template: str) -> tuple[str, str, str]:
    """Split ``<{ENTITY}_{n}>`` into the text before, between and after the two fields."""
    if template.count("{ENTITY}") != 1 or template.count("{n}") != 1:
        raise ValueError("placeholder template needs exactly one {ENTITY} and one {n}")
    i, j = template.index("{ENTITY}"), template.index("{n}")
    if i > j:
        raise ValueError("{ENTITY} must come before {n} in the placeholder template")
    return template[:i], template[i + 8 : j], template[j + 3 :]


def canonical(entity: str, value: str) -> str:
    """Key under which two spellings of the same value share one placeholder."""
    if entity in ("PHONE_NUMBER", "US_PHONE", "IN_PHONE"):
        digits = "".join(ch for ch in value if ch.isdigit())
        # strip the country code or trunk prefix: the last ten digits identify an IN or US number
        return digits[-10:] if len(digits) > 10 and entity != "PHONE_NUMBER" else digits.lstrip("0")
    if entity in ("PERSON", "ADDRESS"):
        return " ".join(value.casefold().split())
    if entity == "EMAIL_ADDRESS":
        return value.casefold()
    return re.sub(r"[\s\-./]", "", value).upper()


class Vault:
    """Remembers which placeholder stands for which value.

    The same canonical value always gets the same placeholder within a vault, so
    "98765 43210" and "+91 9876543210" share one token. ``restore`` returns the first
    spelling that was seen.

    **Aadhaar is restored masked by default.** For ``IN_AADHAAR``, ``restore`` puts back
    ``XXXX XXXX 1234`` and ``to_json`` writes the masked form, so a full number is neither
    shown nor saved. Pass ``reveal=("IN_AADHAAR",)`` to restore the full number (anything
    that then logs or stores the restored text holds full Aadhaar numbers) and
    ``allow_full_aadhaar=True`` to ``to_json`` to save it. Python cannot reliably wipe a
    string from memory, so the vault holds the full number for as long as it lives.

    A vault is safe to share between threads (every read and write takes a lock), but it
    belongs to one conversation: make one per request or per chat.

    Placeholder look-alikes that were already in the text before redaction (a user who
    types ``<EMAIL_ADDRESS_1>``) are *reserved*: the vault never issues those exact
    placeholders, so ``restore`` cannot confuse the user's literal text with a real value.
    """

    def __init__(self, template: str = DEFAULT_TEMPLATE, *, reveal: Iterable[str] = ()) -> None:
        parse_template(template)
        self.template = template
        self.reveal = frozenset(reveal)
        self._by_key: dict[tuple[str, str], str] = {}
        self._values: dict[str, tuple[str, str]] = {}  # placeholder -> (entity, original)
        self._counts: dict[str, int] = {}
        self._reserved: set[str] = set()
        self._lock = threading.RLock()
        self._rx: tuple[int, re.Pattern[str]] | None = None  # cached by restore.py

    # -- writing and reading

    def reserve(self, placeholder: str) -> None:
        """Never issue this placeholder. Called for look-alikes found in the input text."""
        with self._lock:
            self._reserved.add(placeholder)

    def put(self, entity: str, value: str) -> str:
        key = (entity, canonical(entity, value))
        with self._lock:
            found = self._by_key.get(key)
            if found is not None:
                return found
            n = self._counts.get(entity, 0)
            while True:
                n += 1
                placeholder = self.template.format(ENTITY=entity, n=n)
                if placeholder not in self._reserved:
                    break
            self._counts[entity] = n
            self._by_key[key] = placeholder
            self._values[placeholder] = (entity, value)
            return placeholder

    def get(self, placeholder: str) -> str | None:
        """The stored original value, in full. Use ``restored`` for what a reply should show."""
        item = self._values.get(placeholder)
        return item[1] if item else None

    def restored(self, placeholder: str) -> str | None:
        """What ``restore`` puts back: the original, except guarded entities stay masked."""
        item = self._values.get(placeholder)
        if item is None:
            return None
        entity, value = item
        if entity in GUARDED_ENTITIES and entity not in self.reveal:
            return mask_aadhaar(value)
        return value

    def entity_of(self, placeholder: str) -> str | None:
        item = self._values.get(placeholder)
        return item[0] if item else None

    def placeholders(self) -> list[str]:
        return list(self._values)

    def entities(self) -> set[str]:
        return {e for e, _ in self._values.values()}

    def __len__(self) -> int:
        return len(self._values)

    def __contains__(self, placeholder: object) -> bool:
        return placeholder in self._values

    def __iter__(self) -> Iterator[str]:
        return iter(self._values)

    def __repr__(self) -> str:  # never show values
        return f"Vault({len(self)} placeholders)"

    # -- serialisation

    @staticmethod
    def generate_key() -> str:
        """A new encryption key for ``to_json(key=...)``. Needs the ``crypt`` extra."""
        return str(_fernet_module().Fernet.generate_key().decode())

    def to_dict(self, *, allow_full_aadhaar: bool = False) -> dict[str, Any]:
        with self._lock:
            return self._to_dict_locked(allow_full_aadhaar)

    def _to_dict_locked(self, allow_full: bool) -> dict[str, Any]:
        entries = []
        by_placeholder = {p: k for k, p in self._by_key.items()}
        for placeholder, (entity, value) in self._values.items():
            key = by_placeholder[placeholder][1]
            if entity in GUARDED_ENTITIES and not allow_full:
                # the dedupe key is the full number too, so it is replaced as well
                value, key = mask_aadhaar(value), "masked:" + mask_aadhaar(value)[-4:]
            entries.append({"placeholder": placeholder, "entity": entity, "value": value, "key": key})
        return {
            "version": _VERSION,
            "template": self.template,
            "entries": entries,
            "reserved": sorted(self._reserved),
        }

    def to_json(self, key: str | bytes | None = None, *, allow_full_aadhaar: bool = False) -> str:
        """Serialise the vault. With ``key`` the output is an encrypted token.

        Aadhaar numbers are written masked unless ``allow_full_aadhaar=True``.
        """
        payload = json.dumps(
            self.to_dict(allow_full_aadhaar=allow_full_aadhaar), ensure_ascii=False, separators=(",", ":")
        )
        if key is None:
            return payload
        fernet = _fernet_module().Fernet(key)
        return str(fernet.encrypt(payload.encode()).decode())

    @classmethod
    def from_dict(cls, data: dict[str, Any], *, reveal: Iterable[str] = ()) -> Vault:
        if data.get("version") != _VERSION:
            raise ValueError(f"unsupported vault version {data.get('version')!r}")
        vault = cls(data["template"], reveal=reveal)
        vault._reserved = set(data.get("reserved", []))
        for item in data["entries"]:
            entity, placeholder = item["entity"], item["placeholder"]
            vault._by_key[(entity, item["key"])] = placeholder
            vault._values[placeholder] = (entity, item["value"])
            n = int(re.findall(r"\d+", placeholder[len(parse_template(vault.template)[0]) :])[-1])
            vault._counts[entity] = max(vault._counts.get(entity, 0), n)
        return vault

    @classmethod
    def from_json(cls, data: str, key: str | bytes | None = None, *, reveal: Iterable[str] = ()) -> Vault:
        if key is not None:
            fernet = _fernet_module()
            try:
                data = fernet.Fernet(key).decrypt(data.encode()).decode()
            except fernet.InvalidToken as exc:
                raise ValueError("wrong key or corrupted vault") from exc
        elif not data.lstrip().startswith("{"):
            raise ValueError("this vault looks encrypted; pass key=...")
        return cls.from_dict(json.loads(data), reveal=reveal)


def _fernet_module() -> Any:
    try:
        from cryptography import fernet
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise ImportError("vault encryption needs the 'crypt' extra: pip install 'inkout[crypt]'") from exc
    return fernet
