"""Export to HTML after loading in a headless browser"""

# Copyright (c) IPython Development Team.
# Distributed under the terms of the Modified BSD License.

from traitlets import default

from .web_exporter import PLAYWRIGHT_INSTALLED, WebExporter  # noqa: F401

__all__ = ("WebHTMLExporter",)

SAVE_PAGE = r"""
() => {
  // Bokeh and other libraries render into shadow roots, which page.content() does not save.
  const roots = [document];
  for (let i = 0; i < roots.length; i++) {
    for (const element of roots[i].querySelectorAll("*")) {
      if (element.shadowRoot) {
        roots.push(element.shadowRoot);
      }
    }
  }
  const shadowRoots = roots.slice(1);
  const all = (selector) => roots.flatMap((root) => [...root.querySelectorAll(selector)]);
  // page.content() saves attributes, but scripts set form values as properties.
  for (const input of all("input")) {
    if (input.type === "checkbox" || input.type === "radio") {
      input.toggleAttribute("checked", input.checked);
    } else if (input.type !== "file" && input.type !== "password") {
      input.setAttribute("value", input.value);
    }
  }
  for (const option of all("option")) {
    option.toggleAttribute("selected", option.selected);
  }
  for (const textarea of all("textarea")) {
    textarea.textContent = textarea.value;
  }
  const cssText = (sheet) => [...sheet.cssRules].map((rule) => rule.cssText).join("\n");
  // Plotly adds its rules to the style sheet object and leaves the <style> element empty.
  for (const style of all("style")) {
    if (style.textContent.trim() === "" && style.sheet && style.sheet.cssRules.length > 0) {
      style.textContent = cssText(style.sheet);
    }
  }
  // Adopted sheets have no DOM node. They cascade after the root's ordinary styles.
  for (const root of roots) {
    for (const sheet of root.adoptedStyleSheets) {
      if (sheet.disabled) {
        continue;
      }
      const style = document.createElement("style");
      if (sheet.media.mediaText) {
        style.media = sheet.media.mediaText;
      }
      style.textContent = cssText(sheet);
      (root === document ? document.body : root).append(style);
    }
  }
  // Plotly sizes its SVG to this page; without a viewBox a narrower window cuts it off.
  for (const svg of all("svg:not(svg svg)")) {
    const width = Number(svg.getAttribute("width"));
    const height = Number(svg.getAttribute("height"));
    if (!svg.hasAttribute("viewBox") && width > 0 && height > 0) {
      svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    }
  }
  // page.content() saves a canvas without its drawing.
  for (const canvas of all("canvas")) {
    if (canvas.width === 0 || canvas.height === 0) {
      continue;
    }
    let source;
    try {
      source = canvas.toDataURL();
    } catch {
      // toDataURL() throws for a canvas that drew an image from another origin.
      continue;
    }
    const image = document.createElement("img");
    for (const name of canvas.getAttributeNames()) {
      image.setAttribute(name, canvas.getAttribute(name));
    }
    image.src = source;
    image.width = canvas.width;
    image.height = canvas.height;
    canvas.replaceWith(image);
  }
  // Handlers such as onload and onerror would run again in a browser that opens the file.
  for (const element of all("*")) {
    for (const name of element.getAttributeNames()) {
      if (name.startsWith("on") && name in element) {
        element.removeAttribute(name);
      }
    }
  }
  // The scripts already ran; a browser that opens the file would run them again.
  for (const script of all("script")) {
    script.remove();
  }
  // A declarative shadow root renders without scripts; getHTML() writes the nested ones.
  for (const root of shadowRoots) {
    if (root.host.getRootNode() === document) {
      const template = document.createElement("template");
      template.setAttribute("shadowrootmode", root.mode);
      template.innerHTML = root.getHTML({ shadowRoots });
      root.host.prepend(template);
    }
  }
}
"""


class WebHTMLExporter(WebExporter):
    """Writer designed to write to HTML files after rendering in a browser.

    This inherits from :class:`WebExporter`. It creates the HTML using the
    template machinery, then loads it in headless Chromium and saves the
    resulting page.
    """

    export_from_notebook = "HTML via Browser"

    @default("template_name")
    def _template_name_default(self):
        return "webhtml"

    def run_playwright(self, html, _postprocess=None):
        """Run playwright."""

        async def _save_page(page):
            await page.evaluate(SAVE_PAGE)
            return await page.content()

        return super().run_playwright(html, _postprocess=_postprocess or _save_page)
