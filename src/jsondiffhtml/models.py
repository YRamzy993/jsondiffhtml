"""Pure-data result models for diffs. No rendering logic here."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class AddedObj:
    src_path: str
    src_path_line_number: int | None
    dst_path: str
    dst_path_line_number: int | None
    value: Any
    readable_id_value: str | None = None

    def __str__(self) -> str:
        return (
            f"src path: {self.src_path}, dst path: {self.dst_path}, "
            f"value: {self.value}, readable value: {self.readable_id_value}"
        )


@dataclass(frozen=True)
class RemovedObj:
    src_path: str
    src_path_line_number: int | None
    dst_path: str
    dst_path_line_number: int | None
    value: Any
    readable_id_value: str | None = None

    def __str__(self) -> str:
        return (
            f"src path: {self.src_path}, dst path: {self.dst_path}, "
            f"value: {self.value}, readable value: {self.readable_id_value}"
        )


@dataclass(frozen=True)
class ChangedObj:
    src_path: str
    src_path_line_number: int | None
    dst_path: str
    dst_path_line_number: int | None
    old_value: Any
    new_value: Any
    readable_id_value: str | None = None

    def __str__(self) -> str:
        return (
            f"src path: {self.src_path}, old value: {self.old_value}, "
            f"dst path: {self.dst_path}, new value: {self.new_value}, "
            f"readable value: {self.readable_id_value}"
        )
