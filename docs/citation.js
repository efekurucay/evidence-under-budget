const copy = document.querySelector('.citation button');
const citation = document.querySelector('.citation code');
copy.hidden = false;
copy.addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText(citation.textContent);
    copy.textContent = 'Copied';
  } catch {
    const range = document.createRange();
    range.selectNodeContents(citation);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    copy.textContent = 'Selected for copying';
  }
  setTimeout(() => { copy.textContent = 'Copy BibTeX'; }, 2500);
});
