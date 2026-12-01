// ============================================================
// AICTE FRONTEND API CONFIGURATION
// ============================================================

window.AICTE_API_CONFIG = Object.freeze({
    BASE_URL: "https://enrollment-volumes-jewish-kate.trycloudflare.com",
    ACTION_ENDPOINT: "/api/action"
});


// ============================================================
// SEND ACTION TO BACKEND
// ============================================================

async function sendAction(action, data = {}) {

    const payload = {
        action: action,
        data: data,
        timestamp: new Date().toISOString()
    };

    console.log("Sending AICTE action:", payload);

    const config = window.AICTE_API_CONFIG;

    if (!config) {
        throw new Error("AICTE API configuration is not initialized.");
    }

    try {

        const response = await fetch(
            `${config.BASE_URL}${config.ACTION_ENDPOINT}`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(payload)
            }
        );

        const result = await response.json();

        console.log("AICTE backend response:", result);

        if (!response.ok) {

            const errorMessage =
                typeof result.detail === "string"
                    ? result.detail
                    : result.detail?.error ||
                      result.error ||
                      `HTTP ${response.status}`;

            throw new Error(errorMessage);
        }

        return result;

    } catch (error) {

        console.error("AICTE API error:", error);

        throw error;
    }
}





















