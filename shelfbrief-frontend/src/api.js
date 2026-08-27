// This is the ONLY file that talks to the backend.
// It calls the existing FastAPI /ask endpoint, which in turn calls
// the existing, unmodified generate.answer() pipeline.
//
// Each call here is fully independent — no conversation history is
// sent to the backend, per the project's constraints.

const API_URL = import.meta.env.VITE_API_URL;

/**
 * Send a single question to the backend.
 *
 * @param {string} query - the user's question
 * @returns {Promise<{answer: string, refused: boolean, citations: string[]}>}
 */
export async function askQuestion(query) {
  let response;

  try {
    response = await fetch(`${API_URL}/ask`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ query }),
    });
  } catch (networkError) {
    // fetch itself threw — the backend is unreachable
    throw new Error(
      "ShelfBrief can't reach the server right now. Make sure the backend is running and try again."
    );
  }

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    const rawDetail =
      errorBody?.detail ?? errorBody?.message ?? `Request failed (${response.status})`;

    const detailText =
      typeof rawDetail === "string" ? rawDetail : JSON.stringify(rawDetail);

    throw new Error(toFriendlyMessage(response.status, detailText));
  }

  return response.json();
}

/**
 * Convert raw backend/API error text into a short, friendly message.
 * This only changes what's DISPLAYED to the user — it doesn't change
 * any backend behavior, logging, or the underlying error.
 */
function toFriendlyMessage(status, detailText) {
  const lower = detailText.toLowerCase();

  if (lower.includes("resource_exhausted") || lower.includes("quota")) {
    return "ShelfBrief has hit its usage limit for now. Please try again in a minute.";
  }

  if (lower.includes("429")) {
    return "ShelfBrief is getting a lot of requests right now. Please try again shortly.";
  }

  if (status === 422) {
    return "Please enter a valid question.";
  }

  if (status >= 500) {
    return "Something went wrong on ShelfBrief's end. Please try again.";
  }

  return "Something went wrong. Please try again.";
}