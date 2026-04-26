"""Core JSON diff engine. No third-party dependencies."""
from __future__ import annotations

import json
import logging
import re
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .line_mapper import JsonPathLineNumberMapper
from .models import AddedObj, ChangedObj, RemovedObj

logger = logging.getLogger(__name__)

_LIST_INDEX_RE = re.compile(r"\[(\d+)\]")
_MISSING = object()  # sentinel distinct from JSON's null


def _strip_list_indices(path: str) -> str:
    """Return ``path`` with all ``[<int>]`` segments removed."""
    return _LIST_INDEX_RE.sub("", path)


def _fingerprint(obj: Any) -> str:
    """Canonical string fingerprint of any JSON-compatible value.

    Sorted keys make the fingerprint stable for structurally equal dicts; ensure_ascii=False
    keeps it compact for unicode values. Used to pair identical items in unordered lists.
    """
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


class ListIdentifier:
    """Declare an identifier-based matching strategy for a list of objects.

    Args:
        parent_path: The JSON path of the list's parent (without ``[<int>]`` indices),
            e.g. ``"root['users']"``.
        id_key_name: The dict key within each item used as a stable identity.
        get_identifier_value_func: Optional callable returning a human-readable label
            for the item. If omitted, the key name itself is used.
    """

    def __init__(
        self,
        parent_path: str,
        id_key_name: str,
        get_identifier_value_func: Callable[[Any], str] | None = None,
    ) -> None:
        self.parent_path = parent_path
        self.id_key_name = id_key_name
        self.get_identifier_value_func = get_identifier_value_func

    def get_readable_format(self, root_obj: Any) -> str:
        if self.get_identifier_value_func is None:
            return self.id_key_name
        return self.get_identifier_value_func(root_obj)


