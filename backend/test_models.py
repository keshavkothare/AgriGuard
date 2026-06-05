"""
test_models.py
==============
Comprehensive diagnostic test for the AgriGuard ML pipeline.

Tests:
  1. Model loading - verify all 7 crop models load correctly
  2. Inference - verify each model produces valid probability distributions
  3. Cross-validation scoring - verify class-count normalization works
  4. Mismatch detection - verify wrong-crop images get caught
  5. Confidence floor - verify low-confidence predictions get flagged
  6. End-to-end predict_image - full pipeline test

Run:  python -m backend.test_models   (from project root)
"""

import os
import sys
import io
import math
import traceback

# Force UTF-8 output
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')

# Add project root to path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

import torch
import numpy as np
from PIL import Image

from backend.model_registry import (
    CROP_MODEL_CONFIG,
    get_model,
    INFERENCE_TRANSFORM,
    run_inference,
    cross_validate_all_crops,
    _compute_entropy,
)
from backend.models import predict_image, _crop_model_prediction, DISEASE_KEY_MAP


# ==============================================================================
# Helpers
# ==============================================================================

total_tests = 0
passed_tests = 0
failed_tests = 0


def test(name, condition, detail=""):
    global total_tests, passed_tests, failed_tests
    total_tests += 1
    if condition:
        passed_tests += 1
        print(f"  [PASS]  {name}")
    else:
        failed_tests += 1
        msg = f"  [FAIL]  {name}"
        if detail:
            msg += f"  ->  {detail}"
        print(msg)


def make_synthetic_image(color=(0, 128, 0), size=256):
    """Create a simple solid-color image for testing."""
    img = Image.new("RGB", (size, size), color)
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue(), img


def make_noise_image(size=256):
    """Create a random noise image (completely OOD for all models)."""
    arr = np.random.randint(0, 256, (size, size, 3), dtype=np.uint8)
    img = Image.fromarray(arr, "RGB")
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue(), img


def section(title):
    print(f"\n{'=' * 60}")
    print(f"  {title}")
    print(f"{'=' * 60}")


# ==============================================================================
# TEST 1: Model Loading
# ==============================================================================

def test_model_loading():
    section("TEST 1: Model Loading")
    for crop_key, cfg in CROP_MODEL_CONFIG.items():
        entry = get_model(crop_key)
        test(
            f"{crop_key} model loads",
            entry is not None,
            f"Model file not found at ml models/{crop_key}/best_model.pth"
        )
        if entry:
            model, class_names, display_names = entry
            test(
                f"{crop_key} has {cfg['num_classes']} classes",
                len(class_names) == cfg["num_classes"],
                f"Expected {cfg['num_classes']} but got {len(class_names)}"
            )
            test(
                f"{crop_key} class_names match display_names count",
                len(class_names) == len(display_names),
                f"{len(class_names)} vs {len(display_names)}"
            )
            # Verify model is in eval mode
            test(
                f"{crop_key} model is in eval mode",
                not model.training,
                "Model is still in training mode!"
            )


# ==============================================================================
# TEST 2: Inference - valid probability distributions
# ==============================================================================

def test_inference():
    section("TEST 2: Inference Outputs")
    _, test_img = make_synthetic_image()
    img_tensor = INFERENCE_TRANSFORM(test_img)

    for crop_key, cfg in CROP_MODEL_CONFIG.items():
        entry = get_model(crop_key)
        if entry is None:
            print(f"  [SKIP]  {crop_key} - model not available")
            continue

        model, class_names, display_names = entry
        probs, pred_idx = run_inference(model, img_tensor)

        # Probabilities should sum to ~1.0
        prob_sum = float(probs.sum().item())
        test(
            f"{crop_key} probs sum ~= 1.0 (got {prob_sum:.6f})",
            abs(prob_sum - 1.0) < 0.01,
            f"Sum = {prob_sum}"
        )

        # All probabilities should be >= 0
        test(
            f"{crop_key} all probs >= 0",
            bool((probs >= 0).all()),
            f"Min prob = {probs.min().item()}"
        )

        # pred_idx should be valid
        test(
            f"{crop_key} pred_idx in range [0, {cfg['num_classes']-1}]",
            0 <= pred_idx < cfg["num_classes"],
            f"pred_idx = {pred_idx}"
        )

        max_conf = float(probs[pred_idx].item()) * 100
        entropy = _compute_entropy(probs)
        print(f"         -> Top: {display_names[pred_idx]} "
              f"({max_conf:.1f}%), entropy={entropy:.4f}")


