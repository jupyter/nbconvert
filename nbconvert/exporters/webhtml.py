"""Export to HTML after loading in a headless browser"""

# Copyright (c) IPython Development Team.
# Distributed under the terms of the Modified BSD License.

from traitlets import default

from .web_exporter import PLAYWRIGHT_INSTALLED, WebExporter  # noqa: F401

__all__ = ("WebHTMLExporter",)

SAVE_PAGE = r"""
() => {
  // page.content() saves attributes, but scripts set form values as properties.
  for (const input of document.querySelectorAll("input")) {
    if (input.type === "checkbox" || input.type === "radio") {
      input.toggleAttribute("checked", input.checked);
    } else if (input.type !== "file" && input.type !== "password") {
      input.setAttribute("value", input.value);
    }
  }
  for (const option of document.querySelectorAll("option")) {
    option.toggleAttribute("selected", option.selected);
  }
  for (const textarea of document.querySelectorAll("textarea")) {
    textarea.textContent = textarea.value;
  }
  // Plotly adds its rules to the style sheet object and leaves the <style> element empty.
  for (const style of document.querySelectorAll("style")) {
    if (style.textContent.trim() === "" && style.sheet && style.sheet.cssRules.length > 0) {
      style.textContent = [...style.sheet.cssRules].map((rule) => rule.cssText).join("\n");
    }
  }
  // page.content() saves a canvas without its drawing.
  for (const canvas of document.querySelectorAll("canvas")) {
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
  for (const element of document.querySelectorAll("*")) {
    for (const name of element.getAttributeNames()) {
      if (name.startsWith("on") && name in element) {
        element.removeAttribute(name);
      }
    }
  }
  // The scripts already ran; a browser that opens the file would run them again.
  for (const script of document.querySelectorAll("script")) {
    script.remove();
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
