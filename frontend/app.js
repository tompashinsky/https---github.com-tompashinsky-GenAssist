const uploadForm = document.querySelector("#upload-form");
const fileInput = document.querySelector("#document-file");
const fileName = document.querySelector("#file-name");
const uploadStatus = document.querySelector("#upload-status");
const analyzeButton = document.querySelector("#analyze-button");
const uploadSpinner = document.querySelector("#upload-spinner");
const analyzeLabel = document.querySelector("#analyze-label");
const archiveList = document.querySelector("#archive-list");
const archiveEmpty = document.querySelector("#archive-empty");
const archiveCount = document.querySelector("#archive-count");
const archiveStatus = document.querySelector("#archive-status");
const resultsEmpty = document.querySelector("#results-empty");
const resultsContent = document.querySelector("#results-content");
const chatForm = document.querySelector("#chat-form");
const chatInput = document.querySelector("#chat-message");
const chatMessages = document.querySelector("#chat-messages");

fileInput.addEventListener("change", () => {
  fileName.textContent = fileInput.files?.[0]?.name ?? "";
});

uploadForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = fileInput.files?.[0];
  if (!file) {
    showStatus(uploadStatus, "Choose an image or PDF to analyze.", true);
    return;
  }

  const formData = new FormData();
  formData.append("file", file);
  const context = document.querySelector("#historical-context").value.trim();
  if (context) formData.append("context", context);

  setUploadLoading(true);
  hideStatus(uploadStatus);
  try {
    const response = await fetch("/api/documents/analyze", {
      method: "POST",
      body: formData,
    });
    const data = await readResponse(response);
    renderDocument(data.extraction, data.document_id);
    showStatus(uploadStatus, "Record analyzed and saved.", false);
    await loadDocuments();
  } catch (error) {
    showStatus(uploadStatus, error.message, true);
  } finally {
    setUploadLoading(false);
  }
});

async function loadDocuments() {
  archiveStatus.textContent = "Loading saved records…";
  try {
    const response = await fetch("/api/documents");
    const documents = await readResponse(response);
    renderArchive(documents);
    archiveStatus.textContent = "";
  } catch (error) {
    archiveStatus.textContent = error.message;
  }
}

function renderArchive(documents) {
  archiveList.replaceChildren();
  archiveCount.textContent = String(documents.length);
  archiveEmpty.classList.toggle("hidden", documents.length > 0);

  for (const document of documents) {
    const item = window.document.createElement("li");
    const button = window.document.createElement("button");
    button.type = "button";
    button.className =
      "w-full rounded-xl border border-archive-line px-3 py-3 text-left transition hover:border-archive-olive hover:bg-archive-paper focus:outline-none focus:ring-2 focus:ring-archive-olive/30";
    const title = window.document.createElement("span");
    title.className = "block truncate text-sm font-semibold text-archive-ink";
    title.textContent = document.filename;
    const details = window.document.createElement("span");
    details.className = "mt-1 flex justify-between gap-2 text-xs text-stone-500";
    const type = window.document.createElement("span");
    type.className = "truncate";
    type.textContent = document.document_type;
    const people = window.document.createElement("span");
    people.textContent = `${document.people_count} people`;
    details.append(type, people);
    button.append(title, details);
    button.addEventListener("click", () => openSavedDocument(document.id));
    item.append(button);
    archiveList.append(item);
  }
}

async function openSavedDocument(documentId) {
  archiveStatus.textContent = "Opening record…";
  try {
    const response = await fetch(`/api/documents/${encodeURIComponent(documentId)}`);
    const document = await readResponse(response);
    renderDocument(document, document.id);
    archiveStatus.textContent = "";
  } catch (error) {
    archiveStatus.textContent = error.message;
  }
}

