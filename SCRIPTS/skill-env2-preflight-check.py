#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
skill-env2-preflight-check.py — Validation matérielle avant tout lancement llux.exe sur ENV2.

Gare de pré-exécution obligatoire sur ENV2 (Z600, dual Xeon E5620, SSE4.2, 24 Go DDR3).
Vérifie :
  1. Architecture CPU (Westmere, SSE4.2, pas d'AVX2)
  2. RAM disponible (plafond 25% = 6 Go pour le contexte GGML)
  3. Absence de conflit de daemon llux déjà actif (port santé)
  4. Présence du fichier modèle .q243 avec magic valide
  5. Présence du binaire llux.exe

Usage :
    python skill-env2-preflight-check.py \
        --llux-bin "D:\DO\WEB\TOOLS\L3-CITIZENS\LLUX\zig-out\bin\llux.exe" \
        --model-q243 "D:\DO\WEB\TOOLS\L4-TOOLS\PIANO\models\ggml-model-i2_s.q243" \
        --ggml-mem 4096

Retour :
    exit 0 = tous les prérequis OK
    exit 1 = violation, action bloquée
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------------
# Constantes ENV2 (source de vérité : connu et acceptable pour Z600)
# ---------------------------------------------------------------------------

ENV2_CPU_EXPECTED = "Westmere"       # Dual Xeon E5620
ENV2_ISA_MINIMUM = "SSE4.2"          # Pas d'AVX2, pas d'AVX-512
ENV2_RAM_TOTAL_GO = 24               # 24 Go DDR3 ECC
ENV2_RAM_MAX_PCT = 25                # 25% = 6 Go max pour le contexte GGML
ENV2_RAM_MAX_GO = ENV2_RAM_TOTAL_GO * ENV2_RAM_MAX_PCT / 100  # 6 Go
ENV2_Q243_MAGIC = b"Q243"            # Magic réel dans LLUX (pas 'PLIXQ243')
ENV2_LLUX_ARGS_DEFAULT = ["--q243-native", "--ggml-mem", "4096"]

INTENT_HASH = "0xSKILL_ENV2_PREFLIGHT_CHECK_20261202"
SCHEMA_VERSION = "1.0.0"


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path: Path) -> str:
    """Retourne le hash SHA-256 d'un fichier."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def check_cpu_isa() -> tuple[bool, str]:
    """Vérifie que le CPU supporte au moins SSE4.2 et n'est pas AVX2 (contrainte ENV2)."""
    try:
        result = subprocess.run(
            ["wmic", "cpu", "get", "Name", "/format:csv"],
            capture_output=True, text=True, timeout=10,
        )
        cpu_line = ""
        for line in result.stdout.splitlines():
            if "Xeon" in line or "E5620" in line or "Westmere" in line:
                cpu_line = line
                break
        if not cpu_line:
            # Fallback : lire le registre ou l'info système
            result2 = subprocess.run(
                ["wmic", "cpu", "get", "Caption", "/format:csv"],
                capture_output=True, text=True, timeout=10,
            )
            cpu_line = result2.stdout
        ok = "E5620" in cpu_line or "Westmere" in cpu_line
        detail = f"CPU détecté : {cpu_line.strip()[:120]}"
        return ok, detail
    except Exception as exc:  # pragma: no cover - défense
        return False, f"Erreur lecture CPU : {exc}"


def check_ram() -> tuple[bool, str]:
    """Vérifie que la RAM totale est de 24 Go et calcule le plafond GGML (25%)."""
    try:
        result = subprocess.run(
            ["wmic", "memphysical", "get", "TotalPhysicalMemory", "/format:csv"],
            capture_output=True, text=True, timeout=10,
        )
        # Valeur en octets (peut être vide ou en-tête)
        ram_bytes = None
        for line in result.stdout.splitlines():
            digits = "".join(c for c in line if c.isdigit())
            if digits and len(digits) > 10:
                ram_bytes = int(digits)
                break
        if ram_bytes is None:
            return False, "Impossible de lire la RAM physique"
        ram_go = ram_bytes / (1024 ** 3)
        ok = abs(ram_go - ENV2_RAM_TOTAL_GO) < 1.0  # tolérance 1 Go
        detail = (
            f"RAM totale : {ram_go:.1f} Go | Plafond GGML (25%) : "
            f"{ENV2_RAM_MAX_GO:.0f} Go"
        )
        return ok, detail
    except Exception as exc:  # pragma: no cover
        return False, f"Erreur lecture RAM : {exc}"


def check_llux_bin(path: Path) -> tuple[bool, str]:
    """Vérifie l'existence du binaire llux.exe."""
    if not path.exists():
        return False, f"Binaire llux.exe introuvable : {path}"
    size = path.stat().st_size
    h = sha256_file(path)
    return True, f"llux.exe OK ({size / 1024 / 1024:.1f} Mo, SHA-256 : {h[:16]}...)"


