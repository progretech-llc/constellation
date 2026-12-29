// Language control shared by the offline page modules.
export const SUPPORTED = ["en", "es", "ja"];
export function setLanguage(value) {
  if (!SUPPORTED.includes(value)) return false;
  document.documentElement.lang = value;
  document.dispatchEvent(new Event("orbit-locale"));
  return true;
}