function renderDocument(document, documentId) {
  resultsEmpty.classList.add("hidden");
  resultsContent.classList.remove("hidden");
  window.document.querySelector("#result-document-id").textContent =
    documentId ? `Document ID ${documentId}` : "";

  const metadata = window.document.querySelector("#document-metadata");
  metadata.replaceChildren(
    metadataCard("Language", document.detected_language),
    metadataCard("Document type", document.document_type),
    metadataCard("Date", document.document_date || "Not specified"),
    metadataCard("Normalized location", document.location_normalized || "Not specified"),
  );
  const confidence = metadataCard(
    "Overall confidence",
    `${Math.round((document.overall_confidence ?? 0) * 100)}%`,
  );
  confidence.querySelector("dd").classList.add("text-archive-olive");
  metadata.append(confidence);

  const people = window.document.querySelector("#people-list");
  people.replaceChildren();
  const extractedPeople = document.people ?? [];
  window.document.querySelector("#people-count").textContent =
    `${extractedPeople.length} ${extractedPeople.length === 1 ? "person" : "people"}`;
  if (extractedPeople.length === 0) {
    const empty = window.document.createElement("p");
    empty.className = "rounded-xl bg-archive-paper p-4 text-sm text-stone-500";
    empty.textContent = "No people were extracted from this document.";
    people.append(empty);
  } else {
    extractedPeople.forEach((person) => people.append(renderPerson(person)));
  }

  window.document.querySelector("#translation-panel").textContent =
    document.full_translation_english || "No English translation available.";
  window.document.querySelector("#transcription-panel").textContent =
    document.full_transcription_original || "No original transcription available.";
  const notes = window.document.querySelector("#archivist-notes");
  notes.textContent = document.archivist_notes || "";
  notes.classList.toggle("hidden", !document.archivist_notes);
  selectTextTab("translation");
}

function metadataCard(label, value) {
  const card = document.createElement("div");
  card.className = "rounded-xl bg-archive-paper px-3.5 py-3";
  const term = document.createElement("dt");
  term.className = "text-xs text-stone-500";
  term.textContent = label;
  const definition = document.createElement("dd");
  definition.className = "mt-1 text-sm font-semibold";
  definition.textContent = value;
  card.append(term, definition);
  return card;
}

function renderPerson(person) {
  const card = document.createElement("article");
  card.className = "rounded-xl border border-archive-line p-4";
  const header = document.createElement("div");
  header.className = "flex items-start justify-between gap-3";
  const names = document.createElement("div");
  const normalized = document.createElement("h4");
  normalized.className = "font-semibold";
  normalized.textContent = person.full_name_normalized;
  const original = document.createElement("p");
  original.className = "mt-0.5 text-sm text-stone-500";
  original.dir = "auto";
  original.textContent = person.full_name_original;
  names.append(normalized, original);
  const confidence = document.createElement("span");
  confidence.className =
    "shrink-0 rounded-full bg-[#edf0e9] px-2 py-1 text-xs font-medium text-archive-olive";
  confidence.textContent = `${Math.round((person.confidence_score ?? 0) * 100)}%`;
  header.append(names, confidence);
  card.append(header);

  const details = [];
  if (person.birth_year_estimated) details.push(["Estimated birth", person.birth_year_estimated]);
  if (person.occupation_english || person.occupation_original) {
    details.push([
      "Occupation",
      [person.occupation_english, person.occupation_original].filter(Boolean).join(" · "),
    ]);
  }
  if (person.residence_normalized || person.residence_original) {
    details.push([
      "Residence",
      [person.residence_normalized, person.residence_original].filter(Boolean).join(" · "),
    ]);
  }
  if (person.role_in_document) details.push(["Role", person.role_in_document]);
  if (details.length) {
    const list = document.createElement("dl");
    list.className = "mt-3 space-y-1.5 text-sm";
    details.forEach(([label, value]) => {
      const row = document.createElement("div");
      row.className = "flex gap-2";
      const term = document.createElement("dt");
      term.className = "shrink-0 text-stone-500";
      term.textContent = `${label}:`;
      const definition = document.createElement("dd");
      definition.className = "min-w-0";
      definition.dir = "auto";
      definition.textContent = value;
      row.append(term, definition);
      list.append(row);
    });
    card.append(list);
  }

  const relationships = person.relationships ?? [];
  if (relationships.length) {
    const relationList = document.createElement("div");
    relationList.className = "mt-3 flex flex-wrap gap-1.5";
    relationships.forEach((relationship) => {
      const badge = document.createElement("span");
      badge.className = "rounded-full border border-archive-line px-2.5 py-1 text-xs text-stone-600";
      badge.dir = "auto";
      badge.textContent = `${relationship.relationship_type}: ${relationship.related_person_name}`;
      relationList.append(badge);
    });
    card.append(relationList);
  }

  if (person.notes?.includes("[UNCLEAR]") || person.notes) {
    const note = document.createElement("p");
    note.className = `mt-3 rounded-lg px-3 py-2 text-xs leading-5 ${
      person.notes.includes("[UNCLEAR]")
        ? "bg-amber-50 text-amber-900"
        : "bg-archive-paper text-stone-600"
    }`;
    note.textContent = person.notes;
    card.append(note);
  }
  return card;
}

