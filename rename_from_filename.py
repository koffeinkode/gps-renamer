import sys
import re
import shutil
import time
import requests
from pathlib import Path

COORD_PATTERN = re.compile(
    r"(\d+),(\d+)[°\s]*N[,\s]+(\d+),(\d+)[°\s]*[ØE]",
    re.IGNORECASE
)

def parse_coords_from_name(name):
    m = COORD_PATTERN.search(name)
    if not m:
        return None, None
    lat = float(m.group(1)) + float("0." + m.group(2))
    lon = float(m.group(3)) + float("0." + m.group(4))
    return lat, lon

def get_place_name(lat, lon):
    try:
        url = "https://nominatim.openstreetmap.org/reverse"
        params = {"lat": lat, "lon": lon, "format": "json", "zoom": 14, "accept-language": "no"}
        headers = {"User-Agent": "gps-rename-script/1.0 (privat bruk)"}
        r = requests.get(url, params=params, headers=headers, timeout=10)
        r.raise_for_status()
        addr = r.json().get("address", {})
        return (
            addr.get("farm") or addr.get("hamlet") or addr.get("suburb")
            or addr.get("neighbourhood") or addr.get("village")
            or addr.get("town") or addr.get("city")
            or addr.get("municipality") or addr.get("county") or ""
        )
    except Exception as e:
        print(f"  [advarsel] Stedsnavn feilet: {e}")
        return ""

def sanitize(name):
    return "".join(c if c.isalnum() or c in "æøåÆØÅ-" else "_" for c in name)

def format_coord(value, pos, neg):
    return f"{abs(value):.5f}{pos if value >= 0 else neg}"

def clean_stem(stem):
    return COORD_PATTERN.sub("", stem).rstrip("_,. ")

def main():
    if len(sys.argv) < 2:
        print("Bruk: python rename_from_filename.py /sti/til/mappe")
        sys.exit(1)

    source_dir = Path(sys.argv[1]).resolve()
    output_dir = source_dir / "renamed"
    output_dir.mkdir(exist_ok=True)

    files = [f for f in source_dir.iterdir()
             if f.suffix.lower() in {".jpg", ".jpeg", ".png", ".raf"} and f.is_file()]

    print(f"\nFant {len(files)} fil(er) i {source_dir}")
    print(f"Resultater lagres i: {output_dir}\n")
    print("-" * 60)

    ok = skipped = 0

    for filepath in sorted(files):
        print(f"Behandler: {filepath.name}")

        lat, lon = parse_coords_from_name(filepath.name)

        if lat is None:
            print("  [hopper over] Ingen koordinater i filnavnet\n")
            skipped += 1
            continue

        lat_str = format_coord(lat, "N", "S")
        lon_str = format_coord(lon, "E", "W")
        print(f"  Koordinater: {lat_str}, {lon_str}")

        place = get_place_name(lat, lon)
        time.sleep(1.1)

        stem = clean_stem(filepath.stem)
        suffix = filepath.suffix.lower()

        if place:
            new_name = f"{stem}_{lat_str}_{lon_str}_{sanitize(place)}{suffix}"
            print(f"  Stedsnavn:   {place}")
        else:
            new_name = f"{stem}_{lat_str}_{lon_str}{suffix}"

        dest = output_dir / new_name
        shutil.copy2(filepath, dest)
        print(f"  Lagret som:  {new_name}\n")
        ok += 1

    print("-" * 60)
    print(f"Ferdig: {ok} omdøpt, {skipped} hoppet over.")

if __name__ == "__main__":
    main()
