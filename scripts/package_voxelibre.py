#!/usr/bin/env python3
"""Empacota o VoxeLibre completo com Luanti oficial ou compilado para o Base3D."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

PROJECT_SOURCE = "https://github.com/SrTristeSad/base-3d-em-lua"
ENGINE_SOURCE = "https://github.com/luanti-org/luanti"
GAME_SOURCE = "https://github.com/VoxeLibre/VoxeLibre"


def inspect_game(game_dir: Path) -> None:
    required = ("game.conf", "mods", "LEGAL.md", "LICENSE.txt", "CREDITS.md")
    missing = [name for name in required if not (game_dir / name).exists()]
    if missing:
        raise ValueError("VoxeLibre incompleto; faltam: " + ", ".join(missing))
    if not list((game_dir / "mods").rglob("mod.conf")):
        raise ValueError("Nenhum mod do VoxeLibre encontrado")


def unpack_engine(archive: Path, target: Path) -> Path:
    with zipfile.ZipFile(archive) as zf:
        for member in zf.infolist():
            p = PurePosixPath(member.filename.replace("\\", "/"))
            if p.is_absolute() or ".." in p.parts:
                raise ValueError("Arquivo compactado contém caminho inseguro")
        zf.extractall(target)
    candidates = [
        p for p in target.rglob("*.exe")
        if p.name.lower() in ("luanti.exe", "minetest.exe")
        and p.parent.name.lower() == "bin"
    ]
    if len(candidates) != 1:
        raise ValueError("ZIP do Luanti deve conter um executável principal em bin/")
    return candidates[0].parent.parent


def make_launcher(has_profile: bool) -> str:
    """Use uma cópia editável do perfil; nunca substitua a configuração do jogador."""
    lines = ["@echo off", "setlocal", 'cd /d "%~dp0"']
    if has_profile:
        lines.extend([
            'if not exist "minetest.conf" (',
            '  copy /y "base3d-defaults.conf" "minetest.conf" >nul',
            '  if errorlevel 1 (',
            '    echo Nao foi possivel criar minetest.conf nesta pasta.',
            '    echo Extraia o jogo numa pasta onde voce possa salvar arquivos.',
            '    pause',
            '    exit /b 1',
            '  )',
            ')',
        ])
    args = '--gameid voxelibre'
    if has_profile:
        args += ' --config "minetest.conf"'
    lines.extend([
        'if exist "bin\\luanti.exe" (',
        f'  "bin\\luanti.exe" {args}',
        ') else (',
        f'  "bin\\minetest.exe" {args}',
        ')',
        'set "BASE3D_EXIT_CODE=%errorlevel%"',
        'if not "%BASE3D_EXIT_CODE%"=="0" (',
        '  echo O jogo terminou com um erro. Veja debug.txt nesta pasta.',
        '  pause',
        ')',
        'exit /b %BASE3D_EXIT_CODE%',
    ])
    return "\r\n".join(lines) + "\r\n"


def package(archive: Path, game_dir: Path, out: Path, version: str, revision: str,
            *, engine_revision: str | None = None,
            project_revision: str | None = None, profile: Path | None = None) -> Path:
    inspect_game(game_dir)
    if out.exists():
        raise FileExistsError("Saída já existe: " + str(out))
    if project_revision and not engine_revision:
        raise ValueError("A compilação Base3D precisa também da revisão do motor")
    profile_bytes = profile.read_bytes() if profile is not None else None
    is_native = project_revision is not None
    engine_description = (
        "Luanti compilado a partir dos fontes, com alterações Base3D"
        if is_native else "Luanti oficial pré-compilado"
    )
    instructions = (
        "BASE3D / VOXELIBRE + LUANTI PARA WINDOWS 64-BIT\n\n"
        "1. Extraia todos os arquivos do pacote.\n"
        "2. Execute JOGAR-BASE3D.bat (JOGAR-VOXELIBRE.bat também funciona).\n"
        "3. No menu local, selecione VoxeLibre e crie um mundo.\n"
        "4. Para sobrevivência, deixe Criativo desmarcado e Dano ativado.\n"
        "   Para construir com materiais ilimitados, marque Criativo.\n"
        "5. Selecione o mundo e clique em Jogar.\n\n"
        "CONFIGURAÇÕES E MUNDOS\n"
        "Ajuste os controles, o volume e os gráficos nas configurações do jogo.\n"
        "Feche o jogo antes de mover ou copiar seus arquivos.\n"
        "Mundos: pasta worlds/. Preferências: arquivo minetest.conf.\n"
        "Ao atualizar, extraia o novo pacote em outra pasta, faça uma cópia\n"
        "de segurança e copie worlds/ e minetest.conf da versão anterior.\n"
        "O lançador preserva um minetest.conf existente. Não apague a versão\n"
        "antiga antes de conferir que os seus mundos abriram corretamente.\n\n"
        "O pacote inclui o jogo upstream completo, sem remoção de mods.\n"
        "Mundos do protótipo LÖVR e de Minecraft não são convertidos\n"
        "automaticamente. VoxeLibre é um jogo independente.\n\n"
        f"Motor: {engine_description}, versão {version}.\n"
        f"Jogo: VoxeLibre, revisão {revision}.\n"
        "Revisões e hashes desta compilação: BUILD_MANIFEST.json.\n"
        "Créditos e licenças do jogo: games/voxelibre/CREDITS.md,\n"
        "games/voxelibre/LEGAL.md e games/voxelibre/LICENSE.txt.\n"
        "O motor mantém os documentos de licença de sua distribuição.\n"
        f"Fontes do jogo: {GAME_SOURCE}\n"
        f"Fontes upstream do motor: {ENGINE_SOURCE}\n"
    )
    if profile is not None:
        instructions += (
            "\nO perfil base3d-defaults.conf só é copiado para minetest.conf\n"
            "na primeira execução, quando esse arquivo ainda não existe.\n"
            "Depois disso, suas preferências têm prioridade.\n"
        )
    if is_native:
        instructions += (
            f"\nFontes Base3D correspondentes: {PROJECT_SOURCE}/tree/{project_revision}\n"
            "Use git clone --recurse-submodules e consulte README.md para compilar.\n"
        )
    metadata = {
        "engine": "Luanti",
        "engine_version": version,
        "engine_distribution": "source-build" if is_native else "official",
        "engine_source": PROJECT_SOURCE if is_native else ENGINE_SOURCE,
        "engine_upstream_source": ENGINE_SOURCE,
        "engine_archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
        "game": "VoxeLibre",
        "game_revision": revision,
        "game_source": GAME_SOURCE,
        "game_license": "GPL-3.0-or-later (see LEGAL.md for media licenses)",
    }
    if engine_revision:
        metadata["engine_revision"] = engine_revision
    if is_native:
        metadata["project_source"] = PROJECT_SOURCE
        metadata["project_revision"] = project_revision
    if profile_bytes is not None:
        metadata["initial_profile"] = "base3d-defaults.conf"
        metadata["initial_profile_sha256"] = hashlib.sha256(profile_bytes).hexdigest()

    # Prepare tudo antes de criar a saída. Um ZIP inválido não deixa um pacote
    # incompleto no diretório que o jogador pretende usar.
    with tempfile.TemporaryDirectory() as tmp:
        stage = unpack_engine(archive, Path(tmp))
        games = stage / "games"
        games.mkdir(exist_ok=True)
        if (games / "voxelibre").exists():
            raise ValueError("Pacote Luanti já possui games/voxelibre")
        shutil.copytree(
            game_dir, games / "voxelibre",
            ignore=shutil.ignore_patterns(".git", ".github", "__pycache__", ".DS_Store"),
        )
        inspect_game(games / "voxelibre")
        if profile_bytes is not None:
            (stage / "base3d-defaults.conf").write_bytes(profile_bytes)
        launcher = make_launcher(profile_bytes is not None).encode("utf-8")
        for name in ("JOGAR-BASE3D.bat", "JOGAR-VOXELIBRE.bat"):
            (stage / name).write_bytes(launcher)
        (stage / "LEIA-ME-PRIMEIRO.txt").write_text(instructions, encoding="utf-8")
        (stage / "BUILD_MANIFEST.json").write_text(
            json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        shutil.copytree(stage, out)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--engine-zip", required=True, type=Path)
    ap.add_argument("--game", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--engine-version", required=True)
    ap.add_argument("--game-revision", required=True)
    ap.add_argument("--engine-revision", help="Commit upstream do motor compilado")
    ap.add_argument("--project-revision", help="Commit Base3D; identifica a compilação própria")
    ap.add_argument("--profile", type=Path, help="Configuração inicial; nunca substitui preferências existentes")
    args = ap.parse_args()
    print(package(args.engine_zip, args.game, args.output,
                  args.engine_version, args.game_revision,
                  engine_revision=args.engine_revision,
                  project_revision=args.project_revision, profile=args.profile))


if __name__ == "__main__":
    main()
