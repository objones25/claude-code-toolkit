# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright==1.65.2", "pyyaml==6.0.2"]
# ///
"""Sign one person up through a web form.

Input: {"name": ..., "email": ..., "answers": {"<residue id>": "<value>"}}
The script fills the fields listed in config.yaml. Required questions it does not know become residue, and it
does not submit until they are answered. Sign in once with: uv run --script run.py --sign-in
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import yaml
from playwright.sync_api import Locator, Page, sync_playwright
from playwright.sync_api import TimeoutError as PlaywrightTimeout

CONFIG = Path(__file__).with_name("config.yaml")
ACTION_TIMEOUT_MS = 10_000
HTML_LENGTH_MAX = 500
TEXT_TYPES = {"text", "email", "tel", "url", "number", "date", "search", "textarea"}


class BadInput(Exception):
    """The input cannot be used. Exits 2."""


class Drift(Exception):
    """The site is not what config.yaml describes. Exits 3, before any action."""

    def __init__(self, check: str, expected: str, found: str) -> None:
        super().__init__(check)
        self.detail = {"check": check, "expected": expected, "found": found}


def profile_folder(site: str) -> Path:
    """Holds cookies, so it lives outside the scripts repository."""
    default = Path.home() / ".local" / "state" / "scriptify" / "profiles"
    folder = Path(os.environ.get("SCRIPTIFY_PROFILES", default)) / site
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    return folder


def parse_input(data: dict, config: dict) -> dict[str, str]:
    """Return the value for each form field the input covers, answers included."""
    missing = [key for key in config["fields"] if not isinstance(data.get(key), str) or not data[key].strip()]
    if missing:
        raise BadInput(f"input needs text for: {', '.join(missing)}")
    values = {field: data[key] for key, field in config["fields"].items()}
    answers = {name: value for name, value in data.get("answers", {}).items() if name not in values}
    return {**values, **answers}


def open_page(page: Page, config: dict, path: str) -> None:
    response = page.goto(config["base_url"] + path)
    if response is None or not response.ok:
        raise Drift("page_status", f"{path} loads", f"HTTP {response.status if response else 'no response'}")
    if page.locator(config["signed_out"]).count():
        raise Drift("signed_in", "a signed-in page", "the sign-in page; the user signs in with --sign-in")


def is_signed_up(page: Page, config: dict, email: str) -> bool:
    """Look the person up in the list of signups. A list that cannot be read is drift, never 'not signed up'."""
    open_page(page, config, config["done_path"])
    items, empty = page.locator(config["done_item"]), page.locator(config["done_empty"])
    try:
        items.or_(empty).first.wait_for()
    except PlaywrightTimeout:
        raise Drift("done_list", "a list of signups, or the message that there are none", "neither") from None
    return email.strip().casefold() in {text.strip().casefold() for text in items.all_inner_texts()}


def field_named(form: Locator, name: str) -> Locator:
    return form.locator(f"[name={json.dumps(name)}]")


def check_form(page: Page, config: dict) -> Locator:
    """Check every selector this script relies on, and return the form."""
    checks = [("form", page.locator(config["form"])), ("submit", page.locator(config["submit"]))]
    form = page.locator(config["form"])
    checks += [(f"field_{key}", field_named(form, name)) for key, name in config["fields"].items()]
    for check, found in checks:
        if found.count() != 1:
            raise Drift(check, "one match", f"{found.count()} matches")
    return form


def find_questions(form: Locator, values: dict[str, str]) -> list[dict]:
    """Required questions with no value, or of a type this script cannot fill."""
    residue = {}
    for number, question in enumerate(form.locator("[required]").all(), start=1):
        name = question.get_attribute("name") or f"unnamed-{number}"
        kind = question.evaluate("node => node.tagName === 'INPUT' ? node.type : node.tagName.toLowerCase()")
        fillable = bool(question.get_attribute("name")) and (kind in TEXT_TYPES or kind == "select")
        if fillable and values.get(name):
            continue
        label = question.evaluate("node => node.labels && node.labels.length ? node.labels[0].innerText : ''")
        residue[name] = {
            "id": name,
            "kind": "unanswered_required_question" if fillable else "unsupported_field_type",
            "step": f"fill_{name}",
            "reason": "required, and neither the input nor config.yaml covers it" if fillable else f"this script cannot fill it (type {kind})",
            "context": {"label": label, "type": kind,
                        "html_snippet": question.evaluate("node => node.outerHTML")[:HTML_LENGTH_MAX]},
        }
    return list(residue.values())


def submit(page: Page, form: Locator, config: dict, values: dict[str, str]) -> None:
    for name, value in values.items():
        question = field_named(form, name)
        if question.evaluate("node => node.tagName") == "SELECT":
            question.select_option(value)
        else:
            question.fill(value)
    page.locator(config["submit"]).click()
    page.locator(config["confirmation"]).wait_for()


def sign_up(page: Page, config: dict, values: dict[str, str], *, dry_run: bool) -> int:
    if is_signed_up(page, config, values[config["fields"]["email"]]):
        return emit("planned", 0) if dry_run else emit("complete", 0)
    open_page(page, config, config["form_path"])
    form = check_form(page, config)
    unknown = [name for name in values if field_named(form, name).count() == 0]
    if unknown:
        raise BadInput(f"no question on the form is named: {', '.join(unknown)}")
    residue = find_questions(form, values)
    steps = [{"step": f"fill_{name}", "detail": value} for name, value in values.items()] + [{"step": "submit", "detail": ""}]
    if dry_run:
        return emit("planned", 0, planned=steps, residue=residue)
    if residue:
        return emit("partial", 4, residue=residue)
    submit(page, form, config, values)
    return emit("complete", 0, done=steps)


def emit(status: str, code: int, **fields) -> int:
    print(json.dumps({"status": status, "done": [], "planned": [], "residue": [], "drift": [], "error": None, **fields}))
    return code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--input", type=Path)
    mode.add_argument("--sign-in", action="store_true", help="open a window for the user to sign in, then close it")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    try:
        values = {} if args.sign_in else parse_input(json.loads(args.input.read_text(encoding="utf-8")), config)
    except BadInput as error:
        return emit("error", 2, error=str(error))

    with sync_playwright() as playwright:
        context = playwright.chromium.launch_persistent_context(profile_folder(config["site"]), headless=not args.sign_in)
        context.set_default_timeout(ACTION_TIMEOUT_MS)
        page = context.pages[0] if context.pages else context.new_page()
        if args.sign_in:
            page.goto(config["base_url"] + config["form_path"])
            page.wait_for_event("close", timeout=0)
            return 0
        try:
            return sign_up(page, config, values, dry_run=args.dry_run)
        except BadInput as error:
            return emit("error", 2, error=str(error))
        except Drift as drift:
            return emit("drift", 3, drift=[drift.detail])
        finally:
            context.close()


if __name__ == "__main__":
    sys.exit(main())
