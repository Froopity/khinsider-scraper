#!/usr/bin/env python3
"""
KHInsider Soundtrack Scraper
Downloads MP3 files from any khinsider album page.

Usage: python scraper.py <album_url>
"""

import os
import sys
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, unquote
import time
from mutagen.mp3 import MP3
from mutagen.id3 import ID3, TRCK

def apply_track_number(filepath, track_num):
    """Apply track number tag to MP3 file if it doesn't have one."""
    try:
        audio = MP3(filepath, ID3=ID3)

        # Check if track number already exists
        if audio.tags is None:
            audio.add_tags()

        # Check if TRCK tag exists
        has_track = False
        if audio.tags is not None:
            has_track = 'TRCK' in audio.tags and audio.tags['TRCK'].text[0]

        if not has_track:
            audio.tags['TRCK'] = TRCK(encoding=3, text=str(track_num))
            audio.save()
            print(f"  Applied track number: {track_num}")
        else:
            print(f"  Track number already exists: {audio.tags['TRCK'].text[0]}")

    except Exception as e:
        print(f"  Error applying track number tag: {e}")

def scrape_album(url):
    """Scrape and download all MP3s from a KHInsider album page."""

    # Extract album name from URL for folder name
    album_name = url.rstrip('/').split('/')[-1]

    # Create download directory
    os.makedirs(album_name, exist_ok=True)
    print(f"Downloading to: {album_name}/")

    # Fetch the album page
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    }

    print(f"Fetching album page: {url}")
    response = requests.get(url, headers=headers)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, 'html.parser')

    # Find all song links from the songlist table only
    song_data = []  # Store tuples of (track_number, song_url)

    table = soup.find('table', id='songlist')
    if not table:
        print("Error: Could not find songlist table")
        return

    # Get links and track numbers from songlist table rows
    rows = table.find('tbody').find_all('tr') if table.find('tbody') else table.find_all('tr')

    for row in rows:
        cells = row.find_all('td')
        if not cells:
            continue

        # First cell typically contains track number
        track_num = None
        if cells[0].get_text(strip=True).isdigit():
            track_num = int(cells[0].get_text(strip=True))

        # Find the song link in this row
        for link in row.find_all('a', href=True):
            href = link['href']
            # Only get song page links (not direct mp3 links or other links)
            if '/game-soundtracks/album/' in href and href.count('/') > 3:
                song_url = urljoin(url, href)
                # Avoid duplicates
                if not any(song_url == s[1] for s in song_data):
                    song_data.append((track_num, song_url))
                break

    print(f"Found {len(song_data)} tracks")

    # Download each song
    for i, (track_num, song_url) in enumerate(song_data, 1):
        try:
            print(f"\n[{i}/{len(song_data)}] Fetching: {song_url.split('/')[-1]}")

            # Get the song page to find the actual MP3 download link
            song_response = requests.get(song_url, headers=headers)
            song_response.raise_for_status()

            song_soup = BeautifulSoup(song_response.text, 'html.parser')

            # Find the MP3 download link
            mp3_link = None

            # Look for direct MP3 links
            for link in song_soup.find_all('a', href=True):
                href = link['href']
                if href.endswith('.mp3'):
                    mp3_link = href
                    break

            if not mp3_link:
                # Look for audio element
                audio = song_soup.find('audio')
                if audio and audio.get('src'):
                    mp3_link = audio['src']

            if not mp3_link:
                print(f"  Could not find MP3 link for {song_url}")
                continue

            # Download the MP3
            filename = unquote(mp3_link.split('/')[-1])
            filepath = os.path.join(album_name, filename)

            # Skip download if already exists, but still check track number
            if os.path.exists(filepath):
                print(f"  Already exists: {filename}")
                if track_num is not None:
                    apply_track_number(filepath, track_num)
                continue

            print(f"  Downloading: {filename}")

            mp3_response = requests.get(mp3_link, headers=headers, stream=True)
            mp3_response.raise_for_status()

            # Write to file
            with open(filepath, 'wb') as f:
                for chunk in mp3_response.iter_content(chunk_size=8192):
                    f.write(chunk)

            print(f"  Saved: {filename}")

            # Apply track number tag if available
            if track_num is not None:
                apply_track_number(filepath, track_num)

            # Be polite to the server
            time.sleep(0.5)

        except Exception as e:
            print(f"  Error downloading {song_url}: {e}")
            continue

    print(f"\nDownload complete! Files saved to: {album_name}/")

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python scraper.py <album_url>")
        print("Example: python scraper.py https://downloads.khinsider.com/game-soundtracks/album/ftl-faster-than-light-soundtrack-2012")
        sys.exit(1)

    url = sys.argv[1]

    if 'khinsider.com' not in url:
        print("Error: Please provide a valid khinsider.com URL")
        sys.exit(1)

    scrape_album(url)
