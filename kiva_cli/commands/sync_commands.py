#!/usr/bin/env python3
"""
KIVA-CLI sync commands — délégation aux engines ECOS de synchronisation multi-repo.

Fournit:
- kiva sync detect <repo> [--branch <b>]   → détection blocages push (Engine 1)
- kiva sync resolve <repo> [--branch <b>] [--confirm-destructive] → résolution LFS/historique (Engine 2)
- kiva sync push [--config <fichier.json>] [--workers N] [--auto-resolve/--no-auto-resolve] → push multi-repo (Engine 3)
- kiva sync validate <repo> [--branch <b>] → pré-validation SOT (Engine 4)
"""

import json
import subprocess
import sys
from pathlib import Path

import click

ECOS_BIN = Path(r"C:\DevTools\bin")


def _run_ecos_sync(script: str, args: list[str]) -> int:
    """Exécute un script ECOS sync et transmet stdout/stderr."""
    cmd = [sys.executable, str(ECOS_BIN / script), *args]
    try:
        result = subprocess.run(cmd, capture_output=False, text=True, timeout=900)
        return result.returncode
    except subprocess.TimeoutExpired:
        click.echo(click.style("[ERREUR] Timeout exécutant " + script, fg="red"), err=True)
        return 124
    except FileNotFoundError:
        click.echo(click.style(f"[ERREUR] Script introuvable: {ECOS_BIN / script}", fg="red"), err=True)
        return 127


@click.group(name='sync')
def sync_cli():
    """Synchronisation multi-repo accélérée (engines ECOS)."""
    pass


@sync_cli.command(name='detect')
@click.argument('repo', type=click.Path(exists=True, file_okay=False, dir_okay=True))
@click.option('--branch', default='HEAD', help='Branche cible')
def sync_detect(repo: str, branch: str):
    """Détecte les blocages de push dans un dépôt (Engine 1)."""
    rc = _run_ecos_sync("ecos_sync_detect.py", [repo, "--branch", branch, "--json"])
    sys.exit(rc)


@sync_cli.command(name='resolve')
@click.argument('repo', type=click.Path(exists=True, file_okay=False, dir_okay=True))
@click.option('--branch', default='HEAD', help='Branche cible')
@click.option('--confirm-destructive', is_flag=True, help='Confirme actions destructives sur main')
def sync_resolve(repo: str, branch: str, confirm_destructive: bool):
    """Résout automatiquement les blocages (LFS, historique) (Engine 2)."""
    args = [repo, "--branch", branch, "--json"]
    if confirm_destructive:
        args.append("--confirm-destructive")
    rc = _run_ecos_sync("ecos_sync_resolve.py", args)
    sys.exit(rc)


@sync_cli.command(name='push')
@click.option('--config', type=click.Path(exists=True), help='Fichier JSON de configuration des cibles')
@click.option('--workers', default=4, help='Nombre de workers parallèles')
@click.option('--auto-resolve/--no-auto-resolve', default=True, help='Résoudre automatiquement les blocages')
@click.option('--confirm-destructive', is_flag=True, help='Confirme actions destructives sur main')
@click.option('--threshold-mb', default=100, help='Seuil taille fichier Mo')
def sync_push(config: str | None, workers: int, auto_resolve: bool, confirm_destructive: bool,
              threshold_mb: int):
    """Push multi-repo accéléré avec résolution automatique (Engine 3)."""
    args = []
    if config:
        args.extend(["--config", config])
    args.extend(["--workers", str(workers)])
    if not auto_resolve:
        args.append("--no-auto-resolve")
    if confirm_destructive:
        args.append("--confirm-destructive")
    args.extend(["--threshold-mb", str(threshold_mb)])
    rc = _run_ecos_sync("ecos_sync_push.py", args)
    sys.exit(rc)


@sync_cli.command(name='validate')
@click.argument('repo', type=click.Path(exists=True, file_okay=False, dir_okay=True))
@click.option('--branch', default='HEAD', help='Branche cible')
@click.option('--remote', default='origin', help='Remote cible')
def sync_validate(repo: str, branch: str, remote: str):
    """Pré-validation SOT avant déclaration 'terminé' (Engine 4)."""
    rc = _run_ecos_sync("ecos_sync_validate.py", [repo, "--branch", branch, "--remote", remote, "--json"])
    sys.exit(rc)


@sync_cli.command(name='all')
@click.option('--config', type=click.Path(exists=True), required=True, help='Fichier JSON de configuration des cibles')
@click.option('--workers', default=4, help='Nombre de workers parallèles')
@click.option('--auto-resolve/--no-auto-resolve', default=True)
@click.option('--confirm-destructive', is_flag=True)
def sync_all(config: str, workers: int, auto_resolve: bool, confirm_destructive: bool):
    """Push accéléré sur plusieurs dépôts via config JSON (Engine 3)."""
    args = ["--config", config, "--workers", str(workers)]
    if not auto_resolve:
        args.append("--no-auto-resolve")
    if confirm_destructive:
        args.append("--confirm-destructive")
    rc = _run_ecos_sync("ecos_sync_push.py", args)
    sys.exit(rc)
