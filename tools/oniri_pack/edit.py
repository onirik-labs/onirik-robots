"""Change single values in a YAML text and leave every other character as it is, comments too.

PyYAML says where in the text each value stands. A value is replaced there, and the result is read again by the caller, who compares it with
the data that it expects."""
import yaml

from oniri_gen.robot import SourceError


class Text:
    def __init__(self, text):
        self.text = text

    def set(self, pointer, value):
        node = self._node(pointer)
        if isinstance(node, yaml.CollectionNode) and not node.flow_style:
            raise SourceError(f"{pointer}: this is a whole block; set the values in it one by one")
        self._replace(node.start_mark.index, node.end_mark.index, _flow(value))

    def add(self, pointer, value):
        parent, key = self._parent(pointer)
        if isinstance(parent, yaml.SequenceNode):
            if not parent.flow_style or key != "-":
                raise SourceError(f"{pointer}: to add to a list, end the pointer with /-")
            last = parent.value[-1].end_mark.index if parent.value else parent.start_mark.index + 1
            return self._replace(last, last, (", " if parent.value else "") + _flow(value))
        if self._find(parent, key):
            raise SourceError(f"{pointer} is already there: use set")
        if parent.flow_style:
            last = parent.value[-1][1].end_mark.index if parent.value else parent.start_mark.index + 1
            return self._replace(last, last, f"{', ' if parent.value else ' '}{_flow({key: value})[1:-1]}")
        indent = " " * parent.value[0][0].start_mark.column
        lines = yaml.safe_dump({key: value}, default_flow_style=None, sort_keys=False, allow_unicode=True, width=10**6).splitlines()
        end = self._line_end(_last(parent))
        self._replace(end, end, "".join(f"\n{indent}{line}" for line in lines))

    def remove(self, pointer):
        parent, key = self._parent(pointer)
        if isinstance(parent, yaml.SequenceNode):
            items, at = [(item, item) for item in parent.value], int(key)
        else:
            items, at = parent.value, next((i for i, (name, _) in enumerate(parent.value) if name.value == key), None)
        if at is None or not 0 <= at < len(items):
            raise SourceError(f"{pointer} is not in robot.yaml")
        if not parent.flow_style:
            if len(items) == 1:
                raise SourceError(f"{pointer}: it is the only value of its block; remove the block")
            start = self.text.rfind("\n", 0, items[at][0].start_mark.index)
            return self._replace(start, self._line_end(_last(items[at][1])), "")
        if at:
            return self._replace(items[at - 1][1].end_mark.index, items[at][1].end_mark.index, "")
        self._replace(items[0][0].start_mark.index, items[1][0].start_mark.index if len(items) > 1 else items[0][1].end_mark.index, "")

    def _replace(self, start, end, new):
        self.text = self.text[:start] + new + self.text[end:]

    def _line_end(self, index):
        end = self.text.find("\n", index)
        return len(self.text) if end < 0 else end

    def _parent(self, pointer):
        if not pointer.startswith("/") or pointer.endswith("/"):
            raise SourceError(f"{pointer!r} is not a pointer such as /components/battery/mount/xyz_m/0")
        above, _, key = pointer.rpartition("/")
        parent = self._node(above)
        if not isinstance(parent, yaml.CollectionNode):
            raise SourceError(f"{above} holds one value, so nothing can be in it")
        return parent, key

    def _node(self, pointer):
        node = yaml.compose(self.text, yaml.SafeLoader)
        for key in pointer.split("/")[1:]:
            node = self._find(node, key)
            if node is None:
                raise SourceError(f"{pointer} is not in robot.yaml")
        return node

    @staticmethod
    def _find(node, key):
        if isinstance(node, yaml.SequenceNode):
            return node.value[int(key)] if key.isdigit() and int(key) < len(node.value) else None
        if isinstance(node, yaml.MappingNode):
            return next((value for name, value in node.value if name.value == key), None)
        return None


def _flow(value):
    """As one line. YAML ends a lone value with a line of three dots."""
    return yaml.safe_dump(value, default_flow_style=True, sort_keys=False, allow_unicode=True, width=10**6).removesuffix("...\n").strip()


def _last(node):
    """Where the text of a node ends. The end mark of a block is after the comments and empty lines that follow it."""
    if isinstance(node, yaml.ScalarNode) or node.flow_style or not node.value:
        return node.end_mark.index
    last = node.value[-1]
    return _last(last[1] if isinstance(node, yaml.MappingNode) else last)
