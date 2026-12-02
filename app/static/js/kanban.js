/**
 * Vanilla JS Drag-and-Drop Kanban Board for Leads Pipeline.
 */
import { apiRequest } from "./api.js";
import { showToast } from "./toast.js";

document.addEventListener("DOMContentLoaded", () => {
  const board = document.getElementById("kanban-board");
  if (!board) return;

  let draggedCard = null;

  board.querySelectorAll(".kanban-card").forEach((card) => {
    card.addEventListener("dragstart", (event) => {
      draggedCard = card;
      event.dataTransfer.effectAllowed = "move";
      event.dataTransfer.setData("text/plain", card.dataset.leadId || "");
      card.style.opacity = "0.5";
    });

    card.addEventListener("dragend", () => {
      card.style.opacity = "1";
      draggedCard = null;
      board.querySelectorAll(".kanban-col").forEach((col) => {
        col.classList.remove("drag-over");
      });
    });
  });

  board.querySelectorAll(".kanban-col").forEach((col) => {
    col.addEventListener("dragover", (event) => {
      event.preventDefault();
      col.classList.add("drag-over");
    });

    col.addEventListener("dragleave", () => {
      col.classList.remove("drag-over");
    });

    col.addEventListener("drop", async (event) => {
      event.preventDefault();
      col.classList.remove("drag-over");
      if (!draggedCard) return;

      const leadId = draggedCard.dataset.leadId;
      const targetStage = col.dataset.stage;
      const sourceCol = draggedCard.closest(".kanban-col");
      if (!leadId || !targetStage || sourceCol === col) return;

      const targetList = col.querySelector(".kanban-list");
      try {
        await apiRequest(`/api/v1/leads/${leadId}/stage`, {
          method: "PATCH",
          body: JSON.stringify({ stage: targetStage }),
        });
        targetList.appendChild(draggedCard);
        showToast(`Moved lead to ${targetStage}`, "success", "Pipeline Updated");
      } catch (err) {
        // Error toast already displayed by apiRequest; keep card in original column
      }
    });
  });

  const undoBtn = document.getElementById("undo-action-btn");
  if (undoBtn) {
    undoBtn.addEventListener("click", async () => {
      try {
        const res = await apiRequest("/api/v1/undo", { method: "POST" });
        showToast(res.data?.message || "Last action undone.", "success", "Undo");
        window.location.reload();
      } catch (err) {
        // Toast handled by apiRequest
      }
    });
  }
});