def check_model_q243(path: Path) -> tuple[bool, str]:
    """Vérifie l'existence et le magic Q243 du fichier modèle."""
    if not path.exists():
        return False, f"Modèle Q243 introuvable : {path}"
    size = path.stat().st_size
    with open(path, "rb") as f:
        magic = f.read(4)
    ok = magic == ENV2_Q243_MAGIC
    detail = (
        f"Modèle Q243 : {size / 1024 / 1024:.1f} Mo | Magic : {magic!r} "
        f"({'valide' if ok else 'INVALIDE — attendu Q243'})"
    )
    return ok, detail


def check_daemon_conflict(port: int = 9333) -> tuple[bool, str]:
    """Vérifie qu'aucun daemon VEX/llux n'écoute déjà sur le port de santé."""
    try:
        urllib.request.urlopen(
            f"http://127.0.0.1:{port}/health", timeout=2
        )
        return (
            False,
            f"Conflit : un daemon répond déjà sur http://127.0.0.1:{port}/health",
        )
    except Exception:
        return True, f"Aucun daemon actif sur le port {port} (libre)"


def build_report(results: dict[str, tuple[bool, str]]) -> dict:
    """Construit le rapport de préflight au format JSON."""
    all_ok = all(ok for ok, _ in results.values())
    return {
        "schema_version": SCHEMA_VERSION,
        "intent_hash": INTENT_HASH,
        "timestamp_utc": now_utc(),
        "env2_platform": {
            "cpu_expected": ENV2_CPU_EXPECTED,
            "isa_minimum": ENV2_ISA_MINIMUM,
            "ram_total_go": ENV2_RAM_TOTAL_GO,
            "ram_max_pct": ENV2_RAM_MAX_PCT,
            "ram_max_go": ENV2_RAM_MAX_GO,
            "q243_magic": ENV2_Q243_MAGIC.decode("ascii"),
        },
        "checks": {name: {"ok": ok, "detail": detail} for name, (ok, detail) in results.items()},
        "all_ok": all_ok,
        "verdict": "PASS" if all_ok else "BLOCK",
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Preflight check ENV2 avant lancement llux.exe (BitNet Q243)"
    )
    parser.add_argument(
        "--llux-bin",
        default=r"D:\DO\WEB\TOOLS\L3-CITIZENS\LLUX\zig-out\bin\llux.exe",
        help="Chemin du binaire llux.exe",
    )
    parser.add_argument(
        "--model-q243",
        default=r"D:\DO\WEB\TOOLS\L4-TOOLS\PIANO\models\ggml-model-i2_s.q243",
        help="Chemin du fichier modèle .q243",
    )
    parser.add_argument(
        "--ggml-mem",
        type=int,
        default=4096,
        help="Mémoire GGML allouée (Mo, défaut 4096 = 4 Go)",
    )
    parser.add_argument(
        "--report-out",
        default=None,
        help="Chemin du fichier rapport JSON de sortie",
    )
    args = parser.parse_args()

    llux_path = Path(args.llux_bin)
    model_path = Path(args.model_q243)

    checks: dict[str, tuple[bool, str]] = {}

    # 1. CPU / ISA
    cpu_ok, cpu_detail = check_cpu_isa()
    checks["cpu_isa"] = (cpu_ok, cpu_detail)

    # 2. RAM
    ram_ok, ram_detail = check_ram()
    checks["ram"] = (ram_ok, ram_detail)
    # Vérification que ggml-mem ne dépasse pas le plafond ENV2
    if args.ggml_mem > ENV2_RAM_MAX_GO * 1024:
        checks["ggml_mem_limit"] = (
            False,
            f"--ggml-mem {args.ggml_mem} Mo dépasse le plafond ENV2 "
            f"({ENV2_RAM_MAX_GO:.0f} Go = {ENV2_RAM_MAX_GO * 1024:.0f} Mo)",
        )
    else:
        checks["ggml_mem_limit"] = (
            True,
            f"--ggml-mem {args.ggml_mem} Mo dans la limite ENV2 "
            f"(≤ {ENV2_RAM_MAX_GO:.0f} Go)",
        )

    # 3. Binaire llux.exe
    bin_ok, bin_detail = check_llux_bin(llux_path)
    checks["llux_bin"] = (bin_ok, bin_detail)

    # 4. Modèle Q243
    model_ok, model_detail = check_model_q243(model_path)
    checks["model_q243"] = (model_ok, model_detail)

    # 5. Conflit daemon (port santé VEX 9333)
    daemon_ok, daemon_detail = check_daemon_conflict(9333)
    checks["daemon_conflict"] = (daemon_ok, daemon_detail)

    # Rapport
    report = build_report(checks)

    # Affichage console
    print(f"[{now_utc()}] Skill-ENV2-Preflight — IntentHash {INTENT_HASH}")
    print("=" * 70)
    for name, (ok, detail) in checks.items():
        status = "✅" if ok else "❌"
        print(f"  {status} {name}: {detail}")
    print("=" * 70)
    print(f"Verdict : {report['verdict']}")
    if not report["all_ok"]:
        print("BLOQUÉ : au moins un prérequis ENV2 n'est pas rempli.")
        print("   → Corriger avant tout lancement de llux.exe.")
    else:
        print("OK : tous les prérequis ENV2 sont remplis.")

    # Écriture du rapport JSON si demandé
    if args.report_out:
        out_path = Path(args.report_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Rapport écrit : {out_path}")

    return 0 if report["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
