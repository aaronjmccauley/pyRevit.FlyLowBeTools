"""Review dialog wording that's worth testing. Pure Python."""


def plural(n, word):
    return u"{0} {1}{2}".format(n, word, u"" if n == 1 else u"s")


def cascade_text(cascade, limit=5):
    """One line naming what Revit deletes along with the marked rows, from
    {category name: count}, or u"" when nothing else goes."""
    if not cascade:
        return u""
    total = sum(cascade.values())
    parts = [u"{0} {1}".format(n, name) for name, n in
             sorted(cascade.items(), key=lambda kv: (-kv[1], kv[0]))]
    shown = u", ".join(parts[:limit]) + (u", ..." if len(parts) > limit
                                         else u"")
    return (u"Revit also deletes {0} that depend on the marked rows: {1}. "
            u"Check this before saving.".format(
                plural(total, u"other element"), shown))
