"""Module containing a preprocessor that removes metadata from code cells"""

# Copyright (c) IPython Development Team.
# Distributed under the terms of the Modified BSD License.

from traitlets import Bool, Set

from .base import Preprocessor

# A mask as a tree of keys: each key maps to the keys preserved below it, or
# to None when the whole value is preserved.
MaskTree = dict[str, "MaskTree | None"]


class ClearMetadataPreprocessor(Preprocessor):
    """
    Removes all the metadata from all code cells in a notebook.
    """

    clear_cell_metadata = Bool(
        True,
        help=("Flag to choose if cell metadata is to be cleared in addition to notebook metadata."),
    ).tag(config=True)
    clear_notebook_metadata = Bool(
        True,
        help=("Flag to choose if notebook metadata is to be cleared in addition to cell metadata."),
    ).tag(config=True)
    preserve_nb_metadata_mask = Set(
        [("language_info", "name")],
        help=(
            "Indicates the key paths to preserve when deleting metadata "
            "across both cells and notebook metadata fields. Tuples of "
            "keys can be passed to preserved specific nested values"
        ),
    ).tag(config=True)
    preserve_cell_metadata_mask = Set(
        help=(
            "Indicates the key paths to preserve when deleting metadata "
            "across both cells and notebook metadata fields. Tuples of "
            "keys can be passed to preserved specific nested values"
        )
    ).tag(config=True)

    def current_key(self, mask_key):
        """Get the current key for a mask key."""
        if isinstance(mask_key, str):
            return mask_key
        if len(mask_key) == 0:
            # Safeguard
            return None
        return mask_key[0]

    def mask_paths(self, mask):
        """Get the key paths of a mask.

        A mask entry is a key or a nested sequence of keys, so
        ``("a", "b")`` and ``("a", ("b",))`` both mean "keep ``b`` under
        ``a``". Entries are flattened into tuples of keys so that masks of
        any depth can be handled the same way.
        """
        paths = []
        for entry in mask:
            path = []
            current = entry
            while True:
                key = self.current_key(current)
                if key is not None:
                    path.append(key)
                if isinstance(current, str) or len(current) < 2:
                    break
                rest = current[1:]
                current = rest[0] if len(rest) == 1 else rest
            if path:
                paths.append(tuple(path))
        return paths

    def mask_tree(self, mask) -> MaskTree:
        """Get the mask as a tree of keys.

        Each key maps to the tree of the keys preserved below it, or to
        ``None`` when the whole value is preserved. Sibling keys under the
        same parent are all kept, and a key preserved whole stays whole.
        """
        tree: MaskTree = {}
        for path in self.mask_paths(mask):
            node = tree
            for key in path[:-1]:
                child = node.get(key)
                if not isinstance(child, dict):
                    child = {}
                    node[key] = child
                node = child
            node.setdefault(path[-1], None)
        return tree

    def nested_filter(self, items, mask):
        """Get the nested filter for items given a mask."""
        return self._filter_items(items, self.mask_tree(mask))

    def _filter_items(self, items, tree: MaskTree):
        """Filter items against a mask tree."""
        for k, v in items:
            if k not in tree:
                continue
            subtree = tree[k]
            if subtree is None:
                yield k, v
            elif isinstance(v, dict):
                yield k, dict(self._filter_items(v.items(), subtree))

    def preprocess_cell(self, cell, resources, cell_index):
        """
        All the code cells are returned with an empty metadata field.
        """
        if self.clear_cell_metadata and cell.cell_type == "code":  # noqa: SIM102
            # Remove metadata
            if "metadata" in cell:
                cell.metadata = dict(
                    self.nested_filter(cell.metadata.items(), self.preserve_cell_metadata_mask)
                )
        return cell, resources

    def preprocess(self, nb, resources):
        """
        Preprocessing to apply on each notebook.

        Must return modified nb, resources.

        Parameters
        ----------
        nb : NotebookNode
            Notebook being converted
        resources : dictionary
            Additional resources used in the conversion process.  Allows
            preprocessors to pass variables into the Jinja engine.
        """
        nb, resources = super().preprocess(nb, resources)
        if self.clear_notebook_metadata and "metadata" in nb:
            nb.metadata = dict(
                self.nested_filter(nb.metadata.items(), self.preserve_nb_metadata_mask)
            )
        return nb, resources
