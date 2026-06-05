"""
extract_models.py
=================
One-time utility to extract best_model.pth from each crop's ZIP archive
into  ml models/<crop>/best_model.pth  for the backend model registry.

Usage:
    python backend/extract_models.py
"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

import os
import sys
import zipfile

# ── Configuration ────────────────────────────────────────────────────────────

# Map: crop key → (zip filename, internal path to best_model.pth)
CROP_ZIPS = {
    "apple": (
        "AppleDisease_Outputs-20260402T054345Z-1-001.zip",
        "AppleDisease_Outputs/checkpoints/best_model.pth",
    ),
    "corn": (
        "CornDisease_Outputs-20260402T054525Z-1-001.zip",
        "CornDisease_Outputs/checkpoints/best_model.pth",
    ),
    "grape": (
        "GrapeDisease_Outputs-20260402T054541Z-1-001.zip",
        "GrapeDisease_Outputs/checkpoints/best_model.pth",
    ),
    "pepper": (
        "PepperDisease_Outputs-20260402T054543Z-1-001.zip",
        "PepperDisease_Outputs/checkpoints/best_model.pth",
    ),
    "potato": (
        "PotatoDisease_Outputs-20260402T054545Z-1-001.zip",
        "PotatoDisease_Outputs/checkpoints/best_model.pth",
    ),
    "strawberry": (
        "StrawberryDisease_Outputs-20260402T054737Z-1-001.zip",
        "StrawberryDisease_Outputs/checkpoints/best_model.pth",
    ),
    "tomato": (
        "TomatoDisease_Outputs-20260402T054726Z-1-001.zip",
        "TomatoDisease_Outputs/checkpoints/best_model.pth",
    ),
}


def main():
    # Resolve paths relative to project root (parent of backend/)
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ml_models_dir = os.path.join(project_root, "ml models")

    if not os.path.isdir(ml_models_dir):
        print(f"[✗] 'ml models' directory not found at {ml_models_dir}")
        sys.exit(1)

    print("=" * 60)
    print("  AgriGuard - Model Extraction Utility")
    print("=" * 60)

    extracted = 0
    skipped = 0
    failed = 0

    for crop, (zip_name, internal_path) in CROP_ZIPS.items():
        dest_dir = os.path.join(ml_models_dir, crop)
        dest_file = os.path.join(dest_dir, "best_model.pth")

        # Skip if already extracted
        if os.path.exists(dest_file):
            size_mb = os.path.getsize(dest_file) / (1024 * 1024)
            print(f"  [OK] {crop:12s} - already extracted ({size_mb:.1f} MB)")
            skipped += 1
            continue

        zip_path = os.path.join(ml_models_dir, zip_name)
        if not os.path.exists(zip_path):
            print(f"  [FAIL] {crop:12s} - ZIP not found: {zip_name}")
            failed += 1
            continue

        try:
            os.makedirs(dest_dir, exist_ok=True)
            print(f"  [>>] {crop:12s} - extracting from {zip_name} ...", end=" ", flush=True)

            with zipfile.ZipFile(zip_path, "r") as zf:
                data = zf.read(internal_path)
                with open(dest_file, "wb") as f:
                    f.write(data)

            size_mb = os.path.getsize(dest_file) / (1024 * 1024)
            print(f"done ({size_mb:.1f} MB)")
            extracted += 1

        except KeyError:
            print(f"FAILED - '{internal_path}' not found inside ZIP")
            failed += 1
        except Exception as e:
            print(f"FAILED - {e}")
            failed += 1

    print(f"\n{'-' * 60}")
    print(f"  Extracted: {extracted}  |  Skipped: {skipped}  |  Failed: {failed}")
    print(f"{'-' * 60}")

    if failed:
        print("\n[!] Some extractions failed. Check the ZIP files above.")
        sys.exit(1)
    else:
        print("\n[OK] All models ready. You can now start the backend server.")


if __name__ == "__main__":
    main()
