// One fetch function per table. Same-origin requests with the Django session cookie.
const API = "/api";

function getCookie(name) {
  const match = document.cookie.split("; ").find((c) => c.startsWith(name + "="));
  return match ? decodeURIComponent(match.split("=")[1]) : "";
}

async function request(path, { method = "GET", body } = {}) {
  const response = await fetch(`${API}${path}`, {
    method,
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-CSRFToken": getCookie("csrftoken"), // needed for logged-in POST/PUT/DELETE
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(`${method} ${path} failed (${response.status}): ${detail}`);
  }
  return response.status === 204 ? null : response.json();
}

function toQuery(params = {}) {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (Array.isArray(value)) value.forEach((v) => query.append(key, v));
    else if (value !== undefined && value !== null && value !== "") query.append(key, value);
  }
  const text = query.toString();
  return text ? `?${text}` : "";
}

// ----- Reference tables (public, read-only) -----
export const getIngredients = () => request("/ingredients/");
export const getIngredient = (id) => request(`/ingredients/${id}/`);
export const getDietTags = () => request("/diet-tags/");
export const getTools = () => request("/tools/");
export const getSupermarkets = () => request("/supermarkets/");
// params: { meal_type: "lunch", diet: ["Vegetarian"], search: "rice" }
export const getRecipes = (params) => request(`/recipes/${toQuery(params)}`);
export const getRecipe = (id) => request(`/recipes/${id}/`);
// params: { supermarket: 1, ingredient: 5 }
export const getStoreProducts = (params) => request(`/store-products/${toQuery(params)}`);
export const getPrices = (params) => request(`/prices/${toQuery(params)}`);

// ----- User tables (login required) -----
export const getMyPreferences = () => request("/me/preferences/");
export const saveMyPreferences = (data) => request("/me/preferences/", { method: "PUT", body: data });

export const getStock = () => request("/stock/");
export const addStockItem = (item) => request("/stock/", { method: "POST", body: item });
export const updateStockItem = (id, item) => request(`/stock/${id}/`, { method: "PATCH", body: item });
export const deleteStockItem = (id) => request(`/stock/${id}/`, { method: "DELETE" });

// ----- Planner -----
// Either { supermarket: 1, servings: 2, days: 3, meal_types: ["breakfast", "lunch"], budget_bd: 8, diet_tag_ids: [1] }
// or { use_preferences: true, days: 3 } when logged in.
export const generatePlan = (options) => request("/plan/", { method: "POST", body: options });

// ----- Saved plans (login required) -----
export const getSavedPlans = () => request("/plans/");
export const getSavedPlan = (id) => request(`/plans/${id}/`);
// data: { name, supermarket, servings, days, meal_types, plan }  (plan = the object from generatePlan)
export const savePlan = (data) => request("/plans/", { method: "POST", body: data });
export const renameSavedPlan = (id, name) => request(`/plans/${id}/`, { method: "PATCH", body: { name } });
export const deleteSavedPlan = (id) => request(`/plans/${id}/`, { method: "DELETE" });