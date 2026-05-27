#!/usr/bin/env python3
"""Genera valores aleatorios fuertes para el .env local de DelMat.

Uso:
    python scripts/gen-secrets.py            # imprime al stdout
    python scripts/gen-secrets.py --append   # agrega al .env (no sobrescribe)
    python scripts/gen-secrets.py --force    # sobrescribe valores existentes en .env

Salidas:
    JWT_SECRET                  >= 48 caracteres
    POSTGRES_PASSWORD           24 chars URL-safe
    ORTHANC_PASSWORD            24 chars URL-safe
    AI_GATEWAY_TOKEN            32 chars URL-safe
    GOOGLE_CALENDAR_REDIRECT... ejemplo

Nunca commitees el .env generado. El repo ya lo ignora.
"""

from __future__ import annotations

import argparse
import secrets
import string
import sys
from pathlib import Path
from typing import Iterable


_TARGET_KEYS = (
    "JWT_SECRET",
    "POSTGRES_USER",
    "POSTGRES_PASSWORD",
    "POSTGRES_DB",
    "ORTHANC_USERNAME",
    "ORTHANC_PASSWORD",
    "AI_GATEWAY_TOKEN",
)


def random_secret(length: int = 48) -> str:
    return secrets.token_urlsafe(length)


def random_password(length: int = 24) -> str:
    alphabet = string.ascii_letters + string.digits + "-_"
    return "".join(secrets.choice(alphabet) for _ in range(length))


def make_pairs() -> list[tuple[str, str]]:
    return [
        ("JWT_SECRET", random_secret(48)),
        ("POSTGRES_USER", "delmat_app"),
        ("POSTGRES_PASSWORD", random_password(24)),
        ("POSTGRES_DB", "med_system"),
        ("ORTHANC_USERNAME", "delmat_orthanc"),
        ("ORTHANC_PASSWORD", random_password(24)),
        ("AI_GATEWAY_TOKEN", random_secret(32)),
    ]


def render(pairs: Iterable[tuple[str, str]]) -> str:
    lines = [
        "# DelMat secrets generados por scripts/gen-secrets.py",
        "# IMPORTANTE: nunca commitear este archivo. `.gitignore` ya lo cubre.",
    ]
    for key, value in pairs:
        lines.append(f"{key}={value}")
    return "\n".join(lines) + "\n"


def read_env_lines(path: Path) -> list[str]:
    if not path.exists():
        return []
    return path.read_text(encoding="utf-8").splitlines()


def existing_keys(lines: Iterable[str]) -> set[str]:
    keys: set[str] = set()
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        keys.add(line.split("=", 1)[0].strip())
    return keys


def merge_into_env(env_path: Path, pairs: list[tuple[str, str]], force: bool) -> tuple[int, int]:
    """Agrega/reemplaza claves de `pairs` en env_path. Devuelve (added, replaced)."""
    lines = read_env_lines(env_path)
    have = existing_keys(lines)
    added = 0
    replaced = 0
    new_lines = list(lines)

    pair_map = dict(pairs)
    if force:
        rewritten: list[str] = []
        for raw in new_lines:
            stripped = raw.strip()
            if "=" in stripped and not stripped.startswith("#"):
                key = stripped.split("=", 1)[0].strip()
                if key in pair_map:
                    rewritten.append(f"{key}={pair_map[key]}")
                    replaced += 1
                    continue
            rewritten.append(raw)
        new_lines = rewritten

    for key, value in pairs:
        if key in have and not force:
            continue
        if key in have and force:
            # Ya fue reemplazado arriba.
            continue
        new_lines.append(f"{key}={value}")
        added += 1

    env_path.write_text("\n".join(new_lines).rstrip() + "\n", encoding="utf-8")
    return added, replaced


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Genera secretos para .env local de DelMat.")
    parser.add_argument("--append", action="store_true", help="Agrega al .env solo las claves que falten.")
    parser.add_argument("--force", action="store_true", help="Sobrescribe valores existentes en .env.")
    parser.add_argument("--env-file", default=".env", help="Ruta del .env destino (default: .env).")
    args = parser.parse_args(argv)

    if args.force and not args.append:
        # `--force` implica que escribimos al archivo. Activamos modo append+force.
        args.append = True

    pairs = make_pairs()

    if not args.append:
        sys.stdout.write(render(pairs))
        return 0

    env_path = Path(args.env_file)
    added, replaced = merge_into_env(env_path, pairs, force=args.force)
    print(f"Escrito en {env_path}: {added} clave(s) nueva(s), {replaced} reemplazada(s).")
    if not args.force and replaced == 0 and added == 0:
        print("(El .env ya tiene todas las claves. Use --force para regenerar.)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
