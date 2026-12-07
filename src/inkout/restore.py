"""Putting real values back in the model's reply, including streamed replies."""

from __future__ import annotations

import json
import re
from collections.abc import AsyncIterable, AsyncIterator, Iterable, Iterator
from typing import Any

from inkout.vault import Vault, parse_template


def _is_word(ch: str) -> bool:
    """Matches the regex's [A-Za-z0-9_]: accented letters do not count as word characters."""
    return ch.isascii() and (ch.isalnum() or ch == "_")


_OPEN = "<[({"
_CLOSE = ">])}"


def placeholder_pattern(template: str, entities: Iterable[str]) -> re.Pattern[str] | None:
    """Regex that finds placeholders, tolerating case changes, extra spaces, other brackets
    and dropped brackets ("IN_PAN_1"). It only ever matches the given entity names."""
    names = sorted(set(entities), key=len, reverse=True)
    if not names:
        return None
    pre, sep, post = parse_template(template)
    alt = "|".join(re.escape(e) for e in names)
    sep_re = r"[ _\-]?" if sep == "_" else re.escape(sep)
    pre_alt = re.escape(pre) + "|" if pre else ""
    post_alt = re.escape(post) + "|" if post else ""
    return re.compile(
        rf"(?:(?:{pre_alt}[<\[({{])[ \t]*)?(?<![A-Za-z0-9_])({alt}){sep_re}([1-9]\d*)"
        rf"(?:[ \t]*(?:{post_alt}[>\])}}])|(?![A-Za-z0-9_]))",
        re.IGNORECASE,
    )


def _pattern(vault: Vault) -> re.Pattern[str] | None:
    cached = vault._rx
    if cached is not None and cached[0] == len(vault):
        return cached[1]
    pattern = placeholder_pattern(vault.template, vault.entities())
    if pattern is not None:
        vault._rx = (len(vault), pattern)
    return pattern


def restore(text: str, vault: Vault, *, json_escape: bool = False) -> str:
    """Replace placeholders in ``text`` with the vault's values.

    Placeholders that are not in the vault are left untouched. With ``json_escape`` the
    values are escaped for use inside a JSON string (tool-call arguments).
    """
    pattern = _pattern(vault)
    if pattern is None:
        return text

    def swap(m: re.Match[str]) -> str:
        key = vault.template.format(ENTITY=m.group(1).upper(), n=int(m.group(2)))
        value = vault.restored(key)
        if value is None:
            return m.group(0)
        return json.dumps(value, ensure_ascii=False)[1:-1] if json_escape else value

    return pattern.sub(swap, text)


def restore_json(obj: Any, vault: Vault) -> Any:
    """Restore every string inside a JSON-like structure."""
    if isinstance(obj, str):
        return restore(obj, vault)
    if isinstance(obj, list):
        return [restore_json(x, vault) for x in obj]
    if isinstance(obj, dict):
        return {k: restore_json(x, vault) for k, x in obj.items()}
    return obj


class StreamRestorer:
    """Restores placeholders in a stream of text chunks.

    A chunk that ends inside a possible placeholder (for example after ``<IN_``) is held
    back until the placeholder is complete or clearly is not one. Call ``flush`` at the end.
    """

    def __init__(self, vault: Vault, *, json_escape: bool = False) -> None:
        self.vault = vault
        self.json_escape = json_escape
        self._buf = ""
        self._prev_word = False  # was the character just before the buffer a word character?
        pre, _, post = parse_template(vault.template)
        self._pre = pre
        self._post = post
        self._cores = [p[len(pre) : len(p) - len(post)].upper() for p in vault.placeholders()]
        self._window = max((len(p) for p in vault.placeholders()), default=0) + 8

    def feed(self, chunk: str) -> str:
        if not self._cores:
            return chunk
        self._buf += chunk
        hold = self._hold_index(self._buf)
        ready, self._buf = self._buf[:hold], self._buf[hold:]
        return self._restore_ready(ready)

    def flush(self) -> str:
        ready, self._buf = self._buf, ""
        return self._restore_ready(ready)

    def _restore_ready(self, ready: str) -> str:
        if not ready:
            return ""
        # The marker lets the regex see what came before this piece, so "wordIN_PAN_1" is
        # judged the same way whether or not the stream was split after "word".
        marker = "x" if self._prev_word else " "
        out = restore(marker + ready, self.vault, json_escape=self.json_escape)[1:]
        self._prev_word = _is_word(ready[-1])
        return out

    # -- internals

    def _hold_index(self, buf: str) -> int:
        n = len(buf)
        for i in range(max(0, n - self._window), n):
            if self._is_partial(buf, i):
                return i
        return n

    def _is_partial(self, buf: str, i: int) -> bool:
        tail = buf[i:]
        opened = False
        k = 0
        if self._pre and (tail.startswith(self._pre) or self._pre.startswith(tail)):
            if self._pre.startswith(tail) and len(tail) < len(self._pre):
                return True
            opened, k = True, len(self._pre)
        elif tail[0] in _OPEN:
            opened, k = True, 1
        before_is_word = self._prev_word if i == 0 else _is_word(buf[i - 1])
        if not opened and before_is_word:
            return False
        while k < len(tail) and tail[k] in " \t":
            k += 1
        rest = tail[k:].upper()
        if not rest:
            return opened
        for core in self._cores:
            if core.startswith(rest):
                return True
            if rest.startswith(core):
                remainder = rest[len(core) :]
                if remainder.strip(" \t") == "":
                    return True
        return False


def restore_stream(stream: Iterable[str], vault: Vault, *, json_escape: bool = False) -> Iterator[str]:
    restorer = StreamRestorer(vault, json_escape=json_escape)
    for chunk in stream:
        out = restorer.feed(chunk)
        if out:
            yield out
    tail = restorer.flush()
    if tail:
        yield tail


async def restore_astream(
    stream: AsyncIterable[str], vault: Vault, *, json_escape: bool = False
) -> AsyncIterator[str]:
    restorer = StreamRestorer(vault, json_escape=json_escape)
    async for chunk in stream:
        out = restorer.feed(chunk)
        if out:
            yield out
    tail = restorer.flush()
    if tail:
        yield tail
