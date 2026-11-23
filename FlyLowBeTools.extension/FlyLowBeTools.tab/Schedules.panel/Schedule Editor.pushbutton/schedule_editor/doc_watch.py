# -*- coding: utf-8 -*-
"""Watches the bound document for changes, closing and view switches.

Subscribe and unsubscribe only from a valid API context (the launching
script or the bridge handler).
"""
from System import EventHandler

from Autodesk.Revit.DB.Events import (
    DocumentChangedEventArgs, DocumentClosingEventArgs,
)
from Autodesk.Revit.UI.Events import ViewActivatedEventArgs

from schedule_editor import config
from schedule_editor.revit_common import eid_value
from schedule_editor.revit_reader import is_eligible

OWN_OPERATIONS = ("TransactionCommitted", "TransactionRolledBack",
                  "TransactionGroupRolledBack")


class DocWatch(object):
    """Calls on_stale(text), on_lock(reason), on_unlock() and
    on_schedule(id, name) when an editable schedule becomes active."""

    def __init__(self, uiapp, doc, on_stale, on_lock, on_unlock,
                 on_schedule=None):
        self.uiapp = uiapp
        self.doc = doc
        self.on_stale = on_stale
        self.on_lock = on_lock
        self.on_unlock = on_unlock
        self.on_schedule = on_schedule
        self.loaded_ids = set()
        self.subscribed = False
        # One delegate each: IronPython only removes the exact instance added.
        self._changed = EventHandler[DocumentChangedEventArgs](self._on_changed)
        self._closing = EventHandler[DocumentClosingEventArgs](self._on_closing)
        self._activated = EventHandler[ViewActivatedEventArgs](
            self._on_activated)

    def subscribe(self):
        app = self.uiapp.Application
        app.DocumentChanged += self._changed
        app.DocumentClosing += self._closing
        self.uiapp.ViewActivated += self._activated
        self.subscribed = True

    def unsubscribe(self):
        if not self.subscribed:
            return
        app = self.uiapp.Application
        app.DocumentChanged -= self._changed
        app.DocumentClosing -= self._closing
        self.uiapp.ViewActivated -= self._activated
        self.subscribed = False

    def _is_bound(self, doc):
        try:
            return doc is not None and doc.Equals(self.doc)
        except Exception:
            return False

    def _on_changed(self, sender, args):
        try:
            if not self._is_bound(args.GetDocument()):
                return
            operation = str(args.Operation)
            names = list(args.GetTransactionNames())
            if operation in OWN_OPERATIONS and names and all(
                    n.startswith(config.TRANSACTION_PREFIX) for n in names):
                return
            if operation in ("TransactionRolledBack",
                             "TransactionGroupRolledBack"):
                return
            touched = set(eid_value(i) for i in args.GetModifiedElementIds())
            touched.update(eid_value(i) for i in args.GetDeletedElementIds())
            added = args.GetAddedElementIds().Count
            if added or (touched & self.loaded_ids):
                verb = {"TransactionUndone": u"Undo in Revit",
                        "TransactionRedone": u"Redo in Revit"}.get(
                            operation, u"'{0}'".format(u", ".join(names)))
                self.on_stale(u"The model changed ({0}). Refresh to see "
                              u"current values.".format(verb))
        except Exception:
            pass

    def _on_closing(self, sender, args):
        if self._is_bound(args.Document):
            self.on_lock(u"closed")

    def _on_activated(self, sender, args):
        if not self._is_bound(args.Document):
            self.on_lock(u"inactive")
            return
        self.on_unlock()
        try:
            view = args.CurrentActiveView
            if self.on_schedule is not None and is_eligible(view):
                self.on_schedule(eid_value(view.Id), view.Name)
        except Exception:
            pass
