import sys
import os
import shutil
import time
import exifread
import requests
from pathlib import Path

SUPPORTED_EXTENSIONS = {".jpg", ".JPG", ".RAF", ".png", ".PNG"}

def rational_to_float(r):
    if r.den == 0:
        return 0.0
    return r.num / r.den

def gps_to_decimal(values, ref):
    d = rational_to_float(values[0])
    m = rational_to_float(values[1])
    s = rational_to_float(values[2])
    dd = d + m / 60 + s / 3600
    if ref in ("S", "W"):
        dd = -dd
    return dd

def get_gps(filepath):
    with open(filepath, "rb") as f:
        tags = exifread.process_file(f, details=False)

    lat_tag = tags.get("GPS GPSLatitude")
    lat_ref = tags.get("GPS GPSLatitudeRef")
    lon_tag = tags.get("GPS GPSLongitude")
    lon_ref = tags.get("GPS GPSLongitudeRef")

    if not all([lat_tag, lat_ref, lon_tag, lon_ref]):
        return None, None

    lat = gps_to_decimal(lat_tag.values, str(lat_ref))
    lon = gps_to_decimal(lon_tag.values, str(lon_ref))
    return lat, lon

def get_place_name(lat, lon):
    try:
        url = "https://nominatim.openstreetmap.org/reverse"
        params = {
            "lat": lat,
            "lon": lon,
            "format": "json",
            "zoom": 14,
            "accept-language": "no",
        }
        headers = {"User-Agent": "gps-rename-script/1.0 (privat bruk)"}
        r = requests.get(url, params=params, headers=headers, timeout=10)
        r.raise_for_status()
        addr = r.json().get("address", {})
        place = (
            addr.get("farm")
            or addr.get("hamlet")
            or addr.get("suburb")
            or addr.get("neighbourhood")
            or addr.get("village")
            or addr.get("town")
            or addr.get("city")
            or addr.get("municipality")
            or addr.get("county")
            or ""
        )
        return place
    except Exception as e:
        print(f"  [advarsel] Stedsnavn-oppslag feilet: {e}")
        return ""

def sanitize(name):
    return "".join(c if c.isalnum() or c in "æøåÆØÅ-" else "_" for c in name)

def format_coord(value, pos_char, neg_char):
    ref = pos_char if value >= 0 else neg_char
    return f"{abs(value):.5f}{ref}"

def main():
    if len(sys.argv) < 2:
        print("Bruk: python rename_gps.py /sti/til/mappe")
        sys.exit(1)

    source_dir = Path(sys.argv[1]).resolve()
    if not source_dir.is_dir():
        print(f"Feil: '{source_dir}' er ikke en mappe.")
        sys.exit(1)

    output_dir = source_dir / "renamed"
    output_dir.mkdir(exist_ok=True)

    files = [f for f in source_dir.iterdir() if f.suffix in SUPPORTED_EXTENSIONS]

    if not files:
        print("Ingen støttede bildefiler funnet.")
        sys.exit(0)

    print(f"\nFant {len(files)} fil(er) i {source_dir}")
    print(f"Resultater lagres i: {output_dir}\n")
    print("-" * 60)

    ok = 0
    skipped = 0

    for filepath in sorted(files):
        print(f"Behandler: {filepath.name}")

        lat, lon = get_gps(filepath)

        if lat is None:
            dest = output_dir / filepath.name
            if dest.exists():
                print("  [ingen GPS] Finnes allerede, hopper over\n")
                skipped += 1
            else:
                shutil.copy2(filepath, dest)
                print("  [ingen GPS] Kopiert uendret\n")
                skipped += 1
            continue

        lat_str = format_coord(lat, "N", "S")
        lon_str = format_coord(lon, "E", "W")
        print(f"  Koordinater: {lat_str}, {lon_str}")

        place = get_place_name(lat, lon)
        time.sleep(1.1)

        stem = filepath.stem
        suffix = filepath.suffix.lower()

        if place:
            place_safe = sanitize(place)
            new_name = f"{stem}_{lat_str}_{lon_str}_{place_safe}{suffix}"
            print(f"  Stedsnavn:   {place}")
        else:
            new_name = f"{stem}_{lat_str}_{lon_str}{suffix}"

        dest = output_dir / new_name

        if dest.exists():
            print(f"  [hopper over] Finnes allerede: {new_name}\n")
            skipped += 1
            continue

        shutil.copy2(filepath, dest)
        print(f"  Lagret som:  {new_name}\n")
        ok += 1

    print("-" * 60)
    print(f"Ferdig: {ok} omdøpt, {skipped} hoppet over.")

if __name__ == "__main__":
    main()
