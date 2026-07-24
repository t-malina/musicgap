#!/usr/bin/env python3
"""Local library parsing helpers for musicgap."""

from __future__ import annotations

import re
from pathlib import Path


def _artist_results_file(library_folder: Path) -> Path:
    return library_folder / ".musicgap.json"


def delete_cached_artist_file(library_folder: Path) -> None:
    """Remove the cached artist identification file if it exists."""
    results_file = _artist_results_file(library_folder)
    if results_file.exists():
        results_file.unlink()


def load_local_library(library_folder: Path, reset: bool = False) -> dict[str, list[str]]:
    """Collect artists together with their cleaned album names."""
    if not library_folder.exists():
        raise FileNotFoundError(f"Library folder does not exist: {library_folder}")
    if not library_folder.is_dir():
        raise NotADirectoryError(f"Library folder is not a directory: {library_folder}")

    if reset:
        delete_cached_artist_file(library_folder)

    artists: dict[str, list[str]] = {}
    for artist_name in sorted(
        child.name
        for child in library_folder.iterdir()
        if child.is_dir()
    ):
        cleaned_name = artist_name.strip()
        if not cleaned_name:
            continue

        artist_folder = library_folder / cleaned_name
        if not artist_folder.exists() or not artist_folder.is_dir():
            continue

        albums = sorted(
            _clean_album_name(cleaned_name, child.name)
            for child in artist_folder.iterdir()
            if child.is_dir()
        )
        albums = [album for album in albums if album]
        artists[cleaned_name] = albums

    return dict(sorted(artists.items()))


def _clean_album_name(artist_name: str, album_name: str) -> str:
    """Normalize album folder names by removing noise like years or artist prefixes."""
    cleaned_name = album_name.strip()
    if not cleaned_name:
        return ""

    cleaned_name = re.sub(r"\s*\([^)]*\)", "", cleaned_name).strip()
    cleaned_name = re.sub(r"\s*\[[^\]]*\]", "", cleaned_name).strip()
    cleaned_name = re.sub(
        r"\s*(?:[-–:]\s*)?(?:\(|\[)?(?:special|deluxe|anniversary|expanded|remastered|reissue|limited|collector['’]?s|bonus|tour)\s*(?:edition|version|remaster|reissue)?(?:\)|\])?\s*$",
        "",
        cleaned_name,
        flags=re.IGNORECASE,
    ).strip()
    cleaned_name = re.sub(
        r"^\s*(?:\((?:19|20)\d{2}\)|\[(?:19|20)\d{2}\]|(?:19|20)\d{2})\s*(?:[-–:]\s*)?",
        "",
        cleaned_name,
    ).strip()
    cleaned_name = re.sub(r"^(?:[-–:]\s*)+", "", cleaned_name).strip()

    artist_pattern = re.escape(artist_name.strip())
    cleaned_name = re.sub(
        rf"^{artist_pattern}\s*(?:-|–|:)?\s*",
        "",
        cleaned_name,
        flags=re.IGNORECASE,
    ).strip()

    return cleaned_name


def normalize_album_name(album_name: str) -> str:
    """Normalize album names for matching comparisons."""
    return re.sub(r"\s+", " ", album_name.strip()).casefold()
