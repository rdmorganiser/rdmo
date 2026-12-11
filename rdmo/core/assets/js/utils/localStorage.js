export const clearLocalStorage = () => {
  Object.keys(localStorage)
    .filter(key => key.startsWith('rdmo.'))
    .forEach(key => localStorage.removeItem(key))
}
