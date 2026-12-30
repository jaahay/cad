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


def select(title, options, *, back=False):
    print(title)
    for i, (_, label) in enumerate(options, 1):
        print(f"  {i}) {label}")
    if back:
        print("  B) Back")
    print("  Q) Quit")
    while True:
        answer = input("> ").strip().lower()
        if answer == "q":
            return None
        if back and answer == "b":
            return "back"
        if answer.isdecimal() and 1 <= int(answer) <= len(options):
            key, label = options[int(answer) - 1]
            print(f"Selected {label}")
            return key
        print("Choose one of the displayed options.")


def interactive(projects):
    while True:
        slug = select("Choose a CAD project:", [(s, p.display_name) for s, p in projects.items()])
        if slug is None:
            return 0
        spec = projects[slug]
        module = load_project_module(spec)
        module.validate_project()
        app = extension(module)
        names = tuple(module.blueprints())
        blueprint = names[0] if len(names) == 1 else select(
            "Choose a blueprint:", [(b, b) for b in names], back=True)
        if blueprint is None:
            return 0
        if blueprint == "back":
            continue
        activities = [("export", "Make print files"), ("preview", "Preview in 3D")]
        if app:
            activities = app.activities(spec.commands)
        while True:
            action = select(spec.display_name, activities, back=True)
            if action is None:
                print("No files created.")
                return 0
            if action == "back":
                break
            if action == "preview":
                preview.preview(spec, blueprint, 3939)
                return 0
            if action == "export" and not app:
                export.export_blueprint(spec, blueprint, {})
                return 0
            result = app.interact(action, module, blueprint)
            if result == "back":
                continue
            if result == "quit":
                print("No files created.")
            return result if isinstance(result, int) else 0


def port_number(value):
    port = int(value)
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("port must be between 1 and 65535")
    return port


def preview_arguments(parser, *, inherit=False):
    parser.add_argument("--watch", action="store_true", default=argparse.SUPPRESS if inherit else False)
    parser.add_argument("--port", type=port_number, default=argparse.SUPPRESS if inherit else 3939)


class ProjectParser(argparse.ArgumentParser):
    """Load options only when argparse selects this project's subparser."""

    def __init__(self, *, spec, command, **kwargs):
        super().__init__(**kwargs)
        self.spec = spec
        self.command = command

    def parse_known_args(self, args=None, namespace=None):
        module = load_project_module(self.spec)
        app = extension(module)
        if self.command == "preview":
            preview_arguments(self, inherit=True)
        if self.command != "list":
            if app:
                app.configure(self.command, self)
            if self.command in ("export", "preview") or app.uses_design(self.command):
                self.add_argument("--blueprint", choices=tuple(module.blueprints()))
                for key, (flag, choices, help_text) in parameter_options(module).items():
                    self.add_argument(flag, dest=key, choices=choices, help=help_text)
        return super().parse_known_args(args, namespace)


def build_parser(projects):
    parser = argparse.ArgumentParser(prog="cad", description="Design, preview, export and validate CAD projects.")
    commands = parser.add_subparsers(dest="command")
    common = {"list": "List projects and options", "export": "Create STEP and STL files",
              "preview": "Show blueprint geometry and optionally watch source changes"}
    descriptions = dict(common)
    for spec in projects.values():
        descriptions.update(spec.commands)
    for name, description in descriptions.items():
        command = commands.add_parser(name, help=description)
        if name == "export":
            command.add_argument("--all", action="store_true", help="Export all default designs")
        if name == "preview":
            preview_arguments(command)
        choices = command.add_subparsers(dest="project", parser_class=ProjectParser)
        for slug, spec in projects.items():
            if name in common or name in spec.commands:
                choices.add_parser(slug, spec=spec, command=name)
    validate = commands.add_parser("validate", help="Validate existing STL meshes")
    validate.add_argument("path", type=Path, nargs="?", default=repo_root() / "build")
    return parser


def main(argv=None):
    try:
        argv = sys.argv[1:] if argv is None else argv
        projects = {} if argv[:1] == ["validate"] else discover_projects()
        parser = build_parser(projects)
        args = parser.parse_args(argv)
        if args.command is None:
            return interactive(projects)
        if args.command == "validate":
            return mesh.validate_path(args.path)
        slug = args.project
        if args.command == "list":
            if slug:
                module = load_project_module(projects[slug])
                app = extension(module)
                if app and hasattr(app, "print_options"):
                    app.print_options(module)
                    return 0
            export.list_projects({slug: projects[slug]} if slug else projects)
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
        spec = projects[slug]
        module = load_project_module(spec)
        app = extension(module)
        if args.command in spec.commands and not app.uses_design(args.command):
            return app.execute(args, module, None, {})
        values = {name: getattr(args, name) for name in parameter_options(module)
                  if getattr(args, name, None) is not None}
        if blueprint is None:
            available = tuple(module.blueprints())
            if len(available) == 1:
                blueprint = available[0]
            elif args.command == "export" and not values and not app:
                export.export_project(spec)
                return 0
            else:
                parser.error("Select a --blueprint")
        module.validate_project()
        if args.command == "preview":
            module.resolve_design(blueprint, values)
            action = preview.watch if args.watch else preview.preview
            action(spec, blueprint, args.port, values)
        elif args.command == "export" and not app:
            export.export_blueprint(spec, blueprint, values)
        else:
            return app.execute(args, module, blueprint, values)
        return 0
    except (KeyboardInterrupt, EOFError):
        print("\nCAD session closed.")
        return 130
    except (RuntimeError, OSError) as exc:
        print(f"CAD: {exc}", file=sys.stderr)
        return 1
    except (ValueError, TypeError) as exc:
        print(f"CAD: {exc}", file=sys.stderr)
        return 2
