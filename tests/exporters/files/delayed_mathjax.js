// Stands in for MathJax 2: typesets the Markdown cells two seconds after it loads, then runs the
// queued callbacks.
window.MathJax = (() => {
  const callbacks = [];
  let typeset = false;
  setTimeout(() => {
    for (const cell of document.querySelectorAll(".jp-RenderedMarkdown")) {
      cell.insertAdjacentHTML("beforeend", "<span class='typeset'>typeset</span>");
    }
    typeset = true;
    callbacks.splice(0).forEach((callback) => callback());
  }, 2000);
  return { Hub: { Queue: (callback) => (typeset ? callback() : callbacks.push(callback)) } };
})();
