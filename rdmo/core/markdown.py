import threading

from markdown import Markdown


class ThreadLocalMarkdown(threading.local):
    def __init__(self):
        self.parser = Markdown()

    def convert(self, text):
        return self.parser.reset().convert(text)


_markdown = ThreadLocalMarkdown()


def markdown(text):
    return _markdown.convert(text)
