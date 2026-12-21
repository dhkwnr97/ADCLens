// Keep the page in English regardless of the browser's native file input language.
for (const input of document.querySelectorAll(".picker input")) {
  const output = input.parentElement.querySelector("output");
  const update = () => {
    output.textContent = input.files[0]?.name || "No file selected";
    input.setCustomValidity(input.files.length ? "" : "Choose an Excel workbook (.xlsx).");
  };
  input.addEventListener("change", update);
  window.addEventListener("pageshow", update);
  update();
}