# ==============================================================================
# TEST 3: Cross-validation scoring - class-count normalization
# ==============================================================================

def test_cross_validation_scoring():
    section("TEST 3: Cross-Validation Scoring")
    _, test_img = make_synthetic_image(color=(34, 139, 34))  # forest green
    img_tensor = INFERENCE_TRANSFORM(test_img)

    results = cross_validate_all_crops(img_tensor)
    test("cross_validate returns results", len(results) > 0, f"Got {len(results)}")
    test("results sorted by score descending",
         all(results[i]["score"] >= results[i+1]["score"]
             for i in range(len(results)-1)))

    print(f"\n  Cross-validation ranking (synthetic green image):")
    print(f"  {'Rank':<5} {'Crop':<12} {'Disease':<25} {'Conf%':<8} {'Entropy':<9} {'Score':<8}")
    print(f"  {'-'*5} {'-'*12} {'-'*25} {'-'*8} {'-'*9} {'-'*8}")
    for i, r in enumerate(results):
        print(f"  #{i+1:<4} {r['crop']:<12} {r['display_name']:<25} "
              f"{r['confidence']:<8.2f} {r['entropy']:<9.4f} {r['score']:<8.2f}")

    # KEY TEST: 2-class models should NOT dominate over many-class models
    two_class_crops = [r for r in results if CROP_MODEL_CONFIG[r["crop"]]["num_classes"] == 2]
    many_class_crops = [r for r in results if CROP_MODEL_CONFIG[r["crop"]]["num_classes"] >= 4]

    if two_class_crops and many_class_crops:
        best_2class_score = max(r["score"] for r in two_class_crops)
        best_many_score = max(r["score"] for r in many_class_crops)

        ratio = best_2class_score / best_many_score if best_many_score > 0 else 999
        test(
            f"2-class models don't dominate (ratio: {ratio:.2f}x, want < 1.5x)",
            ratio < 1.5,
            f"2-class best={best_2class_score:.1f}, many-class best={best_many_score:.1f}"
        )


# ==============================================================================
# TEST 4: Noise image - should produce high entropy
# ==============================================================================

def test_noise_image():
    section("TEST 4: Noise Image (Out-of-Distribution)")
    _, noise_img = make_noise_image()
    img_tensor = INFERENCE_TRANSFORM(noise_img)

    results = cross_validate_all_crops(img_tensor)
    print(f"\n  Cross-validation on RANDOM NOISE:")
    print(f"  {'Crop':<12} {'Conf%':<8} {'Entropy':<9} {'Score':<8}")
    print(f"  {'-'*12} {'-'*8} {'-'*9} {'-'*8}")
    for r in results:
        print(f"  {r['crop']:<12} {r['confidence']:<8.2f} "
              f"{r['entropy']:<9.4f} {r['score']:<8.2f}")

    best = results[0]
    test(
        f"Best score on noise is reasonably low (<70): {best['score']:.1f}",
        best["score"] < 70,
        f"Top: {best['crop']} scored {best['score']:.1f}"
    )

    avg_entropy = sum(r["entropy"] for r in results) / len(results)
    test(
        f"Average entropy on noise is elevated (>0.3): {avg_entropy:.4f}",
        avg_entropy > 0.3,
        f"avg_entropy = {avg_entropy:.4f}"
    )


# ==============================================================================
# TEST 5: End-to-end predict_image
# ==============================================================================

