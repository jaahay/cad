"""One command surface for discovered CAD projects."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import export, mesh, preview
from .registry import discover_projects, load_project_module, repo_root


def extension(module):
    factory = getattr(module, "cli_extension", None)
    return factory() if factory else None


def parameter_options(module):
    app = extension(module)
    return app.parameters(module) if app and hasattr(app, "parameters") else {}


def parameter_flags(module):
    return {name: flag for name, (flag, _, _) in parameter_options(module).items()}


def select(title, options):
    """Choose one displayed item; EOF and Ctrl+C are handled by main."""
    print(title)
    for i, (_, label) in enumerate(options, 1):
        print(f"  {i}) {label}")
    print("  Q) Quit")
    while True:
        answer = input("> ").strip().lower()
        if answer == "q":
            return None
        if answer.isdecimal() and 1 <= int(answer) <= len(options):
            return options[int(answer) - 1][0]
        print("Choose a number from the list or Q.")


def interactive(projects, modules):
    slug = select("Choose a CAD project:", [(s, p.display_name) for s, p in projects.items()])
    if slug is None:
        return 0
    module = modules[slug]
    app = extension(module)
    if app and hasattr(app, "run_interactive"):
        return app.run_interactive(module)
    blueprint = select("Choose a blueprint:", [(b, b) for b in module.blueprints()])
    if blueprint is None:
        return 0
    action = select("Choose an activity:", [
        ("export", "Export STEP and STL"),
        ("preview", "Preview in OCP Viewer"),
        ("watch", "Watch blueprint changes"),
    ])
    if action == "export":
        export.export_blueprint(projects[slug], blueprint, {})
    elif action == "preview":
        preview.preview(projects[slug], blueprint, 3939)
    elif action == "watch":
        preview.watch(projects[slug], blueprint, 3939)
    return 0


def port_number(value):
    port = int(value)
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("port must be between 1 and 65535")
    return port


def build_parser(modules):
    parser = argparse.ArgumentParser(prog="cad", description="Design, preview, export and validate CAD projects.")
    commands = parser.add_subparsers(dest="command")
    for name, description in (
        ("list", "List projects, blueprints and design options"),
        ("design", "Open a project's interactive designer"),
        ("export", "Create STEP and STL files"),
        ("batch", "Create a controlled prototype comparison"),
        ("preview", "Show blueprint geometry, optionally watching source changes"),
        ("rolls", "Summarize physical roll observations"),
    ):
        command = commands.add_parser(name, help=description)
        if name == "export":
            command.add_argument("--all", action="store_true", help="Export default designs for all blueprints")
        if name == "preview":
            command.add_argument("--watch", action="store_true", help="Watch source changes")
            command.add_argument("--port", type=port_number, default=3939)
        projects = command.add_subparsers(dest="project")
        for slug, module in modules.items():
            app = extension(module)
            if name in {"design", "batch", "rolls"} and not (app and hasattr(app, name)):
                continue
            project = projects.add_parser(slug)
            if name in {"design", "export", "batch", "preview"}:
                project.add_argument("--blueprint", choices=tuple(module.blueprints()))
                for key, (flag, choices, help_text) in parameter_options(module).items():
                    project.add_argument(flag, dest=key, choices=choices, help=help_text)
            if name == "export" and app and hasattr(app, "export"):
                project.add_argument("--handoff", action="store_true", help="Create a print-ready handoff")
            if name == "batch":
                project.add_argument("--vary", required=True, choices=app.batch_traits(),
                                     help="Change one trait")
            if name == "preview":
                # Support options both before and after selecting a project.
                project.add_argument("--watch", action="store_true", default=argparse.SUPPRESS)
                project.add_argument("--port", type=port_number, default=argparse.SUPPRESS)
            if name == "rolls":
                app.add_roll_arguments(project)
    validate = commands.add_parser("validate", help="Validate existing STL meshes")
    validate.add_argument("path", type=Path, nargs="?", default=repo_root() / "build")
    return parser


def main(argv=None):
    try:
        projects = discover_projects()
        modules = {slug: load_project_module(spec) for slug, spec in projects.items()}
        parser = build_parser(modules)
        args = parser.parse_args(argv)
        if args.command is None:
            return interactive(projects, modules)
        if args.command == "validate":
            return mesh.validate_path(args.path)
        slug = args.project
        if args.command == "list":
            if slug is None:
                export.list_projects(projects)
            else:
                app = extension(modules[slug])
                if app and hasattr(app, "print_options"):
                    app.print_options(modules[slug])
                else:
                    export.list_projects({slug: projects[slug]})
            return 0
        if args.command == "export" and args.all:
            if slug:
                parser.error("--all cannot be combined with a project")
            for spec in projects.values():
                export.export_project(spec)
            return 0
        if args.command == "preview" and slug is None:
            slug, blueprint = preview.choose_blueprint(projects)
        elif slug is None:
            parser.error(f"{args.command} requires a project")
        else:
            blueprint = getattr(args, "blueprint", None)
        spec, module = projects[slug], modules[slug]
        app = extension(module)
        if args.command == "rolls":
            app.rolls(args)
            return 0
        values = {name: getattr(args, name) for name in parameter_options(module)
                  if getattr(args, name, None) is not None}
        if blueprint is None:
            available = tuple(module.blueprints())
            if len(available) == 1:
                blueprint = available[0]
            elif args.command == "export" and not values and not getattr(args, "handoff", False):
                export.export_project(spec)
                return 0
            else:
                parser.error("Select a --blueprint")
        module.validate_project()
        if args.command == "design":
            return app.design(module, blueprint, values)
        if args.command == "batch":
            app.batch(module, blueprint, values, args.vary)
        elif args.command == "export":
            if app and hasattr(app, "export"):
                app.export(module, blueprint, values, handoff=getattr(args, "handoff", False))
            else:
                export.export_blueprint(spec, blueprint, values)
        elif args.command == "preview":
            module.resolve_design(blueprint, values)
            action = preview.watch if args.watch else preview.preview
            action(spec, blueprint, args.port, values)
        return 0
    except (KeyboardInterrupt, EOFError):
        print("\nCAD session closed.")
        return 130
    except (ValueError, TypeError) as exc:
        # Invalid project parameters fail before model construction.
        print(f"CAD: {exc}", file=sys.stderr)
        return 2