document.querySelector("#translation-tab").addEventListener("click", () => {
  selectTextTab("translation");
});
document.querySelector("#transcription-tab").addEventListener("click", () => {
  selectTextTab("transcription");
});

function selectTextTab(active) {
  const translationActive = active === "translation";
  document.querySelector("#translation-tab").setAttribute("aria-selected", String(translationActive));
  document.querySelector("#transcription-tab").setAttribute("aria-selected", String(!translationActive));
  document.querySelector("#translation-tab").className = translationActive
    ? "rounded-lg bg-white px-3 py-2 text-sm font-medium shadow-sm"
    : "rounded-lg px-3 py-2 text-sm font-medium text-stone-600";
  document.querySelector("#transcription-tab").className = translationActive
    ? "rounded-lg px-3 py-2 text-sm font-medium text-stone-600"
    : "rounded-lg bg-white px-3 py-2 text-sm font-medium shadow-sm";
  document.querySelector("#translation-panel").classList.toggle("hidden", !translationActive);
  document.querySelector("#transcription-panel").classList.toggle("hidden", translationActive);
}

chatForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = chatInput.value.trim();
  if (!message) return;
  appendChatMessage(message, "user");
  chatInput.value = "";
  setChatLoading(true);
  chatStatus.textContent = "Searching your archive…";
  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message }),
    });
    const data = await readResponse(response);
    appendChatMessage(data.answer, "assistant", data.sources_used ?? []);
    chatStatus.textContent = "";
  } catch (error) {
    appendChatMessage(error.message, "assistant");
    chatStatus.textContent = "Request failed";
  } finally {
    setChatLoading(false);
  }
});

const chatStatus = document.querySelector("#chat-status");
const chatSubmit = document.querySelector("#chat-submit");

function appendChatMessage(text, role, sources = []) {
  const wrapper = document.createElement("div");
  wrapper.className =
    role === "user"
      ? "ml-auto max-w-[92%] rounded-2xl rounded-tr-sm bg-archive-olive p-3.5 text-sm leading-6 text-white"
      : "max-w-[96%] rounded-2xl rounded-tl-sm border border-archive-line bg-white p-3.5 text-sm leading-6 text-stone-700";
  wrapper.dir = "auto";
  const content = document.createElement("p");
  content.className = "whitespace-pre-wrap";
  content.textContent = text;
  wrapper.append(content);
  if (sources.length) {
    const sourceList = document.createElement("div");
    sourceList.className = "mt-3 flex flex-wrap gap-1.5";
    sources.forEach((source) => {
      const badge = document.createElement("button");
      badge.type = "button";
      badge.className =
        "rounded-full border border-archive-line bg-archive-paper px-2.5 py-1 text-left text-xs text-stone-700 transition hover:border-archive-olive hover:text-archive-olive";
      badge.textContent = `Document ${source.document_id} · ${source.filename}`;
      badge.addEventListener("click", () => openSavedDocument(source.document_id));
      sourceList.append(badge);
    });
    wrapper.append(sourceList);
  }
  chatMessages.append(wrapper);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

function setUploadLoading(loading) {
  analyzeButton.disabled = loading;
  uploadSpinner.classList.toggle("hidden", !loading);
  analyzeLabel.textContent = loading ? "Analyzing…" : "Analyze document";
}

function setChatLoading(loading) {
  chatSubmit.disabled = loading;
  chatSubmit.textContent = loading ? "…" : "Send";
}

function showStatus(element, message, isError) {
  element.textContent = message;
  element.className = isError
    ? "rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800"
    : "rounded-lg bg-green-50 px-3 py-2 text-sm text-green-800";
}

function hideStatus(element) {
  element.textContent = "";
  element.className = "hidden rounded-lg px-3 py-2 text-sm";
}

async function readResponse(response) {
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || `Request failed (${response.status}).`);
  }
  return data;
}

loadDocuments();
