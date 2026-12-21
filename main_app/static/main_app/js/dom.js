// Small DOM helpers shared by the pages. Always build DOM with textContent, never innerHTML.
export const el = (tag, text, props = {}) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  return Object.assign(node, props);
};

export const capitalize = (s) => s.charAt(0).toUpperCase() + s.slice(1);
export const fmt = (n, digits = 2) => String(Number(Number(n).toFixed(digits)));
export const bd = (n) => Number(n).toFixed(3);