class JsonDiff:
    """Compute the deep diff between two JSON-compatible Python objects.

    After construction, inspect ``objects_added``, ``objects_removed`` and
    ``objects_changed`` for the results. The diff is computed eagerly in ``__init__``.

    Example::

        diff = JsonDiff({"a": 1}, {"a": 2})
        # diff.objects_changed -> [ChangedObj(src_path="root['a']", old_value=1, new_value=2, ...)]
    """

    def __init__(
        self,
        json_obj1: Any,
        json_obj2: Any,
        identifiers_list: list[ListIdentifier] | None = None,
        included_paths: list[str] | None = None,
        excluded_paths: list[str] | None = None,
    ) -> None:
        self.json_obj1 = json_obj1
        self.json_obj2 = json_obj2
        self.obj1_path_line_number_mapper = JsonPathLineNumberMapper(json_obj1)
        self.obj2_path_line_number_mapper = JsonPathLineNumberMapper(json_obj2)

        if identifiers_list and all(isinstance(x, ListIdentifier) for x in identifiers_list):
            self.identifiers_list = identifiers_list
        else:
            self.identifiers_list = []

        self.included_paths: list[str] = included_paths or []
        self.excluded_paths: list[str] = excluded_paths or []

        self.objects_added: list[AddedObj] = []
        self.objects_removed: list[RemovedObj] = []
        self.objects_changed: list[ChangedObj] = []

        self._diff(json_obj1, json_obj2)

    @classmethod
    def from_files(
        cls,
        path_a: str | Path,
        path_b: str | Path,
        **kwargs: Any,
    ) -> JsonDiff:
        """Load both JSON files from disk and construct a JsonDiff."""
        with open(path_a, encoding="utf-8") as f:
            a = json.load(f)
        with open(path_b, encoding="utf-8") as f:
            b = json.load(f)
        return cls(a, b, **kwargs)

    def _diff(
        self,
        obj1: Any,
        obj2: Any,
        src_path: str = "root",
        dst_path: str = "root",
        identifier_readable_format: str | None = None,
    ) -> None:
        if isinstance(obj1, dict) and isinstance(obj2, dict):
            self._dict_diff(obj1, obj2, src_path, dst_path, identifier_readable_format)
        elif isinstance(obj1, list) and isinstance(obj2, list):
            self._list_diff(obj1, obj2, src_path, dst_path, identifier_readable_format)
        elif obj1 != obj2 and self.check_obj_diff_status(src_path):
            self.objects_changed.append(
                ChangedObj(
                    src_path=src_path,
                    dst_path=dst_path,
                    old_value=obj1,
                    new_value=obj2,
                    src_path_line_number=self.obj1_path_line_number_mapper.get_line_number(src_path),
                    dst_path_line_number=self.obj2_path_line_number_mapper.get_line_number(dst_path),
                    readable_id_value=identifier_readable_format,
                )
            )

    def _dict_diff(
        self,
        d1: dict,
        d2: dict,
        src_path: str,
        dst_path: str,
        identifier_readable_format: str | None,
    ) -> None:
        for k1, v1 in d1.items():
            current_src_path = f"{src_path}['{k1}']"
            current_dst_path = f"{dst_path}['{k1}']"
            v2 = d2.get(k1, _MISSING)
            if v2 is _MISSING:
                if self.check_obj_diff_status(current_src_path):
                    self.objects_removed.append(
                        RemovedObj(
                            src_path=current_src_path,
                            dst_path=dst_path,
                            src_path_line_number=self.obj1_path_line_number_mapper.get_line_number(current_src_path),
                            dst_path_line_number=self.obj2_path_line_number_mapper.get_line_number(dst_path),
                            value={k1: v1},
                            readable_id_value=identifier_readable_format,
                        )
                    )
            else:
                self._diff(v1, v2, current_src_path, current_dst_path, identifier_readable_format)

        for k2, v2 in d2.items():
            if k2 in d1:
                continue
            current_dst_path = f"{dst_path}['{k2}']"
            if self.check_obj_diff_status(current_dst_path):
                self.objects_added.append(
                    AddedObj(
                        src_path=src_path,
                        dst_path=current_dst_path,
                        src_path_line_number=self.obj1_path_line_number_mapper.get_line_number(src_path),
                        dst_path_line_number=self.obj2_path_line_number_mapper.get_line_number(current_dst_path),
                        value={k2: v2},
                        readable_id_value=identifier_readable_format,
                    )
                )

    def _list_diff(
        self,
        l1: list,
        l2: list,
        src_path: str,
        dst_path: str,
        identifier_readable_format: str | None,
    ) -> None:
        src_path_no_idx = _strip_list_indices(src_path)
        for identifier_obj in self.identifiers_list:
            if identifier_obj.parent_path == src_path_no_idx:
                self._list_diff_with_id(l1, l2, src_path, dst_path, identifier_obj)
                return
        self._list_diff_without_id(l1, l2, src_path, dst_path, identifier_readable_format)

    def _list_diff_with_id(
        self,
        l1: list,
        l2: list,
        src_path: str,
        dst_path: str,
        identifier_obj: ListIdentifier,
    ) -> None:
        found_id_set: set = set()
        identifier_name = identifier_obj.id_key_name

        for ele1_i, ele1_value in enumerate(l1):
            l1_identifier_value = ele1_value[identifier_name]
            current_src_path = f"{src_path}[{ele1_i}]"
            ele1_found = False
            for ele2_i, ele2_value in enumerate(l2):
                if ele2_value.get(identifier_name) == l1_identifier_value:
                    ele1_found = True
                    found_id_set.add(l1_identifier_value)
                    current_dst_path = f"{dst_path}[{ele2_i}]"
                    self._diff(
                        ele1_value,
                        ele2_value,
                        current_src_path,
                        current_dst_path,
                        identifier_obj.get_readable_format(root_obj=ele1_value),
                    )
                    break

            if not ele1_found and self.check_obj_diff_status(current_src_path):
                self.objects_removed.append(
                    RemovedObj(
                        src_path=current_src_path,
                        dst_path=dst_path,
                        value=ele1_value,
                        src_path_line_number=self.obj1_path_line_number_mapper.get_line_number(current_src_path),
                        dst_path_line_number=self.obj2_path_line_number_mapper.get_line_number(dst_path),
                        readable_id_value=identifier_obj.get_readable_format(root_obj=ele1_value),
                    )
                )

        for ele2_i, ele2_value in enumerate(l2):
            l2_identifier_value = ele2_value[identifier_name]
            current_dst_path = f"{dst_path}[{ele2_i}]"
            if l2_identifier_value not in found_id_set and self.check_obj_diff_status(current_dst_path):
                self.objects_added.append(
                    AddedObj(
                        src_path=src_path,
                        dst_path=current_dst_path,
                        value=ele2_value,
                        src_path_line_number=self.obj1_path_line_number_mapper.get_line_number(src_path),
                        dst_path_line_number=self.obj2_path_line_number_mapper.get_line_number(current_dst_path),
                        readable_id_value=identifier_obj.get_readable_format(root_obj=ele2_value),
                    )
                )

    def _list_diff_without_id(
        self,
        l1: list,
        l2: list,
        src_path: str,
        dst_path: str,
        identifier_readable_format: str | None,
    ) -> None:
        """Compare two lists order-insensitively using canonical JSON fingerprints.

        Replaces the historical DeepDiff(ignore_order=True) call. Identical items on
        both sides are paired up (multiset-style); remaining items are reported as
        plain add/remove. We deliberately do not emit ``values_changed`` pairings for
        "similar-but-not-equal" items — the caller gets add+remove instead, which is
        unambiguous and cheap.
        """
        l1_fps = [_fingerprint(x) for x in l1]
        l2_fps = [_fingerprint(x) for x in l2]

        l2_indices_by_fp: dict[str, list[int]] = defaultdict(list)
        for j, fp in enumerate(l2_fps):
            l2_indices_by_fp[fp].append(j)

        l1_used = [False] * len(l1)
        l2_used = [False] * len(l2)
        l2_cursor: dict[str, int] = defaultdict(int)

        for i, fp in enumerate(l1_fps):
            cursor = l2_cursor[fp]
            matches = l2_indices_by_fp.get(fp, [])
            if cursor < len(matches):
                j = matches[cursor]
                l2_cursor[fp] = cursor + 1
                l1_used[i] = True
                l2_used[j] = True

        for i, used in enumerate(l1_used):
            if used:
                continue
            current_src_path = f"{src_path}[{i}]"
            current_dst_path = f"{dst_path}[{i}]"
            if self.check_obj_diff_status(current_src_path):
                self.objects_removed.append(
                    RemovedObj(
                        src_path=current_src_path,
                        dst_path=current_dst_path,
                        value=l1[i],
                        src_path_line_number=self.obj1_path_line_number_mapper.get_line_number(current_src_path),
                        dst_path_line_number=self.obj2_path_line_number_mapper.get_line_number(current_dst_path),
                        readable_id_value=identifier_readable_format,
                    )
                )

        for j, used in enumerate(l2_used):
            if used:
                continue
            current_src_path = f"{src_path}[{j}]"
            current_dst_path = f"{dst_path}[{j}]"
            if self.check_obj_diff_status(current_dst_path):
                self.objects_added.append(
                    AddedObj(
                        src_path=current_src_path,
                        dst_path=current_dst_path,
                        value=l2[j],
                        src_path_line_number=self.obj1_path_line_number_mapper.get_line_number(current_src_path),
                        dst_path_line_number=self.obj2_path_line_number_mapper.get_line_number(current_dst_path),
                        readable_id_value=identifier_readable_format,
                    )
                )

    def check_obj_diff_status(self, path: str) -> bool:
        """Return True if ``path`` passes the include/exclude filters."""
        trimmed_path = _strip_list_indices(path)
        if not self.included_paths and not self.excluded_paths:
            return True
        if self.included_paths:
            return (
                any(included in trimmed_path for included in self.included_paths)
                and trimmed_path not in self.excluded_paths
            )
        return trimmed_path not in self.excluded_paths

    def __str__(self) -> str:
        return (
            f"Added Objects:\n {[str(obj) for obj in self.objects_added]}\n"
            f"Removed Objects:\n {[str(obj) for obj in self.objects_removed]}\n"
            f"Changed Objects:\n {[str(obj) for obj in self.objects_changed]}"
        )

    def __repr__(self) -> str:
        return (
            f"<JsonDiff changed={len(self.objects_changed)} "
            f"added={len(self.objects_added)} removed={len(self.objects_removed)}>"
        )
