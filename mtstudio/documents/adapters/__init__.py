"""Adapters: one small module per format. Importing this package registers the built-in ones.

Add a format by writing an `Adapter` subclass (see base.py) and calling `registry.register(MyAdapter())` from a module that is imported at
start. Nothing in the tools, the Brief or the workspace changes.
"""
from mtstudio.documents.adapters import registry
from mtstudio.documents.adapters.base import Adapter, Outline, Raw
from mtstudio.documents.adapters.mail import MailAdapter
from mtstudio.documents.adapters.markdown import MarkdownAdapter
from mtstudio.documents.adapters.record import RecordAdapter
from mtstudio.documents.adapters.structured import DocxAdapter, HtmlAdapter, ReqifAdapter
from mtstudio.documents.adapters.tabular import CsvAdapter, XlsxAdapter
from mtstudio.documents.adapters.text import TextAdapter

registry.register(MarkdownAdapter())
registry.register(TextAdapter())
registry.register(MailAdapter())
for adapter in (CsvAdapter(), XlsxAdapter(), DocxAdapter(), HtmlAdapter(), ReqifAdapter()):
    registry.register(adapter)
registry.set_record(RecordAdapter())

__all__ = ['Adapter', 'Outline', 'Raw', 'registry']
