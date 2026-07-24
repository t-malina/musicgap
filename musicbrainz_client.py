#!/usr/bin/env python3
"""MusicBrainz API logic for musicgap."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Sequence

import musicbrainzngs as mb

from library import normalize_album_name


def init_musicbrainz() -> None:
    """Initialize the musicbrainzngs library with required settings."""
    mb.set_useragent("musicgap", "1.0", "https://github.com/t-malina/musicgap")
    print("✓ MusicBrainz API initialized successfully")


def _artist_results_file(library_folder: Path) -> Path:
    return library_folder / ".musicgap.json"


def _load_identified_artists(library_folder: Path) -> dict[str, object]:
    """Load existing identified artists data from the library cache."""
    file_path = _artist_results_file(library_folder)
    if not file_path.exists():
        return {"version": "0.1", "identified_artists": {}}

    try:
        with file_path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return {"version": "0.1", "identified_artists": {}}

    if not isinstance(data, dict):
        return {"version": "0.1", "identified_artists": {}}

    version = data.get("version", "0.1")
    identified_artists = data.get("identified_artists", {})
    if not isinstance(identified_artists, dict):
        identified_artists = {}

    return {"version": version, "identified_artists": identified_artists}


def _save_identified_artists(library_folder: Path, identified_artists: dict[str, str]) -> None:
    """Save identified artists data to the library cache."""
    file_path = _artist_results_file(library_folder)
    payload = {
        "version": "0.1",
        "identified_artists": identified_artists,
    }
    with file_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)


def _release_date_key(date: str) -> tuple[int, int, int] | None:
    """Convert a MusicBrainz release date string to a sortable tuple."""
    if not isinstance(date, str) or not date:
        return None

    match = re.match(r"^(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?$", date)
    if not match:
        return None

    year = int(match.group(1))
    month = int(match.group(2) or "0")
    day = int(match.group(3) or "0")
    return (year, month, day)


def _artist_name_matches(candidate: dict[str, object], artist_name: str) -> bool:
    """Return True when the MusicBrainz candidate looks like the requested artist."""
    normalized_artist_name = normalize_album_name(artist_name)
    candidate_names = [str(candidate.get("name", ""))]

    aliases = candidate.get("alias-list", [])
    if isinstance(aliases, list):
        candidate_names.extend(
            str(alias.get("alias", ""))
            for alias in aliases
            if isinstance(alias, dict) and alias.get("alias")
        )

    return any(
        normalized_artist_name in normalize_album_name(name)
        or normalize_album_name(name) in normalized_artist_name
        or normalize_album_name(name) == normalized_artist_name
        for name in candidate_names
        if name
    )


def _should_ignore_album(album_name: str) -> bool:
    """Return True for album titles that should not be used for matching."""
    normalized_name = normalize_album_name(album_name)
    ignored_terms = ("greatest hits", "live", "gold", "love songs")
    return any(term in normalized_name for term in ignored_terms)


def identify_artists(
    artists_with_albums: dict[str, list[str]],
    library_folder: Path,
) -> dict[str, str]:
    """Identify matching MusicBrainz artists and return their MBIDs."""
    existing_data = _load_identified_artists(library_folder)
    existing_artists = {
        str(artist_name): str(artist_id)
        for artist_name, artist_id in existing_data.get("identified_artists", {}).items()
        if isinstance(artist_name, str) and isinstance(artist_id, str)
    }

    identified_artists: dict[str, str] = dict(existing_artists)

    for artist_name, local_albums in artists_with_albums.items():
        cleaned_artist_name = artist_name.strip()
        if not cleaned_artist_name:
            continue

        if artist_name in identified_artists:
            continue

        try:
            search_result = mb.search_artists(artist=cleaned_artist_name, limit=10)
        except (mb.NetworkError, mb.ResponseError, Exception) as e:
            print(f"Error searching MusicBrainz for '{cleaned_artist_name}': {type(e).__name__}: {e}")
            continue

        artist_candidates = search_result.get("artist-list", [])
        if not artist_candidates:
            print(f"No candidates found for artist: '{cleaned_artist_name}'")
            continue

        matchable_albums = [
            local_album for local_album in local_albums if local_album and not _should_ignore_album(local_album)
        ]
        if not matchable_albums:
            print(f"No matchable local albums for artist '{cleaned_artist_name}' (all local titles empty or ignored)")
            continue

        # Collect per-candidate diagnostics to provide an explanatory log if identification fails
        candidate_diagnostics: list[dict[str, object]] = []

        for candidate in artist_candidates:
            candidate_name = str(candidate.get("name", ""))
            cand_reasons: list[str] = []

            if not _artist_name_matches(candidate, cleaned_artist_name):
                cand_reasons.append("name does not match search term")
                candidate_diagnostics.append({"name": candidate_name, "id": candidate.get("id"), "reasons": cand_reasons})
                continue

            artist_id = candidate.get("id")
            if not artist_id:
                cand_reasons.append("no MBID in candidate")
                candidate_diagnostics.append({"name": candidate_name, "id": None, "reasons": cand_reasons})
                continue

            try:
                artist_data = mb.get_artist_by_id(artist_id, includes=["release-groups"])
            except (mb.NetworkError, mb.ResponseError, Exception) as e:
                cand_reasons.append(f"error fetching artist details (MBID={artist_id}): {type(e).__name__}: {e}")
                candidate_diagnostics.append({"name": candidate_name, "id": artist_id, "reasons": cand_reasons})
                continue

            release_groups = artist_data.get("artist", {}).get("release-group-list", [])
            if not release_groups:
                cand_reasons.append("no release groups for this candidate")
                candidate_diagnostics.append({"name": candidate_name, "id": artist_id, "reasons": cand_reasons})
                continue

            release_group_titles = [
                release_group.get("title", "")
                for release_group in release_groups
                if release_group.get("title")
            ]

            normalized_release_group_titles = {
                normalize_album_name(title) for title in release_group_titles
            }

            matches = sum(
                1
                for local_album in matchable_albums
                if normalize_album_name(local_album) in normalized_release_group_titles
            )

            # TODO: Consider matching even with 1 matching title
            if len(matchable_albums) < 3:
                is_match = matches == len(matchable_albums)
            else:
                is_match = matches >= 3

            if not is_match:
                cand_reasons.append(f"insufficient matches: {matches} of {len(matchable_albums)}")
                candidate_diagnostics.append({"name": candidate_name, "id": artist_id, "reasons": cand_reasons, "matches": matches})
                continue

            # Successful identification
            identified_artists[artist_name] = artist_id
            break

        # If no candidate matched, print diagnostics explaining why
        if artist_name not in identified_artists:
            print(f"Artist '{cleaned_artist_name}' could not be identified. Reasons:")
            for diag in candidate_diagnostics:
                cid = diag.get("id") or "N/A"
                name = diag.get("name") or "(no name)"
                reasons = diag.get("reasons", [])
                joined = "; ".join(str(r) for r in reasons) if reasons else "no details"
                print(f" - Candidate: {name} (MBID: {cid}) -> {joined}")

    _save_identified_artists(library_folder, identified_artists)
    return identified_artists


def fetch_missing_releases(
    artists_with_albums: dict[str, list[str]],
    identified_artists: dict[str, str],
    *,
    studio_only: bool = False,
    recent_only: bool = False,
) -> list[dict[str, object]]:
    """Fetch likely missing releases for the identified artists."""
    if not artists_with_albums or not identified_artists:
        return []

    missing: list[dict[str, object]] = []

    for artist_name, mbid in identified_artists.items():
        local_albums = artists_with_albums.get(artist_name, [])
        normalized_local = {normalize_album_name(a) for a in local_albums if a}

        try:
            if studio_only:
                artist_data = mb.get_artist_by_id(mbid, includes=["release-groups"], release_type=["album"])
                release_groups = artist_data.get("artist", {}).get("release-group-list", [])
            else:
                release_groups = []
                offset = 0
                while True:
                    response = mb.browse_release_groups(
                        artist=mbid,
                        limit=100,
                        offset=offset,
                    )
                    page = response.get("release-group-list", [])
                    if not isinstance(page, list) or not page:
                        break

                    release_groups.extend(page)
                    count = response.get("release-group-count")
                    if not isinstance(count, int) or offset + len(page) >= count:
                        break

                    offset += len(page)
        except (mb.NetworkError, mb.ResponseError, Exception):
            continue

        # TODO: There seems to be a bug here when using -s and -r and only having a single as release --> all albums are shown, not just those more recent than the single
        latest_local_release_date = None
        if recent_only and normalized_local:
            local_release_dates: list[tuple[int, int, int]] = []
            for rg in release_groups:
                title = rg.get("title", "").strip()
                if not title:
                    continue
                if normalize_album_name(title) not in normalized_local:
                    continue
                release_date_key = _release_date_key(str(rg.get("first-release-date", "")))
                if release_date_key is not None:
                    local_release_dates.append(release_date_key)

            if local_release_dates:
                latest_local_release_date = max(local_release_dates)

        if not isinstance(release_groups, list):
            continue

        for rg in release_groups:
            title = rg.get("title", "").strip()
            if not title:
                continue

            normalized_title = normalize_album_name(title)
            if normalized_title in normalized_local:
                continue

            primary_type = rg.get("primary-type") or rg.get("type") or "Unknown"
            secondary_type = rg.get("secondary-type")
            if not secondary_type:
                secondary_type = rg.get("secondary-type-list")
            if isinstance(secondary_type, list):
                secondary_type = ", ".join(str(item) for item in secondary_type if item)
            elif secondary_type is None:
                secondary_type = ""

            if studio_only and (primary_type.lower() != "album" or secondary_type):
                continue

            first_release_date = rg.get("first-release-date", "")
            release_date_key = _release_date_key(str(first_release_date))
            if recent_only and latest_local_release_date is not None:
                if release_date_key is None or release_date_key <= latest_local_release_date:
                    continue

            year = ""
            if isinstance(first_release_date, str) and len(first_release_date) >= 4:
                year = first_release_date[:4]

            display_title = title
            if year:
                display_title = f"{year} - {title}"

            missing.append(
                {
                    "artist": artist_name,
                    "title": display_title,
                    "date": first_release_date,
                    "type": primary_type,
                    "secondary_type": secondary_type,
                }
            )

    def _sort_key(item: dict[str, object]) -> tuple:
        date_key = _release_date_key(str(item.get("date", "")))
        if date_key is not None:
            return (date_key, item.get("artist", ""), item.get("title", ""))
        return ((9999, 99, 99), item.get("artist", ""), item.get("title", ""))

    missing.sort(key=_sort_key)
    return missing
