import sys
import re
import piexif
from pathlib import Path

COORD_PATTERN = re.compile(r"_(\d+\.\d+)(N|S)_(\d+\.\d+)(E|W)", re.IGNORECASE)

def parse_coords_from_name(name):
    m = COORD_PATTERN.search(name)
    if not m:
        return None, None, None, None
    return float(m.group(1)), m.group(2).upper(), float(m.group(3)), m.group(4).upper()

def dd_to_dms_rational(dd):
    d = int(dd)
    m = int((dd - d) * 60)
    s = round((dd - d - m / 60) * 3600, 6)
    return [(d, 1), (m, 1), (int(s * 1000000), 1000000)]

def write_gps_to_file(filepath, lat, lat_ref, lon, lon_ref):
    gps_ifd = {
        piexif.GPSIFD.GPSLatitudeRef: lat_ref.encode(),
        piexif.GPSIFD.GPSLatitude: dd_to_dms_rational(lat),
        piexif.GPSIFD.GPSLongitudeRef: lon_ref.encode(),
        piexif.GPSIFD.GPSLongitude: dd_to_dms_rational(lon),
    }

    try:
        exif_dict = piexif.load(str(filepath))
    except Exception:
        exif_dict = {"0th": {}, "Exif": {}, "GPS": {}, "1st": {}}

    exif_dict["GPS"] = gps_ifd
    exif_bytes = piexif.dump(exif_dict)
    piexif.insert(exif_bytes, str(filepath))

def main():
    if len(sys.argv) < 2:
        print("Bruk: python write_gps_metadata.py /sti/til/mappe")
        sys.exit(1)

    folder = Path(sys.argv[1]).resolve()
    files = [f for f in folder.iterdir()
             if f.suffix.lower() in {".jpg", ".jpeg"} and f.is_file()]

    print(f"\nFant {len(files)} JPEG-fil(er) i {folder}\n")
    print("-" * 60)

    ok = skipped = 0

    for filepath in sorted(files):
        lat, lat_ref, lon, lon_ref = parse_coords_from_name(filepath.name)

        if lat is None:
            print(f"[hopper over] Ingen koordinater i filnavn: {filepath.name}")
            skipped += 1
            continue

        write_gps_to_file(filepath, lat, lat_ref, lon, lon_ref)
        print(f"[OK] {filepath.name}")
        print(f"     → {lat}{lat_ref}, {lon}{lon_ref}")
        ok += 1

    print("-" * 60)
    print(f"Ferdig: {ok} oppdatert, {skipped} hoppet over.")

if __name__ == "__main__":
    main()
