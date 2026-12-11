// Stands in for the widget manager: renders each view two seconds after it loads, in the
// element that the widget manager inserts before the view.
setTimeout(() => {
  for (const view of document.querySelectorAll('script[type="application/vnd.jupyter.widget-view+json"]')) {
    const area = document.createElement("div");
    area.className = "widget-subarea";
    area.innerHTML = "<b class='rendered'>rendered</b>";
    view.parentElement.insertBefore(area, view);
  }
}, 2000);
