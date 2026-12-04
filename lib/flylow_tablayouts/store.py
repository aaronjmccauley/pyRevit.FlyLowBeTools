# -*- coding: utf-8 -*-
"""Where saved tab layouts live: one JSON file per user. Pure Python.

    %APPDATA%\\pyRevit\\FlyLowBeTools\\tab_layouts.json

Layouts are personal (they depend on your monitors and how you like to
work), so they stay on your machine, not in the model. The file holds
every project's layouts, keyed by layout.project_key:

    {"version": 1,
     "projects": {key: {"title": u"Tower A", "layouts": {name: layout}}}}
"""
import io
import json
import os

VERSION = 1
FILE_NAME = "tab_layouts.json"


def default_path():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "pyRevit", "FlyLowBeTools", FILE_NAME)


def _empty():
    return {"version": VERSION, "projects": {}}


def load(path):
    """Every saved layout, or an empty store when the file is missing.
    A damaged file raises ValueError so it's never silently overwritten."""
    if not os.path.isfile(path):
        return _empty()
    with io.open(path, encoding="utf-8") as handle:
        text = handle.read()
    if not text.strip():
        return _empty()
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ValueError(u"Couldn't read {0}: {1}".format(path, exc))
    if not isinstance(data, dict) or not isinstance(
            data.get("projects"), dict):
        raise ValueError(u"{0} isn't a Tab Layouts file.".format(path))
    return data


def save(path, data):
    """Write the store, through a temporary file so a crash mid-write
    can't leave half a file behind."""
    folder = os.path.dirname(path)
    if folder and not os.path.isdir(folder):
        os.makedirs(folder)
    text = json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False)
    if not isinstance(text, type(u"")):
        text = text.decode("utf-8")
    temp = path + ".tmp"
    with io.open(temp, "w", encoding="utf-8") as handle:
        handle.write(text)
    if os.path.exists(path):
        os.remove(path)
    os.rename(temp, path)


def layouts(data, key):
    """{name: layout} for one project (a live dict: edit, then save)."""
    project = data["projects"].get(key)
    return project["layouts"] if project else {}


def sorted_names(data, key):
    return sorted(layouts(data, key), key=lambda n: n.lower())


def put(data, key, project_title, name, layout):
    project = data["projects"].setdefault(
        key, {"title": project_title, "layouts": {}})
    project["title"] = project_title
    item = dict(layout)
    item["name"] = name
    project["layouts"][name] = item
    return item


def delete(data, key, name):
    project = data["projects"].get(key)
    if not project or name not in project["layouts"]:
        return False
    del project["layouts"][name]
    if not project["layouts"]:
        del data["projects"][key]
    return True
