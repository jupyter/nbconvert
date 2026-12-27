Customizing Syntax Highlighting
===============================

Under the hood, nbconvert uses pygments to highlight code. pdf, webpdf, html, and webhtml
exporting support changing the highlighting style.

Using Builtin styles
--------------------
Pygments has a number of builtin styles available. To use them, we just need to set the style setting
in the relevant preprocessor.

To change html, webhtml, and webpdf highlighting export with:

.. code-block:: bash

    jupyter nbconvert --to html notebook.ipynb --CSSHTMLHeaderPreprocessor.style=<name>

To set the highlighting style when exporting from Python, pass a traitlets
configuration to ``HTMLExporter`` before converting the notebook:

.. code-block:: python

    from pathlib import Path

    import nbformat
    from nbconvert import HTMLExporter
    from traitlets.config import Config

    config = Config()
    config.CSSHTMLHeaderPreprocessor.style = "monokai"
    exporter = HTMLExporter(config=config)

    notebook = nbformat.read("notebook.ipynb", as_version=4)
    html, _ = exporter.from_notebook_node(notebook)
    Path("notebook.html").write_text(html, encoding="utf-8")

To change pdf and latex highlighting export with:

.. code-block:: bash

    jupyter nbconvert --to pdf notebook.ipynb --LatexPreprocessor.style=<name>

where ``<name>`` is the name of the pygments style. Available styles may vary from system to system.
You can find all available styles with:

.. code-block:: bash

    pygmentize -L styles

from a terminal or

.. code-block:: python

    from pygments.styles import get_all_styles

    print(list(get_all_styles()))

from python.

You can preview all the styles from an environment that can display html like jupyter notebook with:

.. code-block:: python

    from pygments.styles import get_all_styles
    from pygments.formatters import Terminal256Formatter
    from pygments.lexers import PythonLexer
    from pygments import highlight

    code = """
    import os
    def function(test=1):
        if test in [3,4]:
          print(test)
    """
    for style in get_all_styles():
        highlighted_code = highlight(code, PythonLexer(), Terminal256Formatter(style=style))
        print(f"{style}:\n{highlighted_code}")

Making your own styles
----------------------
To make your own style you must subclass ``pygments.styles.Style``, and then you must register your new style with Pygments using
their plugin system. This is explained in detail in the `Pygments documentation <http://pygments.org/docs/styles/>`_.
