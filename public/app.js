(() => {
  const rows = Array.from(document.querySelectorAll("[data-index-item]"));
  const sections = Array.from(document.querySelectorAll("[data-section-group]"));
  const filterBar = document.getElementById("filter-bar");
  const filterInput = document.getElementById("index-filter");
  const filterStatus = document.getElementById("filter-status");
  const filterClose = document.getElementById("filter-close");
  const filterToggle = document.getElementById("filter-toggle");
  const emptyState = document.getElementById("empty-state");

  if (rows.length === 0) {
    return;
  }

  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const canHover = window.matchMedia("(hover: hover)");
  let activeIndex = -1;

  function getVisibleRows() {
    return rows.filter((row) => !row.hidden);
  }

  function clearActiveRow() {
    rows.forEach((row) => row.classList.remove("is-active"));
    activeIndex = -1;
  }

  function setActiveRow(nextIndex, shouldFocus) {
    const visible = getVisibleRows();
    if (visible.length === 0) {
      clearActiveRow();
      return;
    }

    const bounded = (nextIndex + visible.length) % visible.length;
    rows.forEach((row) => row.classList.remove("is-active"));
    activeIndex = bounded;

    const targetRow = visible[activeIndex];
    targetRow.classList.add("is-active");
    targetRow.scrollIntoView({
      block: "nearest",
      behavior: reducedMotion.matches ? "auto" : "smooth",
    });

    if (shouldFocus) {
      const link = targetRow.querySelector(".row-primary");
      if (link) {
        link.focus({ preventScroll: true });
      }
    }
  }

  function applyFilter(rawQuery) {
    const query = rawQuery.trim().toLowerCase();
    let visibleCount = 0;

    rows.forEach((row) => {
      const haystack = (
        row.getAttribute("data-search") ||
        row.textContent ||
        ""
      ).toLowerCase();
      const matched = query === "" || haystack.includes(query);
      row.hidden = !matched;
      if (matched) {
        visibleCount += 1;
      }
    });

    sections.forEach((section) => {
      const hasVisible = section.querySelector("[data-index-item]:not([hidden])");
      section.hidden = !hasVisible;
    });

    if (emptyState) {
      emptyState.hidden = visibleCount > 0;
    }

    if (filterStatus) {
      filterStatus.textContent =
        query === "" ? "" : `${visibleCount} of ${rows.length}`;
    }

    clearActiveRow();
  }

  function openFilter() {
    if (!filterBar || !filterInput) {
      return;
    }
    filterBar.hidden = false;
    if (filterToggle) {
      filterToggle.setAttribute("aria-expanded", "true");
    }
    filterInput.focus();
    filterInput.select();
  }

  function closeFilter() {
    if (!filterBar || !filterInput) {
      return;
    }
    filterInput.value = "";
    applyFilter("");
    filterBar.hidden = true;
    if (filterToggle) {
      filterToggle.setAttribute("aria-expanded", "false");
    }
  }

  // Subtle pointer sheen along hairline rows on pointer devices
  if (canHover.matches && !reducedMotion.matches) {
    rows.forEach((row) => {
      row.addEventListener("pointermove", (event) => {
        const rect = row.getBoundingClientRect();
        row.style.setProperty("--mx", `${event.clientX - rect.left}px`);
        row.style.setProperty("--my", `${event.clientY - rect.top}px`);
      });
    });
  }

  rows.forEach((row) => {
    const primaryLink = row.querySelector(".row-primary");
    if (!primaryLink) {
      return;
    }
    primaryLink.addEventListener("focus", () => {
      const visible = getVisibleRows();
      const idx = visible.indexOf(row);
      if (idx !== -1) {
        rows.forEach((item) => item.classList.remove("is-active"));
        row.classList.add("is-active");
        activeIndex = idx;
      }
    });
  });

  if (filterInput) {
    filterInput.addEventListener("input", () => {
      applyFilter(filterInput.value);
    });

    filterInput.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        event.preventDefault();
        closeFilter();
      } else if (event.key === "ArrowDown") {
        event.preventDefault();
        setActiveRow(0, true);
      }
    });
  }

  if (filterClose) {
    filterClose.addEventListener("click", closeFilter);
  }

  if (filterToggle) {
    filterToggle.addEventListener("click", () => {
      if (filterBar && filterBar.hidden) {
        openFilter();
      } else {
        closeFilter();
      }
    });
  }

  document.addEventListener("keydown", (event) => {
    if (event.metaKey || event.ctrlKey || event.altKey) {
      return;
    }

    const activeEl = document.activeElement;
    const isTyping =
      activeEl instanceof HTMLInputElement ||
      activeEl instanceof HTMLTextAreaElement ||
      activeEl instanceof HTMLSelectElement ||
      (activeEl instanceof HTMLElement && activeEl.isContentEditable);

    if (event.key === "/" && !isTyping) {
      event.preventDefault();
      openFilter();
      return;
    }

    if (event.key === "Escape") {
      if (filterBar && !filterBar.hidden) {
        event.preventDefault();
        closeFilter();
      } else if (activeIndex !== -1) {
        clearActiveRow();
      }
      return;
    }

    if (isTyping) {
      return;
    }

    if (event.key === "j") {
      event.preventDefault();
      setActiveRow(activeIndex === -1 ? 0 : activeIndex + 1, true);
    } else if (event.key === "k") {
      event.preventDefault();
      setActiveRow(activeIndex <= 0 ? getVisibleRows().length - 1 : activeIndex - 1, true);
    }
  });
})();