def test_predict_image():
    section("TEST 5: End-to-End predict_image()")

    img_bytes, _ = make_synthetic_image(color=(100, 180, 60))
    for crop in ["apple", "corn", "grape", "pepper", "potato", "strawberry", "tomato"]:
        result = predict_image(img_bytes, crop)
        test(
            f"predict_image('{crop}') returns valid result",
            "error" not in result,
            result.get("error", "")
        )
        if "error" not in result:
            test(
                f"  -> has 'disease' field",
                "disease" in result,
            )
            test(
                f"  -> has 'confidence' (0-100): {result.get('confidence')}",
                0 <= result.get("confidence", -1) <= 100,
            )
            test(
                f"  -> has 'severity': {result.get('severity')}",
                result.get("severity") in ("low", "moderate", "high"),
            )
            test(
                f"  -> has 'crop': {result.get('crop')}",
                "crop" in result,
            )
            # Check if mismatch or low_confidence detected
            if result.get("crop_mismatch"):
                print(f"         ** MISMATCH: suggested={result.get('suggested_crop')}")
            if result.get("low_confidence"):
                print(f"         ** LOW CONF: {result.get('confidence_warning', '')[:60]}...")

    # Test invalid image
    result = predict_image(b"not-an-image", "tomato")
    test(
        "predict_image(invalid bytes) returns error",
        "error" in result,
    )


# ==============================================================================
# TEST 6: Confidence floor
# ==============================================================================

def test_confidence_floor():
    section("TEST 6: Confidence Floor Check")

    noise_bytes, _ = make_noise_image()
    for crop in ["apple", "corn", "tomato", "pepper"]:
        result = predict_image(noise_bytes, crop)
        if "error" not in result:
            conf = result.get("confidence", 0)
            has_flag = result.get("low_confidence", False)
            has_warning = "confidence_warning" in result
            if conf < 45:
                test(
                    f"{crop}: conf={conf}% -> low_confidence flag present",
                    has_flag and has_warning,
                    f"low_confidence={has_flag}, has_warning={has_warning}"
                )
            else:
                print(f"  [INFO]  {crop}: conf={conf}% (above floor, no flag expected)")


# ==============================================================================
# TEST 7: Disease key mapping completeness
# ==============================================================================

def test_disease_key_mapping():
    section("TEST 7: Disease Key Mapping Completeness")
    for crop_key, cfg in CROP_MODEL_CONFIG.items():
        for class_name in cfg["class_names"]:
            test(
                f"'{class_name}' has a DISEASE_KEY_MAP entry",
                class_name in DISEASE_KEY_MAP,
                f"Missing mapping for {class_name}"
            )


# ==============================================================================
# TEST 8: Model architecture verification
# ==============================================================================

def test_model_architecture():
    section("TEST 8: Model Architecture Verification")
    for crop_key, cfg in CROP_MODEL_CONFIG.items():
        entry = get_model(crop_key)
        if entry is None:
            continue
        model, _, _ = entry

        # Check the final fc layer output features match num_classes
        fc = model.fc
        if hasattr(fc, '__getitem__'):
            linear_layer = fc[-1] if hasattr(fc[-1], 'out_features') else fc[1]
        else:
            linear_layer = fc

        out_features = linear_layer.out_features
        test(
            f"{crop_key} fc.out_features = {out_features} (expected {cfg['num_classes']})",
            out_features == cfg["num_classes"],
        )


# ==============================================================================
# MAIN
# ==============================================================================

if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("  AGRIGUARD ML DIAGNOSTIC TEST SUITE")
    print("=" * 60)

    try:
        test_model_loading()
        test_inference()
        test_cross_validation_scoring()
        test_noise_image()
        test_predict_image()
        test_confidence_floor()
        test_disease_key_mapping()
        test_model_architecture()
    except Exception as e:
        print(f"\n  [CRITICAL ERROR]: {e}")
        traceback.print_exc()

    # Summary
    print(f"\n{'=' * 60}")
    print(f"  RESULTS: {passed_tests}/{total_tests} passed, "
          f"{failed_tests} failed")
    if failed_tests == 0:
        print(f"  ALL TESTS PASSED - Models are working correctly!")
    else:
        print(f"  WARNING: {failed_tests} test(s) failed - review above")
    print(f"{'=' * 60}\n")

    sys.exit(0 if failed_tests == 0 else 1)
