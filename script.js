// Small client-side helper: confirm before leaving the admin moderation page.
document.querySelectorAll(".danger-button").forEach((button) => {
  button.addEventListener("click", (event) => {
    if (!confirm("Reject this uploaded resource?")) event.preventDefault();
  });
});
